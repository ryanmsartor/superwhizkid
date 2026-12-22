# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Initial WhizLang type analysis and overload selection."""

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

try:
	from .parser import parse, parse_file
	from .constant_conversion import constant_conversion
	from .semantic import SemanticError, canonical, resolve
	from .font import ENCODING, positioned_glyphs
except ImportError:
	from parser import parse, parse_file
	from constant_conversion import constant_conversion
	from semantic import SemanticError, canonical, resolve
	from font import ENCODING, positioned_glyphs

NUMERIC = {'u8', 's8', 'u16', 's16', 'p8', 'p16', 'c8', 'b8', 'b1', 'f8'}
RANGES = {'u8': (0, 255), 's8': (-128, 127), 'u16': (0, 65535),
	's16': (-32768, 32767), 'c8': (0, 255), 'b8': (0, 1), 'b1': (0, 1), 'f8': (0, 255)}
WIDTH = {name: (16 if name in ('u16', 's16', 'p16') else 8) for name in NUMERIC}
FIXED_RANGES = {'p8': (Decimal('0'), Decimal('15.9375')),
	'p16': (Decimal('0'), Decimal('255.99609375'))}


def bcd_literal_bytes(node):
	"""Return little-endian BCD bytes for a valid literal, or None."""
	if node.get('kind') != 'literal': return None
	value = node.get('value')
	if not isinstance(value, int): return None
	if node.get('packed_bcd') or node.get('type') == 'bcd_integer':
		data = [(value >> (8 * i)) & 255 for i in range(3)]
		if any(byte >> 4 > 9 or byte & 15 > 9 for byte in data[1:]): return None
		if data[0] != 255 and (data[0] >> 4 > 9 or data[0] & 15 > 9): return None
		return data
	if not 0 <= value <= 999999: return None
	return [((value // (100 ** i) // 10) % 10 << 4) | (value // (100 ** i) % 10) for i in range(3)]


class TypeChecker:
	def __init__(self, tree):
		self.symbols = {}
		self.warnings = []
		self.collect(tree)

	def collect(self, node):
		if isinstance(node, dict):
			if node.get('kind') == 'function':
				for param in node['parameters']:
					if canonical(param['type']) in ('tile', 'glyph', 'sprite', 'bitmap'): param['reference'] = True
			if node.get('symbol') and node.get('kind') in ('declaration', 'function', 'named_value'):
				self.symbols[node['symbol']] = node
			if node.get('iterator_symbol'):
				self.symbols[node['iterator_symbol']] = {'type': 'u8', 'element_type': None}
			for value in node.values(): self.collect(value)
		elif isinstance(node, list):
			for item in node: self.collect(item)

	def message(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		return f"{prefix}{message} at line {loc['line']}, column {loc['column']}"

	def fail(self, node, message):
		raise SemanticError(self.message(node, message))

	def warn(self, node, message):
		self.warnings.append(self.message(node, message))

	def constant_index(self, node, active=None):
		"""Evaluate an index only when its integer value is unambiguous."""
		active = set() if active is None else active
		kind = node.get('kind')
		if kind == 'literal' and node.get('type') in ('integer', 'hex_integer', 'binary_integer'):
			return node['value']
		if kind == 'unary' and node.get('operator') in ('+', '-'):
			value = self.constant_index(node['operand'], active)
			if value is None: return None
			result = -value if node['operator'] == '-' else value
			return result if -65535 <= result <= 65535 else None
		if kind == 'name':
			decl = self.symbols.get(node.get('symbol'), {})
			symbol = decl.get('symbol')
			type_name = canonical(decl.get('type', ''))
			if not decl.get('constant') or not decl.get('value') or symbol in active or type_name not in ('u8', 's8', 'u16', 's16'):
				return None
			value = self.constant_index(decl['value'], active | {symbol})
			if value is None: return None
			bits = 8 if type_name in ('u8', 's8') else 16
			if not -(1 << (bits - 1)) <= value < (1 << bits): return None
			return value & ((1 << bits) - 1)
		if kind == 'binary' and node.get('operator') in ('+', '-', '*', '&', '|', '<<', '>>'):
			left = self.constant_index(node['left'], active)
			right = self.constant_index(node['right'], active)
			if left is None or right is None or left < 0 or right < 0: return None
			op = node['operator']
			result = (left + right if op == '+' else left - right if op == '-' else
				left * right if op == '*' else left & right if op == '&' else
				left | right if op == '|' else left << right if op == '<<' else left >> right)
			type_name = node.get('inferred_type')
			limit = 255 if type_name == 'u8' else 65535 if type_name in ('u16', 'integer', None) else None
			return result if limit is not None and 0 <= result <= limit else None
		return None

	def collection_capacity(self, node, active=None):
		"""Return a known maximum element or bitmap-payload count, if available."""
		active = set() if active is None else active
		kind = node.get('kind')
		if kind == 'literal' and node.get('type') == 'string': return len(node['value'])
		if kind == 'list': return len(node['items'])
		if kind == 'bitmap': return 2 * (node['width'] // 8) * node['height']
		if kind == 'conversion' and canonical(node.get('target_type', '')) in ('arr', 'str'):
			return self.collection_capacity(node['value'], active)
		if kind == 'name':
			decl = self.symbols.get(node.get('symbol'), {})
			symbol = decl.get('symbol')
			if symbol in active or not decl.get('value'): return None
			return self.collection_capacity(decl['value'], active | {symbol})
		return None

	def validate_bcd_constant_arithmetic(self, tree):
		"""Reject statically known BCD overflow before dead-code elimination."""
		def collection_item(node, active):
			if node.get('kind') != 'index' or node.get('access') is not None: return None
			base = node.get('base', {})
			if base.get('kind') != 'name': return None
			index = integer_constant(node['index'], active)
			if index is None or index < 0: return None
			decl = self.symbols.get(base.get('symbol'), {})
			converted, canonicalize = False, False
			while decl.get('constant') and canonical(decl.get('type', '')) in ('arr', 'str'):
				symbol = decl.get('symbol')
				if symbol in active or not decl.get('value'): return None
				active = active | {symbol}
				value = decl['value']
				if value.get('kind') == 'list':
					items = value['items']
					if index >= len(items): return None
					item = items[index]
					if not converted: return item, active
					element_type = canonical(decl.get('element_type') or 'c8')
					raw = fixed_constant(item, element_type, active) if element_type == 'p8' else integer_constant(item, active)
					if raw is None: return None
					raw = int(raw != 0) if canonicalize else raw & 0xff
					return {'kind': 'literal', 'type': 'integer', 'value': raw, 'packed_fixed_value': node.get('inferred_type') == 'p8'}, active
				if value.get('kind') == 'literal' and value.get('type') == 'string':
					text = value['value']
					if index >= len(text): return None
					if not converted: return {'kind': 'literal', 'type': 'character', 'value': text[index]}, active
					raw = ENCODING.get(text[index])
					if raw is None: return None
					raw = int(raw != 0) if canonicalize else raw
					return {'kind': 'literal', 'type': 'integer', 'value': raw, 'packed_fixed_value': node.get('inferred_type') == 'p8'}, active
				if value.get('collection_conversion'):
					converted = True
					canonicalize = canonicalize or value.get('source_element_type') == 'b8' or value.get('inferred_element_type') == 'b8'
					value = value['value']
				if value.get('kind') != 'name': return None
				decl = self.symbols.get(value.get('symbol'), {})
			return None
		def fixed_constant(node, source_type, active):
			if node.get('packed_fixed_value'): return node['value']
			if node.get('kind') == 'conversion':
				return conversion_constant(node, active)
			if node.get('kind') == 'index':
				item = collection_item(node, active)
				return fixed_constant(item[0], source_type, item[1]) if item else None
			if node.get('kind') == 'name':
				decl = self.symbols.get(node.get('symbol'), {})
				symbol = decl.get('symbol')
				if not decl.get('constant') or symbol in active or not decl.get('value'): return None
				return fixed_constant(decl['value'], canonical(decl['type']), active | {symbol})
			if node.get('kind') == 'literal' and node.get('type') in ('integer', 'hex_integer', 'binary_integer', 'fixed_point'):
				try:
					scale = 16 if source_type == 'p8' else 256
					return int((Decimal(str(node['value'])) * scale).to_integral_value(rounding=ROUND_HALF_UP))
				except (InvalidOperation, ValueError): return None
			if node.get('kind') == 'binary' and node.get('operator') in ('+', '-', '*', '/', '%'):
				operation_type = node.get('inferred_type')
				if operation_type not in ('p8', 'p16'): operation_type = source_type
				left = fixed_constant(node['left'], operation_type, active)
				right = fixed_constant(node['right'], operation_type, active)
				if left is None or right is None: return None
				op = node['operator']
				fraction = 4 if operation_type == 'p8' else 8
				result = left + right if op == '+' else left - right if op == '-' else (left * right) >> fraction if op == '*' else ((left << fraction) // right if op == '/' else left % right) if right else 0
				return result & (0xff if operation_type == 'p8' else 0xffff)
			return None
		def integer_constant(node, active):
			kind = node.get('kind')
			if kind == 'conversion': return conversion_constant(node, active)
			if kind == 'literal' and node.get('type') == 'character': return ENCODING.get(node.get('value'))
			if kind == 'literal' and node.get('type') == 'keyword': return int(node.get('value') == 'true')
			if kind == 'index':
				if node.get('base', {}).get('inferred_type') == 'f8':
					base = node['base']
					if base.get('kind') != 'name': return None
					decl = self.symbols.get(base.get('symbol'), {})
					if not decl.get('constant'): return None
					if node.get('access') == 'field':
						fields = (decl.get('value') or {}).get('items', [])
						position = next((i for i, field in enumerate(fields) if field.get('symbol') == node['index'].get('symbol')), None)
					else:
						position = integer_constant(node['index'], active)
					if position is None or not 0 <= position < 8: return None
					value = integer_constant(base, active)
					return None if value is None else (value >> position) & 1
				item = collection_item(node, active)
				if item is None: return None
				value = integer_constant(item[0], item[1])
				if value is None: return None
				return value & (0xffff if node.get('inferred_type') in ('u16', 's16') else 0xff)
			if kind == 'literal' and isinstance(node.get('value'), int): return node['value']
			if kind == 'list':
				bits = 0
				for i, field in enumerate(node.get('items', [])):
					if field.get('kind') != 'named_value' or i >= 8: return None
					value = integer_constant(field['value'], active)
					if value not in (0, 1): return None
					bits |= value << i
				return bits
			if kind == 'unary' and node.get('operator') in ('+', '-'):
				value = integer_constant(node['operand'], active)
				return None if value is None else -value if node['operator'] == '-' else value
			if kind == 'unary' and node.get('operator') == '!':
				value = integer_constant(node['operand'], active)
				return None if value is None else int(value == 0)
			if kind == 'binary' and node.get('operator') in ('+', '-', '*', '/', '%'):
				left, right = integer_constant(node['left'], active), integer_constant(node['right'], active)
				if left is None or right is None: return None
				op = node['operator']
				if op == '+': return left + right
				if op == '-': return left - right
				if op == '*': return left * right
				if not right: return 0
				if op == '/': return left // right
				quotient = (abs(left) // abs(right)) * (-1 if (left < 0) != (right < 0) else 1)
				return left - quotient * right
			if kind == 'name':
				decl = self.symbols.get(node.get('symbol'), {})
				symbol = decl.get('symbol')
				if not decl.get('constant') or symbol in active or not decl.get('value'): return None
				value = integer_constant(decl['value'], active | {symbol})
				if value is None: return None
				return value & (0xffff if canonical(decl['type']) in ('u16', 's16') else 0xff)
			return None
		def conversion_constant(node, active):
			value = node['value']
			source = value.get('inferred_type')
			target = canonical(node['target_type'])
			if source == 'bcd24':
				result = evaluate(value, active)
				if result is None: return None
				number, suffix = result
				pairs = 2 if suffix else 3
				raw = sum(((((number // 100**i // 10) % 10) << 4) | ((number // 100**i) % 10)) << (8 * (i + int(suffix))) for i in range(pairs))
				if suffix: raw |= 0xff
			elif source in ('p8', 'p16'):
				raw = fixed_constant(value, source, active)
			else:
				raw = integer_constant(value, active)
			if raw is None: return None
			try: return constant_conversion(raw, source, target)
			except (KeyError, ValueError): return None
		def evaluate(node, active):
			kind = node.get('kind')
			if kind == 'unary' and node.get('operator') == '+': return evaluate(node['operand'], active)
			if kind == 'index' and node.get('inferred_type') == 'bcd24':
				item = collection_item(node, active)
				return evaluate(item[0], item[1]) if item else None
			if kind == 'conversion' and node.get('inferred_type') == 'bcd24':
				raw = conversion_constant(node, active)
				if raw is None: return None
				pairs = [(raw >> (8 * i)) & 0xff for i in range(3)]
				suffix = pairs[0] == 0xff
				if suffix: pairs = pairs[1:]
				return sum(((byte >> 4) * 10 + (byte & 15)) * 100**i for i, byte in enumerate(pairs)), suffix
			if kind == 'literal':
				data = bcd_literal_bytes(node)
				if data is None: return None
				suffix = data[0] == 0xff
				pairs = data[1:] if suffix else data
				return (sum(((byte >> 4) * 10 + (byte & 15)) * 100**i for i, byte in enumerate(pairs)), suffix)
			if kind == 'list' and len(node.get('items', [])) == 3:
				items = node['items']
				if not all(item.get('kind') == 'literal' and isinstance(item.get('value'), int) for item in items): return None
				pairs = [item['value'] for item in reversed(items)]
				if any(byte < 0 or byte > 255 or (byte >> 4 > 9 or byte & 15 > 9) for byte in pairs[1:]): return None
				suffix = pairs[0] == 0xff
				if not suffix and (pairs[0] >> 4 > 9 or pairs[0] & 15 > 9): return None
				pairs = pairs[1:] if suffix else pairs
				return (sum(((byte >> 4) * 10 + (byte & 15)) * 100**i for i, byte in enumerate(pairs)), suffix)
			if kind == 'name':
				decl = self.symbols.get(node.get('symbol'), {})
				symbol = decl.get('symbol')
				if not decl.get('constant') or canonical(decl.get('type', '')) != 'bcd24' or symbol in active or not decl.get('value'): return None
				return evaluate(decl['value'], active | {symbol})
			if kind == 'binary' and node.get('inferred_type') == 'bcd24' and node.get('operator') in ('+', '-', '*', '/', '%'):
				left, right = evaluate(node['left'], active), evaluate(node['right'], active)
				if left is None or right is None: return None
				x, suffix = left
				y = right[0]
				op = node['operator']
				result = x + y if op == '+' else x - y if op == '-' else x * y if op == '*' else (x // y if op == '/' else x % y) if y else 0
				if not 0 <= result < (10000 if suffix else 1000000):
					self.fail(node, 'bcd24 constant arithmetic overflows or underflows its range')
				return result, suffix
			return None
		def visit(node):
			if isinstance(node, dict):
				if node.get('kind') == 'binary' and node.get('inferred_type') == 'bcd24': evaluate(node, set())
				for child in node.values(): visit(child)
			elif isinstance(node, list):
				for child in node: visit(child)
		visit(tree)

	def decl_type(self, decl):
		kind = canonical(decl['type'])
		return (kind, canonical(decl['element_type']) if decl.get('element_type') else None)

	def compatible(self, target, source, node, warn=True):
		if target[0] == 'bcd24' and node.get('kind') == 'unary' and node.get('operator') == '-': return False
		if source == target: return True
		if target[0] == 'bcd24' and source[0] in ('integer', 'bcd_literal'):
			return bcd_literal_bytes(node) is not None
		if source[0] == 'integer' and target[0] in NUMERIC:
			value = node.get('value')
			if node.get('kind') == 'unary' and node['operand'].get('kind') == 'literal':
				value = node['operand'].get('value')
				if isinstance(value, int) and node['operator'] == '-': value = -value
			return not isinstance(value, int) or target[0] not in RANGES or RANGES[target[0]][0] <= value <= RANGES[target[0]][1]
		if source[0] == 'fixed_literal' and target[0] in FIXED_RANGES:
			literal = node
			sign = 1
			if node.get('kind') == 'unary':
				literal = node['operand']
				if node['operator'] == '-': sign = -1
			try:
				value = Decimal(str(literal['value'])) * sign
				return FIXED_RANGES[target[0]][0] <= value <= FIXED_RANGES[target[0]][1]
			except (KeyError, InvalidOperation):
				return True
		if target[0] in NUMERIC and source[0] in NUMERIC:
			if {target[0], source[0]} <= {'b1', 'b8'}: return True
			if WIDTH[source[0]] > WIDTH[target[0]]: return False
			if warn:
				if WIDTH[source[0]] < WIDTH[target[0]]:
					self.warn(node, f"conversion from {source[0]} to {target[0]} zero-extends the high byte")
					node['conversion'] = {'kind': 'zero_extend', 'target_type': target[0]}
				else: self.warn(node, f"conversion from {source[0]} to {target[0]} may be unsafe")
			return True
		return False

	def require(self, expected, actual, node):
		if not self.compatible(expected, actual, node):
			self.fail(node, f"cannot use {actual[0]} as {expected[0]}")

	def require_reference(self, param, arg):
		if arg['kind'] not in ('name', 'call') and not arg.get('typed_graphic_literal') and not (arg['kind'] == 'index' and arg['base'].get('inferred_type') == 'arr'):
			self.fail(arg, 'reference argument must be a named value, array element, or graphic return value')

	def expr(self, node):
		kind = node['kind']
		if kind == 'literal':
			if node['type'] == 'string' and len(node['value']) > 255:
				self.fail(node, 'string exceeds 255 characters')
			type_name = {'integer': 'integer', 'hex_integer': 'integer', 'binary_integer': 'integer',
				'fixed_point': 'fixed_literal', 'bcd_integer': 'bcd_literal', 'character': 'c8', 'string': 'str', 'keyword': 'b8'}[node['type']]
			result = (type_name, None)
		elif kind == 'name':
			result = self.decl_type(self.symbols[node['symbol']])
		elif kind == 'conversion':
			value = node['value']
			source_type = self.expr(value)
			source = source_type[0]
			target = canonical(node['target_type'])
			literal_value = value
			literal_kind = literal_value.get('kind')
			if literal_kind == 'unary' and literal_kind in ('unary',) and literal_value.get('operator') in ('+', '-'):
				literal_value = literal_value['operand']
			is_plain_literal = literal_value.get('kind') == 'literal'
			literal_number = literal_value.get('value') if is_plain_literal else None
			if target in ('glyph', 'tile', 'sprite'):
				if not is_plain_literal or literal_number != 0:
					self.fail(node, f'{target} typed literal must be 0')
				node['typed_graphic_literal'] = True
				node['inferred_type'] = target
				return (target, None)
			is_fixed_literal = is_plain_literal and literal_value.get('type') == 'fixed_point'
			if is_plain_literal and target in NUMERIC | {'bcd24'}:
				if literal_value.get('type') == 'character':
					if target != 'c8' or literal_number not in ENCODING:
						self.fail(node, f'literal is invalid for {target}')
					node['typed_scalar_literal'] = True
					node['inferred_type'] = target
					return (target, None)
				if target == 'bcd24':
					if not isinstance(literal_number, int) or not 0 <= literal_number <= 999999:
						self.fail(node, 'bcd24 literal is out of range')
				elif is_fixed_literal:
					try:
						number = Decimal(str(literal_number))
					except InvalidOperation:
						self.fail(node, f'literal is out of range for {target}')
					if target not in ('p8', 'p16') or target not in FIXED_RANGES or not (
							FIXED_RANGES[target][0] <= number <= FIXED_RANGES[target][1]):
						self.fail(node, f'literal is out of range for {target}')
				else:
					number = literal_number
					if value.get('kind') == 'unary' and isinstance(number, int):
						number = -number if value.get('operator') == '-' else number
					ranges = FIXED_RANGES if target in ('p8', 'p16') else RANGES
					if target not in ranges or not isinstance(number, (int, Decimal)) or not (
							Decimal(str(ranges[target][0])) <= Decimal(str(number)) <= Decimal(str(ranges[target][1]))):
						self.fail(node, f'literal is out of range for {target}')
				node['typed_scalar_literal'] = True
				node['inferred_type'] = target
				return (target, None)
			if source in ('arr', 'str') or target in ('arr', 'str'):
				element = canonical(node['target_element_type']) if target == 'arr' else source_type[1]
				if not ((source == 'str' and target == 'arr') or (source == 'arr' and target == 'str')) or element not in ('u8', 's8', 'p8', 'c8', 'b8', 'f8'):
					self.fail(node, 'collection conversion requires a string and an array of 8-bit values')
				if value['kind'] != 'name': self.fail(node, 'collection conversion requires a named value')
				node['collection_conversion'] = True
				node['source_element_type'] = source_type[1] if source == 'arr' else 'c8'
				result = (target, element if target == 'arr' else None)
				node['inferred_type'] = result[0]
				if result[1] is not None: node['inferred_element_type'] = result[1]
				return result
			if source == 'bcd24' or target == 'bcd24':
				if source not in NUMERIC | {'bcd24'} or target not in NUMERIC | {'bcd24'}:
					self.fail(node, 'conversion requires primitive types')
				if source in ('c8', 'f8') or target in ('c8', 'f8'):
					self.fail(node, f'cannot convert {source} to {target}')
				if value['kind'] != 'name' and not (value['kind'] == 'index' and (value.get('access') == 'field' or value['base'].get('inferred_type') in ('arr', 'str', 'f8', 'bitmap', 'glyph', 'tile'))):
					self.fail(node, 'conversion operand must be a variable, constant, collection element, or bitfield member')
				constant = value['kind'] == 'name' and self.symbols[value['symbol']].get('constant')
				if source == target: self.warn(node, f'conversion from {source} to the same type')
				if constant: node['bcd_constant_conversion'] = True
				else: node['bcd_runtime_conversion'] = True
				node['inferred_type'] = target
				return (target, None)
			if target not in NUMERIC or source not in NUMERIC: self.fail(node, 'conversion requires primitive types')
			if value['kind'] != 'name' and not (value['kind'] == 'index' and (value.get('access') == 'field' or value['base'].get('inferred_type') in ('arr', 'str', 'f8', 'bitmap', 'glyph', 'tile'))):
				self.fail(node, 'conversion operand must be a variable, constant, collection element, or bitfield member')
			if (source in ('c8', 'f8') and target in ('u16', 's16', 'p16')) or (target in ('c8', 'f8') and source in ('u16', 's16', 'p16')):
				self.fail(node, f'cannot convert {source} to {target}')
			if source == target: self.warn(node, f'conversion from {source} to the same type')
			result = (target, None)
		elif kind == 'index':
			base = self.expr(node['base'])
			index = node['index']
			if node.get('access') in ('g0', 'g1'):
				if base[0] != 'tile': self.fail(node, 'g0 and g1 require a tile')
				result = ('glyph', None)
			elif node.get('access') in ('selector', 'plane_zero', 'plane_one'):
				image = node['base']
				if image['kind'] == 'index' and image['base']['kind'] == 'name' and image.get('access') is None:
					if image['index'].get('inferred_type') not in ('u8', 's8', 'p8', 'c8', 'b8', 'f8', 'integer'):
						self.fail(node, 'graphics bank array index must be an 8-bit value')
				elif image['kind'] != 'name':
					self.fail(node, 'graphics bank access requires a named image or array element')
				if base[0] not in ('tile', 'sprite'): self.fail(node, 'graphics bank access requires a tile or sprite')
				result = ('u8' if node['access'] == 'selector' else 'u16', None)
			elif node.get('access') in ('width', 'height'):
				if base[0] != 'bitmap': self.fail(node, 'width and height require a bitmap')
				result = ('u8', None)
			elif node.get('access') in ('lo', 'mid', 'hi'):
				if base[0] != 'bcd24' and (base[0] not in ('u16', 's16', 'p16') or node['access'] == 'mid'):
					self.fail(node, 'lo and hi require a 16-bit value or bcd24; mid requires bcd24')
				result = ('u8', None)
			elif node.get('access') == 'abs':
				if base[0] not in ('s8', 's16'): self.fail(node, 'abs requires an s8 or s16 value')
				result = ('u8' if base[0] == 's8' else 'u16', None)
			elif node.get('access') == 'length':
				if base[0] not in ('str', 'arr'): self.fail(node, 'len requires a string or array')
				result = ('u8', None)
			elif node.get('access') == 'field':
				result = self.decl_type(self.symbols[index['symbol']])
			else:
				it = self.expr(index)
				if it[0] not in NUMERIC | {'integer'}: self.fail(index, 'index must be numeric')
				if base[0] in ('arr', 'str', 'bitmap', 'glyph', 'tile'):
					position = self.constant_index(index)
					capacity = 8 if base[0] == 'glyph' else 16 if base[0] == 'tile' else self.collection_capacity(node['base'])
					if capacity is None and base[0] in ('arr', 'str'): capacity = 255
					if position is not None and (position < 0 or capacity is not None and position >= capacity):
						detail = f'index {position}' + (f', maximum capacity {capacity}' if capacity is not None else '')
						self.fail(node, f'collection index is out of bounds ({detail})')
				if base[0] == 'arr': result = (base[1], None)
				elif base[0] == 'str': result = ('c8', None)
				elif base[0] == 'bitmap': result = ('u8', None)
				elif base[0] in ('glyph', 'tile'): result = ('u8', None)
				elif base[0] == 'f8': result = ('b1', None)
				else: self.fail(node, f"cannot index {base[0]}")
		elif kind == 'unary':
			operand = self.expr(node['operand'])
			if node['operator'] == '@':
				addressed = node['operand']
				byte_view = addressed.get('access') in ('lo', 'mid', 'hi') and (addressed['base']['kind'] == 'name' or (addressed['base']['kind'] == 'index' and addressed['base']['base'].get('inferred_type') == 'arr'))
				if addressed['kind'] != 'name' and not byte_view and not (addressed['kind'] == 'index' and addressed['base'].get('inferred_type') in ('arr', 'bitmap', 'glyph', 'tile') and addressed.get('access') not in ('length', 'width', 'height')):
					self.fail(node, 'address-of requires a named variable, constant, array element, or byte view')
				result = ('u16', None)
			elif node['operator'] == '!':
				if operand[0] not in ('b1', 'b8'): self.fail(node, 'logical not requires a boolean value')
				result = operand
			elif operand[0] in ('bcd24', 'bcd_literal'):
				if node['operator'] == '-': self.fail(node, 'bcd24 is unsigned; negative values are invalid')
				result = operand
			elif operand[0] in NUMERIC | {'integer', 'fixed_literal'}: result = operand
			else: self.fail(node, 'unary arithmetic requires a numeric value')
		elif kind == 'binary':
			left = self.expr(node['left'])
			right = self.expr(node['right'])
			graphics = {'glyph', 'tile', 'sprite'}
			graphic_side = node['left'] if left[0] in graphics else node['right'] if right[0] in graphics else None
			non_graphic = right if graphic_side is node['left'] else left if graphic_side is not None else None
			if graphic_side is not None:
				graphic_zero = graphic_side
				other_node = node['right'] if graphic_side is node['left'] else node['left']
				zero = (non_graphic[0] == 'integer' and
					(node['right'] if graphic_side is node['left'] else node['left']).get('kind') == 'literal' and
					(node['right'] if graphic_side is node['left'] else node['left']).get('value') == 0)
				if non_graphic[0] in graphics:
					zero = bool(other_node.get('typed_graphic_literal') or graphic_side.get('typed_graphic_literal'))
					zero = zero and left[0] == right[0]
					graphic_zero = other_node if graphic_side.get('typed_graphic_literal') else graphic_side
				if node['operator'] not in ('==', '!=', '<>') or not zero:
					self.fail(node, 'graphics values can only be compared with zero for emptiness')
				node['graphic_zero_compare'] = True
				node['graphic_zero_on_left'] = graphic_zero is node['left']
				result = ('b8', None)
				node['inferred_type'] = result[0]
				return result
			if left[0] in ('bcd24', 'bcd_literal') or right[0] in ('bcd24', 'bcd_literal'):
				if node['operator'] in ('==', '!=', '<>', '<', '>', '<=', '>='):
					valid = True
					for operand, operand_type in ((node['left'], left[0]), (node['right'], right[0])):
						if operand_type == 'bcd24': continue
						if operand_type == 'bcd_literal':
							if bcd_literal_bytes(operand) is None: self.fail(operand, 'invalid packed BCD literal')
							continue
						if operand_type == 'integer' and operand.get('kind') == 'literal' and 0 <= operand.get('value', -1) <= 999999: continue
						valid = False
					if not valid: self.fail(node, 'bcd24 comparisons require bcd24 values or integer literals from 0 to 999999')
					result = ('b8', None)
				elif node['operator'] == '%' and left[0] in ('bcd24', 'bcd_literal') and (right[0] == 'bcd24' or (right[0] in ('integer', 'bcd_literal') and bcd_literal_bytes(node['right']) is not None)):
					result = ('bcd24', None)
				elif node['operator'] in ('*', '/') and left[0] in ('bcd24', 'bcd_literal') and (right[0] == 'bcd24' or (right[0] in ('integer', 'bcd_literal') and bcd_literal_bytes(node['right']) is not None)):
					result = ('bcd24', None)
				elif node['operator'] in ('+', '-') and left[0] in ('bcd24', 'bcd_literal') and (
					right[0] == 'bcd24' or
					right[0] in ('integer', 'bcd_literal') and bcd_literal_bytes(node['right']) is not None):
					result = ('bcd24', None)
				else:
					self.fail(node, 'bcd24 supports same-type comparisons and left-hand addition or subtraction')
			else:
				if node['operator'] in ('&', '|', '<<', '>>'):
					bitwise = {'u8', 's8', 'c8', 'b8', 'f8', 'u16', 's16', 'integer'}
					if left[0] not in bitwise or right[0] not in bitwise:
						self.fail(node, 'bitwise operator requires integer operands')
					if node['operator'] in ('<<', '>>') and (
						right[0] in ('u16', 's16') or
						(right[0] == 'integer' and isinstance(node['right'].get('value'), int) and
							(node['right']['value'] < 0 or node['right']['value'] > 255))):
						self.fail(node['right'], 'shift count must be an 8-bit integer')
					arithmetic_type = right if left[0] == 'integer' else left
				elif left[0] not in NUMERIC | {'integer', 'fixed_literal'} or right[0] not in NUMERIC | {'integer', 'fixed_literal'}:
					self.fail(node, 'operator requires numeric operands')
				elif left[0] in NUMERIC and right[0] in NUMERIC and left != right:
					self.warn(node, f"operation combines {left[0]} and {right[0]}")
				if node['operator'] not in ('&', '|', '<<', '>>'):
					if left[0] in NUMERIC and right[0] in NUMERIC and WIDTH[right[0]] > WIDTH[left[0]]:
						arithmetic_type = right
					else:
						arithmetic_type = right if left[0] in ('integer', 'fixed_literal') else left
				result = ('b8', None) if node['operator'] in ('==', '!=', '<>', '<', '>', '<=', '>=', '&&', '||') else arithmetic_type
		elif kind == 'call':
			callee = node['callee']
			args = node['arguments']
			argtypes = [self.expr(arg) for arg in args]
			matches = []
			for symbol in callee['candidates']:
				func = self.symbols[symbol]
				params = [self.decl_type(p) for p in func['parameters']]
				if all(self.compatible(p, a, n, warn=False) for p, a, n in zip(params, argtypes, args)):
					score = sum((WIDTH[p[0]] if a[0] in ('integer', 'fixed_literal') and p[0] in WIDTH else
						0 if p == a else 32) for p, a in zip(params, argtypes))
					matches.append((score, symbol, func))
			if not matches: self.fail(node, f"no matching overload for '{callee['name']}'")
			matches.sort(key=lambda match: match[0])
			if len(matches) > 1 and matches[0][0] == matches[1][0]: self.fail(node, f"ambiguous overload for '{callee['name']}'")
			_, symbol, func = matches[0]
			callee['symbol'] = symbol
			for param, actual, arg in zip(func['parameters'], argtypes, args):
				self.require(self.decl_type(param), actual, arg)
				if param.get('reference'): self.require_reference(param, arg)
			result = (canonical(func['return_type'] or 'void'), None)
		elif kind == 'tile': result = ('tile', None)
		elif kind == 'sprite': result = ('sprite', None)
		elif kind == 'glyph': result = ('glyph', None)
		elif kind == 'bitmap': result = ('bitmap', None)
		elif kind == 'list': result = ('list', None)
		else: self.fail(node, f'unsupported expression {kind}')
		node['inferred_type'] = result[0]
		return result

	def initializer(self, decl):
		value = decl['value']
		if value is None: return
		target = self.decl_type(decl)
		if value['kind'] == 'list':
			if target[0] == 'bcd24':
				if len(value['items']) != 3: self.fail(value, 'bcd24 byte initializer requires three bytes in high-to-low order')
				for i, item in enumerate(value['items']):
					if item.get('kind') != 'literal' or item.get('type') not in ('integer', 'hex_integer', 'binary_integer'):
						self.fail(item, 'bcd24 bytes must be integer literals')
					byte = item['value']
					if not (0 <= byte <= 255 and (i == 2 and byte == 255 or byte >> 4 <= 9 and byte & 15 <= 9)):
						self.fail(item, 'invalid packed BCD byte; only the low byte may be $FF')
			elif target[0] == 'arr':
				if len(value['items']) > 255: self.fail(value, 'array exceeds 255 elements')
				for item in value['items']: self.require((target[1], None), self.expr(item), item)
			elif target[0] == 'f8':
				for item in value['items']:
					if item['kind'] != 'named_value': self.fail(item, 'bitfield initializer requires named bits')
					self.require(('b1', None), self.expr(item['value']), item['value'])
			else: self.fail(value, f"cannot initialize {target[0]} with a list")
		else: self.require(target, self.expr(value), value)

	def block(self, body, return_type=None):
		for node in body:
			kind = node['kind']
			if kind == 'declaration':
				if canonical(node['type']) == 'bitmap' and (not node.get('value') or node['value']['kind'] not in ('bitmap', 'name')):
					self.fail(node, 'bitmap requires a bitmap literal or a named bitmap with known dimensions')
				self.initializer(node)
			elif kind == 'function':
				function_type = canonical(node['return_type'] or 'void')
				if function_type == 'bitmap': self.fail(node, 'bitmap return values are not supported')
				self.block(node['body'], (function_type, None))
				if function_type != 'void' and not self.block_terminates(node['body']):
					self.fail(node, f"function '{node['name']}' can reach its end without returning a value")
			elif kind in ('assignment', 'update'):
				if node['target'].get('access') in ('width', 'height', 'selector', 'plane_zero', 'plane_one', 'g0', 'g1', 'abs'): self.fail(node['target'], 'this accessor cannot be assigned')
				target = self.expr(node['target'])
				if node['target'].get('access') == 'length':
					name = 'array' if node['target']['base'].get('inferred_type') == 'arr' else 'string'
					self.fail(node['target'], f'{name} length is read-only')
				self.check_mutable(node['target'])
				part = node['target']
				if part.get('access') in ('lo', 'mid', 'hi') and not (part['base']['kind'] == 'name' or (part['base']['kind'] == 'index' and part['base']['base'].get('inferred_type') == 'arr')):
					self.fail(part, 'byte assignment requires a variable or array element')
				if kind == 'assignment':
					value = self.expr(node['value'])
					self.require(target, value, node['value'])
					if target[0] == 'bcd24':
						if node['operator'] == '%=' and node['target']['kind'] in ('name', 'index'):
							if value[0] != 'bcd24' and not (value[0] in ('integer', 'bcd_literal') and bcd_literal_bytes(node['value']) is not None):
								self.fail(node, 'bcd24 remainder requires a bcd24 value or integer literal')
							continue
						if node['operator'] in ('*=', '/='):
							if value[0] != 'bcd24' and not (value[0] in ('integer', 'bcd_literal') and bcd_literal_bytes(node['value']) is not None):
								self.fail(node, 'bcd24 multiplication and division require a bcd24 value or integer literal')
							continue
						allowed_values = ('name', 'literal', 'binary', 'call', 'index', 'conversion')
						if node['target']['kind'] not in ('name', 'index') or node['operator'] not in ('=', '+=', '-=') or node['value']['kind'] not in allowed_values:
							self.fail(node, 'unsupported bcd24 assignment or operand')
					elif node['operator'] != '=' and target[0] not in NUMERIC | {'bcd24'}:
						self.fail(node, 'arithmetic assignment requires numeric target')
					elif node['operator'] in ('&=', '|=', '<<=', '>>=') and target[0] not in {'u8', 's8', 'c8', 'b8', 'f8', 'u16', 's16'}:
						self.fail(node, 'bitwise assignment requires an integer target')
					elif node['operator'] in ('<<=', '>>=') and (
						value[0] in ('u16', 's16', 'integer') and
						(value[0] in ('u16', 's16') or
							isinstance(node['value'].get('value'), int) and
								(node['value']['value'] < 0 or node['value']['value'] > 255))):
						self.fail(node['value'], 'shift count must be an 8-bit integer')
				elif target[0] not in NUMERIC | {'bcd24'}: self.fail(node, 'increment and decrement require numeric target')
			elif kind == 'expression_statement': self.expr(node['expression'])
			elif kind == 'return':
				if return_type is None: self.fail(node, 'return outside function')
				if node['value'] is None:
					if return_type[0] != 'void': self.fail(node, 'return value required')
				else:
					if return_type[0] == 'void': self.fail(node, 'void function cannot return a value')
					self.require(return_type, self.expr(node['value']), node['value'])
			elif kind == 'if':
				for branch in node['branches']:
					self.expr(branch['condition'])
					self.block(branch['body'], return_type)
				if node['else'] is not None: self.block(node['else'], return_type)
			elif kind == 'while':
				self.expr(node['condition'])
				self.block(node['body'], return_type)
			elif kind == 'for':
				iteration = node['iterable']
				if iteration['kind'] == 'range':
					start, end = iteration['start'], iteration['end']
					start_type, end_type = self.expr(start)[0], self.expr(end)[0]
					bcd_range = any(t in ('bcd24', 'bcd_literal') for t in (start_type, end_type)) or any(
						bound.get('kind') == 'literal' and bound.get('type') in ('integer', 'hex_integer', 'binary_integer') and
						bound.get('value', 0) > (256 if is_end else 255)
						for bound, is_end in ((start, False), (end, True)))
					if bcd_range:
						for bound, bound_type in ((start, start_type), (end, end_type)):
							if bound_type in ('bcd24', 'bcd_literal'):
								if bound_type == 'bcd_literal' and bcd_literal_bytes(bound) is None:
									self.fail(bound, 'invalid packed BCD range bound')
							elif bound_type == 'integer' and bound.get('kind') == 'literal' and 0 <= bound.get('value', -1) <= 999999:
								pass
							else:
								self.fail(bound, 'bcd24 range bounds must be bcd24 values or integer literals from 0 to 999999')
						iterator_type = 'bcd24'
					else:
						iterator_type = 'u8'
				else:
					collection_type = self.expr(iteration)
					iterator_type = collection_type[1] if collection_type[0] == 'arr' else 'c8' if collection_type[0] == 'str' else 'u8'
				node['iterator_type'] = iterator_type
				self.symbols[node['iterator_symbol']]['type'] = iterator_type
				self.block(node['body'], return_type)

	def check_mutable(self, target):
		"""Reject direct writes through constant declarations and their fields."""
		part = target
		if part['kind'] == 'conversion': self.fail(target, 'cannot assign to a conversion')
		while part['kind'] == 'index':
			if part.get('access') == 'field':
				decl = self.symbols.get(part['index'].get('symbol'), {})
				if decl.get('constant'): self.fail(target, f"cannot modify constant '{decl['name']}'")
			part = part['base']
		if part['kind'] == 'name':
			decl = self.symbols.get(part.get('symbol'), {})
			if decl.get('constant'): self.fail(target, f"cannot modify constant '{decl['name']}'")

	def block_terminates(self, body):
		def literal_truth(node):
			if node['kind'] != 'literal': return None
			if node['type'] == 'keyword': return node['value'] == 'true'
			if isinstance(node.get('value'), int) and 0 <= node['value'] <= 65535: return node['value'] != 0
			return None

		for node in body:
			if node['kind'] == 'return': return True
			if node['kind'] == 'if':
				all_terminate = True
				for branch in node['branches']:
					truth = literal_truth(branch['condition'])
					if truth is False: continue
					if not self.block_terminates(branch['body']): all_terminate = False
					if truth is True: break
				else:
					all_terminate = all_terminate and node['else'] is not None and self.block_terminates(node['else'])
				if all_terminate: return True
			if node['kind'] == 'while':
				if literal_truth(node['condition']) is True: return True
		return False

	def check_collection_writes(self, tree):
		"""Track collection parameters written by WhizLang code, including forwarding calls."""
		functions = {symbol: node for symbol, node in self.symbols.items() if node.get('kind') == 'function'}
		effects = {symbol: set() for symbol in functions}

		def walk(value):
			if isinstance(value, dict):
				yield value
				for child in value.values(): yield from walk(child)
			elif isinstance(value, list):
				for child in value: yield from walk(child)

		def root_symbol(value):
			while value.get('kind') == 'index': value = value['base']
			return value.get('symbol') if value.get('kind') == 'name' else None

		for symbol, function in functions.items():
			parameters = {p['symbol']: i for i, p in enumerate(function['parameters'])
				if canonical(p['type']) in ('str', 'arr', 'tile', 'glyph', 'sprite', 'bitmap')}
			for item in walk(function['body']):
				if item.get('kind') in ('assignment', 'update'):
					root = root_symbol(item['target'])
					if root in parameters: effects[symbol].add(parameters[root])

		changed = True
		while changed:
			changed = False
			for symbol, function in functions.items():
				parameters = {p['symbol']: i for i, p in enumerate(function['parameters'])
					if canonical(p['type']) in ('str', 'arr', 'tile', 'glyph', 'sprite', 'bitmap')}
				for item in walk(function['body']):
					if item.get('kind') != 'call': continue
					for index in effects.get(item['callee'].get('symbol'), ()):
						root = root_symbol(item['arguments'][index])
						if root in parameters and parameters[root] not in effects[symbol]:
							effects[symbol].add(parameters[root]); changed = True

		for item in walk(tree):
			if item.get('kind') != 'call': continue
			for index in effects.get(item['callee'].get('symbol'), ()):
				arg = item['arguments'][index]
				if arg.get('collection_conversion'): continue
				if arg['kind'] == 'literal' and arg.get('type') == 'string':
					self.fail(arg, 'cannot pass a string literal to a function that writes it')
				self.check_mutable(arg)

	def check_recursion(self):
		functions = {symbol: node for symbol, node in self.symbols.items()
			if node.get('kind') == 'function'}
		graph = {symbol: [] for symbol in functions}

		def collect_calls(value, edges):
			if isinstance(value, dict):
				if value.get('kind') == 'function':
					return
				if value.get('kind') == 'call':
					target = value['callee'].get('symbol')
					if target in functions:
						edges.append((target, value))
				for child in value.values(): collect_calls(child, edges)
			elif isinstance(value, list):
				for child in value: collect_calls(child, edges)

		for symbol, function in functions.items():
			collect_calls(function['body'], graph[symbol])
		state = {}
		stack = []

		def visit(symbol):
			state[symbol] = 1
			stack.append(symbol)
			for target, call in graph[symbol]:
				if state.get(target) == 1:
					cycle = stack[stack.index(target):] + [target]
					self.fail(call, 'recursive call cycle: ' + ' -> '.join(functions[item]['name'] for item in cycle))
				if not state.get(target): visit(target)
			stack.pop()
			state[symbol] = 2

		for symbol in functions:
			if not state.get(symbol): visit(symbol)


def analyze(source):
	return analyze_tree(parse(source))


def analyze_tree(tree):
	tree = resolve(tree)
	positioned_glyphs(tree)
	checker = TypeChecker(tree)
	checker.block(tree['body'])
	checker.validate_bcd_constant_arithmetic(tree)
	checker.check_recursion()
	checker.check_collection_writes(tree)
	return tree, checker.warnings


def main():
	cli = argparse.ArgumentParser(description='Analyze WhizLang types and print the annotated tree.')
	cli.add_argument('source', type=Path)
	args = cli.parse_args()
	try:
		tree, warnings = analyze_tree(parse_file(args.source))
		for warning in warnings: print(f'warning: {warning}', file=sys.stderr)
		print(json.dumps(tree, indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
