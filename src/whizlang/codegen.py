# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate an initial ca65 module from a WhizLang program."""

import argparse
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

try:
	from .allocator import Allocator, SIZES, collection_limit, plan_multi_sprite_bank
	from .constant_conversion import constant_conversion
	from .parser import parse_file
	from .semantic import SemanticError, canonical
	from .typecheck import analyze_tree, bcd_literal_bytes
	from .optimizer import optimize, unknown_assembly
	from .assembly_optimizer import expand_overlong_branches, inline_single_call_functions, optimize_assembly, INLINE_OPS
	from .font import CHARS, SELECTORS, ENCODING, FONT_START, FONT_END, positioned_glyphs
	from .graphics_bank import GraphicsBank
	from .graphics_usage import graphics_layout_uses, assembly_allows_bank_only
except ImportError:
	from allocator import Allocator, SIZES, collection_limit, plan_multi_sprite_bank
	from constant_conversion import constant_conversion
	from parser import parse_file
	from semantic import SemanticError, canonical
	from typecheck import analyze_tree, bcd_literal_bytes
	from optimizer import optimize, unknown_assembly
	from assembly_optimizer import expand_overlong_branches, inline_single_call_functions, optimize_assembly, INLINE_OPS
	from font import CHARS, SELECTORS, ENCODING, FONT_START, FONT_END, positioned_glyphs
	from graphics_bank import GraphicsBank
	from graphics_usage import graphics_layout_uses, assembly_allows_bank_only


class CodegenError(SemanticError):
	"""A feature is not supported by the initial generator."""


class Generator:
	def __init__(self, tree):
		max_collection_length = collection_limit(tree)
		tree = optimize(tree)
		layout_uses = graphics_layout_uses(tree, {})
		if assembly_allows_bank_only(tree):
			for function in (n for n in tree['body'] if n['kind'] == 'function'):
				for param in function['parameters']:
					if param.get('reference') and layout_uses.get(param['symbol']) == {'bank'}:
						param['bank_selector_only'] = True
						param['unused'] = True
		self.multi_bank_indices, bank_reservation = plan_multi_sprite_bank(tree, layout_uses)
		self.tree = tree
		allocator = Allocator(max_collection_length, reserve_compiler_scratch=True)
		entries = allocator.allocate(tree, planar_bank=bank_reservation)
		self.allocator = allocator
		self.addresses = {e['symbol']: e['address'] for e in entries}
		self.multi_bank_bases = None
		if bank_reservation:
			self.multi_bank_bases = (self.addresses['writable_graphics_bank_plane_0'],
				self.addresses['writable_graphics_bank_plane_1'])
			for symbol, index in self.multi_bank_indices.items():
				self.addresses[symbol] = self.multi_bank_bases[0] + index * 32
		self.bits = {e['symbol']: e['field_index'] for e in entries if e['category'] == 'bit'}
		self.graphic_results = {}
		self.graphic_result_symbols = {}
		def allocate_graphic_results(value, discard=False):
			if isinstance(value, dict):
				if value.get('kind') == 'call' and value.get('inferred_type') in ('tile', 'glyph', 'sprite') and not discard:
					type_name = value['inferred_type']
					entry = {'name': 'graphic call result', 'symbol': 'graphic_result_' + str(len(self.graphic_results)),
						'modifiers': [], 'location': value.get('location', {'line': 1, 'column': 1})}
					address = allocator.place(entry, SIZES[type_name], 'internal')['address']
					self.graphic_results[id(value)] = address
					self.graphic_result_symbols[id(value)] = entry['symbol']
				for key, child in value.items():
					ignored = (value.get('kind') == 'expression_statement' and key == 'expression') or (value.get('kind') == 'discard' and key == 'value')
					allocate_graphic_results(child, ignored)
			elif isinstance(value, list):
				for child in value: allocate_graphic_results(child)
		allocate_graphic_results(tree)
		self.loop_state = {}
		def allocate_loops(value):
			if isinstance(value, dict):
				if value.get('kind') == 'for':
					entry = {'name': 'loop state', 'symbol': 'loop_state_' + value['iterator_symbol'],
						'modifiers': [], 'location': value['location']}
					size = (3 if value.get('iterator_type') == 'bcd24' else 2) if value['iterable']['kind'] == 'range' else 4
					self.loop_state[value['iterator_symbol']] = allocator.place(entry, size, 'internal')['address']
				for child in value.values(): allocate_loops(child)
			elif isinstance(value, list):
				for child in value: allocate_loops(child)
		allocate_loops(tree)
		self.symbols = {}
		self.collect(tree)
		layout_uses = self.check_graphics_layouts({})
		banked_returns = []
		def find_banked_returns(value):
			if isinstance(value, dict):
				if value.get('kind') == 'call':
					function = self.symbols.get(value['callee'].get('symbol'), {})
					for argument, parameter in zip(value['arguments'], function.get('parameters', [])):
						if ('bank' in layout_uses.get(parameter['symbol'], set()) and argument.get('kind') == 'call'
								and argument.get('inferred_type') in ('tile', 'sprite')):
							if argument['inferred_type'] == 'sprite' and 'f015' in layout_uses.get(parameter['symbol'], set()):
								self.fail(argument, 'returned sprite requires both F015 and selector-bank layouts')
							banked_returns.append(argument)
				for child in value.values(): find_banked_returns(child)
			elif isinstance(value, list):
				for child in value: find_banked_returns(child)
		find_banked_returns(tree)
		writable_images = [symbol for symbol, uses in layout_uses.items()
			if 'bank' in uses and symbol not in allocator.parameter_functions
			and symbol in self.symbols and canonical(self.symbols[symbol].get('type')) in ('tile', 'sprite')
			and not self.symbols[symbol].get('constant')]
		if len(banked_returns) > 1 or (banked_returns and writable_images):
			self.fail(banked_returns[-1], 'a writable graphics bank cannot currently be mixed with other graphics')
		self.banked_return_id = id(banked_returns[0]) if banked_returns else None
		if banked_returns:
			result = banked_returns[0]
			symbol = self.graphic_result_symbols[id(result)]
			self.addresses[symbol] = self.graphic_results[id(result)]
			self.symbols[symbol] = {'kind': 'declaration', 'name': 'banked graphic return', 'symbol': symbol,
				'type': result['inferred_type'], 'constant': False, 'location': result['location']}
			writable_images.append(symbol)
		if len(writable_images) > 1 and set(writable_images) != set(self.multi_bank_indices):
			self.fail(self.symbols[writable_images[1]], 'a writable graphics bank cannot currently be mixed with other graphics')
		writable_image = writable_images[0] if writable_images else None
		self.writable_bank_sprites = {symbol for symbol in writable_images
			if canonical(self.symbols[symbol]['type']) == 'sprite'}
		self.writable_bank_sprite = writable_image if writable_image and canonical(self.symbols[writable_image]['type']) == 'sprite' else None
		if self.writable_bank_sprite and not assembly_allows_bank_only(tree, allow_compositor=True):
			self.fail(self.symbols[self.writable_bank_sprite], 'writable sprite bank requires assembly with known, non-aliasing memory access')
		self.bank_parameter_slots = {}
		for function in (n for n in tree['body'] if n['kind'] == 'function'):
			for param in function['parameters']:
				if 'bank' not in layout_uses.get(param['symbol'], set()): continue
				entry = {'name': 'graphics selector parameter', 'symbol': 'bank_param_' + param['symbol'],
					'modifiers': [], 'location': param['location']}
				self.bank_parameter_slots[param['symbol']] = allocator.place(entry, 1, 'internal')['address']
		self.collection_conversions = {}
		def allocate_collection_conversions(value, direct=False):
			if isinstance(value, dict):
				if value.get('kind') == 'declaration' and value.get('constant'): return
				if value.get('collection_conversion') and not direct:
					source = self.symbols[value['value']['symbol']]
					capacity = allocator.max_collection_length if source['symbol'] in allocator.parameter_functions else allocator.size(source) - 1
					entry = {'name': 'collection conversion', 'symbol': 'collection_conversion_' + str(len(self.collection_conversions)), 'modifiers': [], 'location': value['location']}
					address = allocator.place(entry, capacity + 1, 'internal')['address']
					self.collection_conversions[id(value)] = (address, capacity)
				for key, child in value.items():
					is_direct = key == 'value' and value.get('kind') in ('declaration', 'assignment') and isinstance(child, dict) and child.get('collection_conversion')
					allocate_collection_conversions(child, is_direct)
			elif isinstance(value, list):
				for child in value: allocate_collection_conversions(child)
		allocate_collection_conversions(tree)
		self.scratch = allocator.compiler_scratch
		def has_index(value):
			if isinstance(value, dict): return value.get('kind') == 'index' or any(has_index(v) for v in value.values())
			if isinstance(value, list): return any(has_index(v) for v in value)
			return False
		self.index_scratch = None
		if has_index(tree):
			scratch = {'name': 'index scratch', 'symbol': 'index_scratch', 'modifiers': [],
				'location': {'line': 1, 'column': 1}}
			self.index_scratch = allocator.place(scratch, 2, 'internal')['address']
		def needs_bcd_index_write(value):
			if isinstance(value, dict):
				target = value.get('target', {})
				return (value.get('kind') in ('assignment', 'update') and target.get('kind') == 'index' and target.get('inferred_type') == 'bcd24') or any(needs_bcd_index_write(v) for v in value.values())
			if isinstance(value, list): return any(needs_bcd_index_write(v) for v in value)
			return False
		self.bcd_index_snapshot = None
		if needs_bcd_index_write(tree):
			entry = {'name': 'bcd indexed value', 'symbol': 'bcd_index_snapshot', 'modifiers': [], 'location': {'line': 1, 'column': 1}}
			self.bcd_index_snapshot = allocator.place(entry, 3, 'internal')['address']
			self.addresses['bcd_index_snapshot'] = self.bcd_index_snapshot
		def graphic_snapshot_size(value):
			if isinstance(value, dict):
				target = value.get('target', {})
				size = SIZES.get(target.get('inferred_type'), 0) if value.get('kind') == 'assignment' and target.get('kind') == 'index' and target.get('inferred_type') in ('tile', 'glyph', 'sprite') else 0
				return max([size] + [graphic_snapshot_size(v) for v in value.values()])
			if isinstance(value, list): return max([0] + [graphic_snapshot_size(v) for v in value])
			return 0
		self.graphic_snapshot = None
		snapshot_size = graphic_snapshot_size(tree)
		if snapshot_size:
			scratch = {'name': 'graphic snapshot', 'symbol': 'graphic_snapshot', 'modifiers': [], 'location': {'line': 1, 'column': 1}}
			self.graphic_snapshot = allocator.place(scratch, snapshot_size, 'internal')['address']
		def needs_bitmap_copy(value):
			if isinstance(value, dict):
				return (value.get('kind') == 'assignment' and value.get('target', {}).get('inferred_type') == 'bitmap') or (value.get('kind') == 'declaration' and canonical(value.get('type', '')) == 'bitmap' and (value.get('value') or {}).get('kind') == 'name') or any(needs_bitmap_copy(v) for v in value.values())
			if isinstance(value, list): return any(needs_bitmap_copy(v) for v in value)
			return False
		self.bitmap_copy_state = None
		if needs_bitmap_copy(tree):
			scratch = {'name': 'bitmap copy state', 'symbol': 'bitmap_copy_state', 'modifiers': ['zeropage'], 'location': {'line': 1, 'column': 1}}
			self.bitmap_copy_state = allocator.place(scratch, 4, 'internal')['address']
		def needs_collection_copy(value):
			if isinstance(value, dict):
				return (value.get('kind') == 'assignment' and value.get('target', {}).get('inferred_type') in ('arr', 'str')) or (value.get('kind') == 'declaration' and not value.get('constant') and canonical(value.get('type', '')) in ('arr', 'str') and (value.get('value') or {}).get('kind') in ('name', 'conversion')) or any(needs_collection_copy(v) for v in value.values())
			if isinstance(value, list): return any(needs_collection_copy(v) for v in value)
			return False
		self.collection_count = None
		if needs_collection_copy(tree):
			scratch = {'name': 'collection copy count', 'symbol': 'collection_count', 'modifiers': [], 'location': {'line': 1, 'column': 1}}
			self.collection_count = allocator.place(scratch, 1, 'internal')['address']
		def needs_arithmetic(value):
			if isinstance(value, dict):
				bcd_comparison = value.get('kind') == 'binary' and value.get('operator') in ('==', '!=', '<>', '<', '>', '<=', '>=') and any(operand.get('inferred_type') in ('bcd24', 'bcd_literal') for operand in (value.get('left', {}), value.get('right', {})))
				bcd_range = value.get('kind') == 'for' and value.get('iterator_type') == 'bcd24'
				return value.get('kind') == 'update' or value.get('bcd_runtime_conversion', False) or (value.get('kind') == 'assignment' and value.get('operator') in ('+=', '-=', '*=', '/=', '%=', '&=', '|=', '<<=', '>>=')) or (value.get('kind') == 'binary' and value.get('operator') in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>')) or bcd_comparison or bcd_range or any(needs_arithmetic(v) for v in value.values())
			if isinstance(value, list): return any(needs_arithmetic(v) for v in value)
			return False
		self.arithmetic = None
		if needs_arithmetic(tree):
			scratch = {'name': 'arithmetic scratch', 'symbol': 'arithmetic',
				'modifiers': [], 'location': {'line': 1, 'column': 1}}
			self.arithmetic = allocator.place(scratch, 13, 'internal')['address']
		self.lines = []
		self.opaque_lines = set()
		self.early_bitmap_headers = {}
		self.data = []
		self.typed_graphic_labels = {}
		self.graphics_bank = GraphicsBank()
		self.graphics_bank_selectors = {}
		self.writable_bank_symbol = writable_image
		self.dynamic_graphics_arrays = set()
		self.dynamic_bank_arguments = False
		def find_dynamic_graphics(value):
			if isinstance(value, dict):
				if value.get('access') in ('selector', 'plane_zero', 'plane_one'):
					image = value['base']
					if image['kind'] == 'index' and self.bank_static_index(image['index']) is None:
						self.dynamic_graphics_arrays.add(image['base']['symbol'])
				if value.get('kind') == 'call':
					function = self.symbols.get(value['callee'].get('symbol'), {})
					for arg, param in zip(value['arguments'], function.get('parameters', [])):
						if (param['symbol'] in self.bank_parameter_slots and arg.get('kind') == 'index'
								and arg['base'].get('kind') == 'name' and arg['base'].get('inferred_type') == 'arr'
								and self.bank_static_index(arg['index']) is None):
							self.dynamic_graphics_arrays.add(arg['base']['symbol'])
							self.dynamic_bank_arguments = True
				for child in value.values(): find_dynamic_graphics(child)
			elif isinstance(value, list):
				for child in value: find_dynamic_graphics(child)
		find_dynamic_graphics(tree)
		if self.dynamic_bank_arguments:
			entry = {'name': 'graphics argument index', 'symbol': 'bank_argument_index',
				'modifiers': [], 'location': {'line': 1, 'column': 1}}
			self.addresses[entry['symbol']] = allocator.place(entry, 1, 'internal')['address']
			self.symbols[entry['symbol']] = {'kind': 'declaration', 'name': entry['name'],
				'symbol': entry['symbol'], 'type': 'u8'}
		self.string_labels = {}
		self.font_positions = positioned_glyphs(tree)
		self.constant_labels = {decl['symbol']: 'wl_font_' + decl['symbol'] for _, decl in self.font_positions}
		self.serial = 0
		self.return_label = None
		self.return_type = None

	def collect(self, value):
		if isinstance(value, dict):
			if value.get('iterator_symbol'):
				self.symbols[value['iterator_symbol']] = {'kind': 'declaration', 'name': value['iterator'],
					'symbol': value['iterator_symbol'], 'type': value.get('iterator_type', 'u8'), 'element_type': None}
			if value.get('kind') in ('declaration', 'function') and value.get('symbol'):
				self.symbols[value['symbol']] = value
			for child in value.values(): self.collect(child)
		elif isinstance(value, list):
			for child in value: self.collect(child)

	def fail(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise CodegenError(f"{prefix}{message} at line {loc['line']}, column {loc['column']}")

	def emit(self, *lines):
		self.lines.extend(lines)

	def label(self, prefix):
		self.serial += 1
		return f'wl_{prefix}_{self.serial}'

	def address(self, node):
		symbol = node.get('symbol')
		if symbol not in self.addresses: self.fail(node, 'value has no allocated RAM address')
		return self.addresses[symbol]

	def char(self, char, node):
		if char not in ENCODING: self.fail(node, f'character {char!r} is not in the F012 encoding')
		return ENCODING[char]

	def graphic_bytes(self, value, node, type_name, active=None):
		"""Encode glyph rows or tile rows in their planar storage order."""
		if value is None: self.fail(node, f'{type_name} requires an initializer')
		if value.get('typed_graphic_literal'):
			return [0] * SIZES[type_name]
		if value['kind'] == 'name':
			decl = self.symbols[value['symbol']]
			if not decl.get('constant') or canonical(decl['type']) != type_name:
				self.fail(node, f'constant {type_name} requires a constant {type_name} initializer')
			active = set() if active is None else active
			if decl['symbol'] in active: self.fail(node, f"circular constant '{decl['name']}'")
			active.add(decl['symbol'])
			try: return self.graphic_bytes(decl.get('value'), node, type_name, active)
			finally: active.remove(decl['symbol'])
		if value['kind'] != type_name:
			self.fail(node, f'{type_name} initializer requires eight rows')
		if type_name == 'bitmap':
			width, height = value['width'], value['height']
			if 'packed' in value: return [width, height] + value['packed']
			data = [width, height]
			for plane in range(2):
				for column in range(width // 8):
					for row in value['rows']:
						byte = 0
						for pixel in row[column * 8:column * 8 + 8]: byte = (byte << 1) | ((int(pixel) >> plane) & 1)
						data.append(byte)
			return data
		if type_name == 'sprite' and 'rows' in value:
			return self.graphic_bytes({'kind': 'bitmap', 'width': 16, 'height': 16, 'rows': value['rows']}, node, 'bitmap')[2:]
		if 'packed' in value:
			if len(value['packed']) != SIZES[type_name]:
				self.fail(node, f'packed {type_name} initializer has the wrong byte count')
			return [self.literal(byte) for byte in value['packed']]
		if len(value.get('rows', [])) != 8: self.fail(node, f'{type_name} initializer requires eight rows')
		planes = [[] for _ in range(2 if type_name == 'tile' else 1)]
		for row in value['rows']:
			if len(row) != 8 or any(pixel not in ('0123' if type_name == 'tile' else '01') for pixel in row):
				self.fail(node, f'{type_name} row requires eight valid digits')
			for plane in range(len(planes)):
				byte = 0
				for pixel in row: byte = (byte << 1) | ((int(pixel) >> plane) & 1)
				planes[plane].append(byte)
		return [byte for plane in planes for byte in plane]

	def bank_constant_graphic(self, decl, node):
		"""Reserve a selector for a constant image, emitting its planes on demand."""
		if self.writable_bank_symbol is not None:
			self.fail(node, 'a writable graphics bank cannot currently be mixed with other graphics')
		symbol = decl['symbol']
		if symbol in self.graphics_bank_selectors:
			return self.graphics_bank_selectors[symbol]
		kind = canonical(decl['type'])
		if kind not in ('tile', 'sprite') or not decl.get('constant'):
			self.fail(node, 'graphics bank currently requires a constant tile or sprite')
		data = self.graphic_bytes(decl.get('value'), node, kind, {symbol})
		try:
			selector = self.graphics_bank.add(kind, data)
		except ValueError as error:
			self.fail(node, str(error))
		self.graphics_bank_selectors[symbol] = selector
		return selector

	def bank_static_index(self, value):
		"""Evaluate simple numeric constant indexes without allocating bank slots."""
		def constant(node, active):
			kind = node.get('kind')
			if kind == 'literal': return True
			if kind == 'name':
				symbol = node.get('symbol')
				decl = self.symbols.get(symbol, {})
				if not decl.get('constant') or symbol in active: return False
				return constant(decl.get('value') or {}, active | {symbol})
			if kind == 'unary' and node.get('operator') in ('+', '-'):
				return constant(node['operand'], active)
			if kind == 'binary' and node.get('operator') in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>'):
				return constant(node['left'], active) and constant(node['right'], active)
			return False
		if not constant(value, set()): return None
		decl = {'name': 'graphics index', 'symbol': ':graphics_index', 'type': 'u16', 'value': value}
		return self.constant_number(decl, value)

	def bank_graphic_access(self, node):
		image = node['base']
		if image['kind'] == 'name':
			decl = self.symbols[image['symbol']]
			if not decl.get('constant') and not decl.get('reference') and canonical(decl['type']) in ('tile', 'sprite'):
				if image['symbol'] in self.multi_bank_indices:
					return self.multi_bank_indices[image['symbol']] * 4
				if self.graphics_bank_selectors or self.writable_bank_symbol not in (None, image['symbol']):
					self.fail(node, 'a writable graphics bank cannot currently be mixed with other graphics')
				self.writable_bank_symbol = image['symbol']
				return 0
			return self.bank_constant_graphic(decl, node)
		collection = self.symbols[image['base']['symbol']]
		if not collection.get('constant'):
			self.fail(node, 'graphics bank currently requires a constant array')
		_, items = self.constant_collection_value(collection, node)
		if not items or items['kind'] != 'list': self.fail(node, 'graphics bank requires a constant array initializer')
		index = self.bank_static_index(image['index'])
		if index is None: index = 0
		if not 0 <= index < len(items['items']): self.fail(node, 'graphics bank array index is out of bounds')
		decl = {'symbol': collection['symbol'] + ':bank:' + str(index),
			'type': collection['element_type'], 'constant': True, 'value': items['items'][index]}
		return self.bank_constant_graphic(decl, node)

	def writable_bank_plane(self, node):
		"""Resolve a writable bank base, including through parameters."""
		if self.writable_bank_symbol is None: return None
		image = node['base']
		if (image.get('symbol') != self.writable_bank_symbol and image.get('symbol') not in self.multi_bank_indices
				and image.get('symbol') not in self.bank_parameter_slots):
			return None
		if self.multi_bank_bases is not None:
			return self.multi_bank_bases[1 if node['access'] == 'plane_one' else 0]
		address = self.addresses[self.writable_bank_symbol]
		if node['access'] == 'plane_one':
			address += SIZES[canonical(self.symbols[self.writable_bank_symbol]['type'])] // 2
		return address

	def reserve_dynamic_graphics_arrays(self):
		for symbol in sorted(self.dynamic_graphics_arrays):
			collection = self.symbols[symbol]
			if not collection.get('constant'):
				self.fail(collection, 'graphics bank currently requires a constant array')
			_, items = self.constant_collection_value(collection, collection)
			if not items or items['kind'] != 'list' or not items['items']:
				self.fail(collection, 'dynamically indexed graphics bank requires a nonempty constant array')
			for index, item in enumerate(items['items']):
				decl = {'symbol': symbol + ':bank:' + str(index), 'type': collection['element_type'],
					'constant': True, 'value': item}
				self.bank_constant_graphic(decl, collection)

	def check_graphics_layouts(self, consumers):
		"""Check concrete mutable sprites after propagating consumer layouts."""
		uses = graphics_layout_uses(self.tree, consumers)
		for symbol, layouts in uses.items():
			decl = self.symbols.get(symbol)
			if not decl or decl.get('kind') != 'declaration' or decl.get('constant') or symbol in self.allocator.parameter_functions:
				continue
			kind = canonical(decl['type'])
			if kind == 'arr': kind = canonical(decl.get('element_type'))
			if kind == 'sprite' and {'f015', 'bank'} <= layouts:
				self.fail(decl, f"mutable sprite '{decl['name']}' requires both F015 and selector-bank layouts")
		return uses

	def emit_graphics_bank(self):
		"""Emit stable labels for the plane bases when at least one slot is used."""
		if not self.graphics_bank_selectors:
			return
		for plane, data in enumerate(self.graphics_bank.planes):
			self.emit(f'wl_graphics_plane_{plane}:')
			for offset in range(0, len(data), 16):
				self.emit('\t.byte ' + ', '.join(f'${value:02X}' for value in data[offset:offset + 16]))

	def collection_capacity(self, node):
		if node.get('collection_conversion'):
			source = self.symbols[node['value']['symbol']]
			return self.allocator.max_collection_length if source['symbol'] in self.allocator.parameter_functions else self.allocator.size(source) - 1
		if node['kind'] == 'literal' and node.get('type') == 'string': return len(node['value'])
		if node['kind'] not in ('name', 'declaration'): self.fail(node, 'collection assignment requires a named value or string literal')
		decl = self.symbols[node['symbol']]
		if decl in self.parameters: self.fail(node, 'collection assignment requires a known capacity; parameter capacity is unknown')
		size = self.allocator.size(decl)
		element = canonical(decl['element_type']) if canonical(decl['type']) == 'arr' else 'c8'
		return (size - 1) // SIZES[element]

	def copy_collection(self, target, value):
		if target['kind'] not in ('name', 'declaration'): self.fail(target, 'collection assignment requires a named destination')
		capacity = self.collection_capacity(target)
		source_capacity = self.collection_capacity(value)
		if source_capacity > capacity:
			self.fail(value, f'collection source capacity {source_capacity} exceeds destination capacity {capacity}')
		if value.get('collection_conversion'):
			self.convert_collection(value, self.address(target))
			return
		decl = self.symbols[target['symbol']]
		element = canonical(decl['element_type']) if canonical(decl['type']) == 'arr' else 'c8'
		if element not in SIZES: self.fail(target, 'unsupported collection element type')
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}',
			'\tldy #$00', f'\tlda (${self.scratch:02X}),y', f'\tsta ${self.address(target):04X}',
			f'\tsta ${self.collection_count:04X}', '\tldx #$00')
		loop, done = self.label('collection_copy'), self.label('collection_copy_done')
		self.emit(loop + ':', f'\tlda ${self.collection_count:04X}', f'\tbeq {done}')
		for _ in range(SIZES[element]):
			self.emit('\tiny', f'\tlda (${self.scratch:02X}),y', f'\tsta ${self.address(target) + 1:04X},x', '\tinx')
		self.emit(f'\tdec ${self.collection_count:04X}', f'\tjmp {loop}', done + ':')

	def convert_collection(self, node, address=None):
		"""Materialize a length-prefixed 8-bit collection conversion."""
		if address is None: address = self.collection_conversions[id(node)][0]
		self.load_address_word(node['value'])
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}',
			'\tldy #$00', f'\tlda (${self.scratch:02X}),y', f'\tsta ${address:04X}', '\tldx #$00')
		loop, done = self.label('collection_convert'), self.label('collection_convert_done')
		self.emit(loop + ':', f'\tcpx ${address:04X}', f'\tbeq {done}', '\tiny', f'\tlda (${self.scratch:02X}),y')
		if node['source_element_type'] == 'b8' or node.get('inferred_element_type') == 'b8':
			zero, ready = self.label('collection_zero'), self.label('collection_ready')
			self.emit(f'\tbeq {zero}', '\tlda #$01', f'\tjmp {ready}', zero + ':', '\tlda #$00', ready + ':')
		self.emit(f'\tsta ${address + 1:04X},x', '\tinx', f'\tjmp {loop}', done + ':',
			f'\tlda #${address & 255:02X}', f'\tldx #${address >> 8:02X}')

	def copy_graphic(self, value, address, type_name):
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		source = f'(${self.scratch:02X}),y'
		if self.optimize_assembly_output and value['kind'] == 'name':
			decl = self.symbols[value['symbol']]
			if not decl.get('reference'):
				if decl.get('constant'):
					source = self.constant_label(decl, value) + ',y'
				else:
					source = f'${self.address(value):04X},y'
		loop = self.label(type_name + '_copy')
		self.emit('\tldy #$00', loop + ':', f'\tlda {source}', f'\tsta ${address:04X},y',
			'\tiny', f'\tcpy #${SIZES[type_name]:02X}', f'\tbne {loop}')

	def sprite_bank_address(self, symbol, offset):
		if symbol in self.multi_bank_indices:
			return self.multi_bank_bases[offset // 32] + self.multi_bank_indices[symbol] * 32 + offset % 32
		return self.addresses[symbol] + offset

	def copy_sprite_to_bank(self, value, address, symbol=None):
		"""Snapshot a normal sprite, then write its quadrants in selector order."""
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		for offset in range(64):
			self.emit(f'\tldy #${offset:02X}', f'\tlda (${self.scratch:02X}),y', '\tpha')
		for offset in reversed(range(64)):
			block = offset & 0x18
			destination = offset ^ 0x18 if block in (0x08, 0x10) else offset
			actual = self.sprite_bank_address(symbol, destination) if symbol in self.multi_bank_indices else address + destination
			self.emit('\tpla', f'\tsta ${actual:04X}')

	def copy_sprite_to_bank_reference(self, value, target):
		"""Snapshot a normal sprite and write reordered bytes through a parameter."""
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		for offset in range(64):
			self.emit(f'\tldy #${offset:02X}', f'\tlda (${self.scratch:02X}),y', '\tpha')
		if self.multi_bank_bases is not None:
			base = self.multi_bank_bases[1]
			selector = self.bank_parameter_slots[target['symbol']]
			self.emit(f'\tlda ${selector:04X}', '\tasl a', '\tasl a', '\tasl a', '\tclc',
				f'\tadc #${base & 255:02X}', f'\tsta ${self.scratch:02X}',
				f'\tlda #${base >> 8:02X}', '\tadc #$00', f'\tsta ${self.scratch + 1:02X}')
		else:
			self.load_address_word(target)
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		for offset in reversed(range(64)):
			if self.multi_bank_bases is not None and offset == 31:
				self.load_address_word(target)
				self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
			block = offset & 0x18
			destination = offset ^ 0x18 if block in (0x08, 0x10) else offset
			if self.multi_bank_bases is not None: destination %= 32
			self.emit('\tpla', f'\tldy #${destination:02X}', f'\tsta (${self.scratch:02X}),y')

	def bitmap_shape(self, node, active=None):
		if node.get('kind') == 'bitmap': return node['width'], node['height']
		if node.get('kind') not in ('name', 'declaration'): self.fail(node, 'bitmap dimensions must be known')
		decl = self.symbols[node['symbol']]
		active = set() if active is None else active
		if decl['symbol'] in active: self.fail(node, 'circular bitmap initializer')
		if decl.get('reference') or not decl.get('value'): self.fail(node, 'bitmap dimensions must be known for copying')
		active.add(decl['symbol'])
		try: return self.bitmap_shape(decl['value'], active)
		finally: active.remove(decl['symbol'])

	def copy_bitmap(self, source, target):
		def known_shape(value):
			if value.get('kind') == 'name' and self.symbols[value['symbol']].get('reference'): return None
			return self.bitmap_shape(value)
		source_shape, target_shape = known_shape(source), known_shape(target)
		if source_shape is not None and target_shape is not None and source_shape != target_shape:
			self.fail(source, 'bitmap dimensions must match when copying')
		state = self.bitmap_copy_state
		self.load_address_word(source)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		target_address = {'kind': 'name', 'symbol': target['symbol']} if target.get('kind') == 'declaration' else target
		self.load_address_word(target_address)
		self.emit(f'\tsta ${state:04X}', f'\tstx ${state + 1:04X}')
		done, outer, inner = self.label('bitmap_copy_done'), self.label('bitmap_copy_column'), self.label('bitmap_copy_row')
		self.emit('\tldy #$00', f'\tlda (${self.scratch:02X}),y', f'\tcmp (${state:02X}),y', f'\tbne {done}',
			'\tlsr a', '\tlsr a', '\tlsr a', '\tasl a', f'\tsta ${state + 2:04X}',
			'\tiny', f'\tlda (${self.scratch:02X}),y', f'\tcmp (${state:02X}),y', f'\tbne {done}', f'\tsta ${state + 3:04X}')
		for pointer in (self.scratch, state):
			self.emit('\tclc', f'\tlda ${pointer:02X}', '\tadc #$02', f'\tsta ${pointer:02X}',
				f'\tlda ${pointer + 1:02X}', '\tadc #$00', f'\tsta ${pointer + 1:02X}')
		self.emit(outer + ':', '\tldy #$00', inner + ':', f'\tlda (${self.scratch:02X}),y',
			f'\tsta (${state:02X}),y', '\tiny', f'\tcpy ${state + 3:04X}', f'\tbne {inner}')
		for pointer in (self.scratch, state):
			self.emit('\tclc', f'\tlda ${pointer:02X}', f'\tadc ${state + 3:04X}', f'\tsta ${pointer:02X}',
				f'\tlda ${pointer + 1:02X}', '\tadc #$00', f'\tsta ${pointer + 1:02X}')
		self.emit(f'\tdec ${state + 2:04X}', f'\tbne {outer}', done + ':')

	def copy_graphic_to_reference(self, value, target, type_name):
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		for byte in range(SIZES[type_name]):
			self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', '\tpha')
		self.load_address(target, 0)
		self.emit(f'\tsta ${self.scratch:02X}')
		self.load_address(target, 1)
		self.emit(f'\tsta ${self.scratch + 1:02X}')
		for byte in reversed(range(SIZES[type_name])):
			self.emit('\tpla', f'\tldy #${byte:02X}', f'\tsta (${self.scratch:02X}),y')

	def copy_graphic_to_index(self, value, target, type_name):
		self.index_pointer(target, writing=True)
		self.save_index_pointer()
		self.load_address_word(value)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		for byte in range(SIZES[type_name]):
			self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', f'\tsta ${self.graphic_snapshot + byte:04X}')
		self.restore_index_pointer()
		for byte in range(SIZES[type_name]):
			self.emit(f'\tlda ${self.graphic_snapshot + byte:04X}', f'\tldy #${byte:02X}', f'\tsta (${self.scratch:02X}),y')

	def string_label(self, node):
		value = node['value']
		label = self.label('string')
		data = [len(value)] + [self.char(c, node) for c in value]
		self.data.extend([label + ':', '\t.byte ' + ', '.join(f'${v:02X}' for v in data)])
		return label

	def literal(self, node):
		if node['type'] == 'character':
			if len(node['value']) != 1: self.fail(node, 'character literal must have one character')
			return self.char(node['value'], node)
		if node['type'] == 'keyword': return int(node['value'] == 'true')
		if isinstance(node['value'], int): return node['value']
		self.fail(node, 'unsupported literal')

	def constant_collection_value(self, decl, node):
		active = set()
		while True:
			if decl['symbol'] in active: self.fail(node, f"circular constant '{decl['name']}'")
			active.add(decl['symbol'])
			value = decl.get('value')
			if not value or value['kind'] != 'name': return decl, value
			decl = self.symbols[value['symbol']]
			if not decl.get('constant'): self.fail(node, 'constant collection requires a constant initializer')

	def load_address(self, node, byte):
		if node.get('access') in ('g0', 'g1'):
			self.load_address_word(node['base'])
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
			if node['access'] == 'g1':
				self.emit('\tclc', f'\tlda ${self.scratch:02X}', '\tadc #$08',
					f'\tsta ${self.scratch:02X}', f'\tlda ${self.scratch + 1:02X}',
					'\tadc #$00', f'\tsta ${self.scratch + 1:02X}')
			self.emit(f'\tlda ${self.scratch + byte:02X}')
			return
		if node.get('typed_graphic_literal'):
			label = self.typed_graphic_labels.get(node['inferred_type'])
			if label is None:
				label = self.label('zero_' + node['inferred_type'])
				self.typed_graphic_labels[node['inferred_type']] = label
				self.data.append(label + ':')
				self.data.append('\t.byte ' + ', '.join('$00' for _ in range(SIZES[node['inferred_type']])))
			self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
			return
		if node['kind'] == 'literal' and node['type'] == 'string':
			label = self.string_labels.get(id(node))
			if not label:
				label = self.string_label(node)
				self.string_labels[id(node)] = label
			self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
			return
		if node['kind'] == 'index' and (node.get('access') in ('lo', 'mid', 'hi') or node['base'].get('inferred_type') in ('arr', 'bitmap', 'glyph', 'tile')):
			self.index_pointer(node)
			self.emit(f'\tlda ${self.scratch + byte:02X}')
			return
		if node['kind'] != 'name': self.fail(node, 'expected a named compound value or string literal')
		decl = self.symbols[node['symbol']]
		if decl.get('reference'):
			self.emit(f'\tlda ${self.address(node) + byte:04X}')
			return
		if decl.get('constant'):
			label = self.constant_label(decl, node)
			self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
			return
		addr = self.address(node)
		if decl in self.parameters and canonical(decl['type']) in ('str', 'arr'):
			self.emit(f'\tlda ${addr + byte:04X}')
		else:
			self.emit(f'\tlda #${(addr >> (8 * byte)) & 255:02X}')

	def load_address_word(self, node):
		if node.get('access') in ('g0', 'g1'):
			self.load_address_word(node['base'])
			if node['access'] == 'g1':
				self.emit('\tclc', '\tadc #$08', '\tpha', '\ttxa', '\tadc #$00', '\ttax', '\tpla')
			return
		if node.get('collection_conversion'):
			self.convert_collection(node)
		elif node['kind'] == 'call' and node.get('inferred_type') in ('tile', 'glyph', 'sprite'):
			self.call(node)
			address = self.graphic_results[id(node)]
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
			for byte in range(SIZES[node['inferred_type']]):
				self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', f'\tsta ${address + byte:04X}')
			self.emit(f'\tlda #${address & 255:02X}', f'\tldx #${address >> 8:02X}')
		elif node['kind'] == 'index' and (node.get('access') in ('lo', 'mid', 'hi') or node['base'].get('inferred_type') in ('arr', 'bitmap', 'glyph', 'tile')):
			self.index_pointer(node)
			self.emit(f'\tlda ${self.scratch:02X}', f'\tldx ${self.scratch + 1:02X}')
		else:
			self.load_address(node, 0)
			self.emit('\tpha')
			self.load_address(node, 1)
			self.emit('\ttax', '\tpla')

	def load(self, node, byte=0):
		kind = node['kind']
		if kind == 'literal':
			if node['type'] == 'string': return self.load_address(node, byte)
			value = self.literal(node)
			self.emit(f'\tlda #${(value >> (8 * byte)) & 255:02X}')
		elif kind == 'name':
			decl = self.symbols[node['symbol']]
			if decl.get('constant'):
				type_name = canonical(decl['type'])
				if type_name == 'str':
					return self.load_address(node, byte)
				value = self.scalar_constant(decl, node)
				self.emit(f'\tlda #${(value >> (8 * byte)) & 255:02X}')
			else:
				self.emit(f'\tlda ${self.address(node) + byte:04X}')
		elif kind == 'unary' and node['operator'] == '!':
			if byte:
				self.emit('\tlda #$00')
			else:
				self.load(node['operand'])
				zero = self.label('not_zero')
				done = self.label('not_done')
				self.emit('\tcmp #$00', f'\tbeq {zero}', '\tlda #$00', f'\tjmp {done}', f'{zero}:', '\tlda #$01', f'{done}:')
		elif kind == 'unary' and node['operator'] == '@':
			self.load_address(node['operand'], byte)
		elif kind == 'unary' and node['operator'] == '-':
			self.load(node['operand'], byte)
			if byte == 0:
				self.emit('\teor #$FF', '\tclc', '\tadc #$01')
		elif kind == 'unary' and node['operator'] in ('+', '-') and node['operand']['kind'] == 'literal':
			value = self.literal(node['operand']) * (-1 if node['operator'] == '-' else 1)
			self.emit(f'\tlda #${(value >> (8 * byte)) & 255:02X}')
		elif kind == 'conversion':
			self.convert_value(node)
			if byte == 1: self.emit('\ttxa')
			elif byte == 2: self.emit('\ttya')
		elif kind == 'index':
			if node.get('access') == 'abs':
				self.load_abs(node, byte)
				return
			if node.get('access') in ('selector', 'plane_zero', 'plane_one'):
				param_slot = self.bank_parameter_slots.get(node['base'].get('symbol'))
				if param_slot is not None:
					if node['access'] == 'selector':
						self.emit(f'\tlda ${param_slot:04X}' if byte == 0 else '\tlda #$00')
					else:
						address = self.writable_bank_plane(node)
						if address is not None: self.emit(f'\tlda #${(address >> (8 * byte)) & 255:02X}')
						else:
							label = 'wl_graphics_plane_' + ('0' if node['access'] == 'plane_zero' else '1')
							self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
					return
				selector = self.bank_graphic_access(node)
				image = node['base']
				dynamic = image['kind'] == 'index' and self.bank_static_index(image['index']) is None
				if node['access'] == 'selector':
					if dynamic and byte == 0:
						self.load(image['index'])
						if image['inferred_type'] == 'sprite': self.emit('\tasl a', '\tasl a')
						if selector: self.emit('\tclc', f'\tadc #${selector:02X}')
					else: self.emit(f'\tlda #${selector:02X}' if byte == 0 else '\tlda #$00')
				else:
					if dynamic: self.load(image['index'])
					address = self.writable_bank_plane(node)
					if address is not None:
						self.emit(f'\tlda #${(address >> (8 * byte)) & 255:02X}')
					else:
						label = 'wl_graphics_plane_' + ('0' if node['access'] == 'plane_zero' else '1')
						self.emit(f'\tlda #<{label}' if byte == 0 else f'\tlda #>{label}')
			elif node.get('access') in ('lo', 'mid', 'hi'):
				base = node['base']
				offset = self.byte_offset(node)
				if base['kind'] == 'index' and base['base'].get('inferred_type') == 'arr':
					static = self.static_collection_element(base)
					if static is not None:
						_, value = static
						size = SIZES[static[0]]
						if offset < size:
							self.emit(f'\tlda #${(value >> (8 * offset)) & 255:02X}')
							return
				if base['kind'] == 'name' and base.get('inferred_type') == 'bcd24' and self.symbols[base['symbol']].get('constant'):
					data = self.bcd_bytes(self.symbols[base['symbol']]['value'])
					self.emit(f'\tlda #${data[offset]:02X}')
				elif base['kind'] == 'name': self.load(base, offset)
				elif base.get('inferred_type') == 'bcd24': self.load(base, offset)
				elif base['kind'] == 'index' and base['base'].get('inferred_type') == 'arr':
					self.index_pointer(base)
					self.emit(f'\tldy #${offset:02X}', f'\tlda (${self.scratch:02X}),y')
				else:
					self.load_word(base, base['inferred_type'])
					if offset: self.emit('\ttxa')
			elif node['base'].get('inferred_type') == 'f8': self.load_bit(node)
			elif node.get('base', {}).get('kind') == 'name':
				static = self.static_collection_element(node)
				if static is not None:
					element, value = static
					size = SIZES[element]
					if byte < size:
						self.emit(f'\tlda #${(value >> (8 * byte)) & 255:02X}')
						return
				else:
					self.index_pointer(node)
					known = self.early_bitmap_headers.get(id(node)) if byte == 0 else None
					self.emit(f'\tldy #${byte:02X}',
						f'\tlda #${known:02X}' if known is not None else f'\tlda (${self.scratch:02X}),y')
			else:
				self.index_pointer(node)
				known = self.early_bitmap_headers.get(id(node)) if byte == 0 else None
				self.emit(f'\tldy #${byte:02X}',
					f'\tlda #${known:02X}' if known is not None else f'\tlda (${self.scratch:02X}),y')
		elif kind == 'binary':
			if node.get('inferred_type') == 'bcd24':
				self.bcd_load_registers(node)
				if byte == 1: self.emit('\ttxa')
				elif byte == 2: self.emit('\ttya')
			elif node.get('inferred_type') in ('u16', 's16', 'p16'):
				self.load_word(node, node['inferred_type'])
				if byte: self.emit('\ttxa')
			elif byte == 0: self.binary(node)
			else: self.fail(node, '8-bit expression has no high byte')
		elif kind == 'call':
			self.call(node)
			if node.get('inferred_type') == 'bcd24':
				if byte == 1: self.emit('\ttxa')
				elif byte == 2: self.emit('\ttya')
				return
			if byte:
				if node.get('inferred_type') not in ('u16', 's16', 'p16'):
					self.fail(node, '8-bit function result has no high byte')
				self.emit('\ttxa')
		else:
			self.fail(node, f'unsupported {kind} expression')

	def convert_value(self, node):
		"""Convert one already type-checked scalar, returning low in A, high in X."""
		value = node['value']
		source, target = value['inferred_type'], canonical(node['target_type'])
		if node.get('typed_scalar_literal'):
			raw = self.typed_scalar_literal_number(node)
			data = self.typed_scalar_literal_bytes(raw, target)
			self.emit(f'\tlda #${data[0]:02X}', f'\tldx #${data[1] if len(data) > 1 else 0:02X}')
			if target == 'bcd24': self.emit(f'\tldy #${data[2]:02X}')
			return
		if node.get('bcd_constant_conversion'):
			result = self.bcd_constant_conversion(node)
			self.emit(f'\tlda #${result & 0xff:02X}', f'\tldx #${(result >> 8) & 0xff:02X}')
			if target == 'bcd24': self.emit(f'\tldy #${(result >> 16) & 0xff:02X}')
			return
		if node.get('bcd_runtime_conversion'):
			if source == 'bcd24':
				if target == 'bcd24': self.bcd_load_registers(value)
				else: self.bcd_runtime_to_scalar(value, target)
				return
			self.convert_value({'value': value, 'target_type': 'u16'})
			binary, result = self.arithmetic, self.arithmetic + 4
			self.emit(f'\tsta ${binary:04X}', f'\tstx ${binary + 1:04X}', '\tlda #$00',
				f'\tsta ${result:04X}', f'\tsta ${result + 1:04X}', f'\tsta ${result + 2:04X}', '\tldx #$10')
			loop = self.label('convert_binary_to_bcd')
			self.emit(loop + ':', f'\tasl ${binary:04X}', f'\trol ${binary + 1:04X}', '\tsed')
			for i in range(3): self.emit(f'\tlda ${result + i:04X}', f'\tadc ${result + i:04X}', f'\tsta ${result + i:04X}')
			self.emit('\tcld', '\tdex', f'\tbne {loop}', f'\tlda ${result:04X}', f'\tldx ${result + 1:04X}', f'\tldy ${result + 2:04X}')
			return
		wide = source in ('u16', 's16', 'p16')
		if wide: self.load_word(value, source)
		else: self.load(value); self.emit('\tldx #$00')
		a, b = self.scratch, self.scratch + 1
		self.emit(f'\tsta ${a:02X}', f'\tstx ${b:02X}')
		def label(name): return self.label('convert_' + name)
		def normalize():
			zero, done = label('zero'), label('bool_done')
			self.emit(f'\tlda ${a:02X}', f'\tora ${b:02X}', f'\tbeq {zero}', '\tlda #$01', f'\tjmp {done}', zero + ':', '\tlda #$00', done + ':', f'\tsta ${a:02X}', '\tlda #$00', f'\tsta ${b:02X}')
		if source == 'b8' or target in ('b8', 'b1'): normalize()
		if source == target or target in ('b8', 'b1'):
			pass
		elif source in ('c8', 'f8') or target in ('c8', 'f8'):
			pass
		else:
			# Signed-to-unsigned conversions use magnitude; s16-to-s8 is signed saturation.
			if source in ('s8', 's16') and target != 's16' and not (source == 's16' and target == 's8'):
				positive = label('positive')
				signbyte = b if wide else a
				self.emit(f'\tlda ${signbyte:02X}', f'\tbpl {positive}', '\tsec', '\tlda #$00', f'\tsbc ${a:02X}', f'\tsta ${a:02X}')
				if wide: self.emit('\tlda #$00', f'\tsbc ${b:02X}', f'\tsta ${b:02X}')
				self.emit(positive + ':')
			if source == 's8' and target == 's16':
				positive = label('sign_done')
				self.emit(f'\tlda ${a:02X}', f'\tbpl {positive}', '\tlda #$FF', f'\tsta ${b:02X}', positive + ':')
			elif source == 's16' and target == 's8':
				negative, clampneg, clamppos, done = (label(x) for x in ('negative','clampneg','clamppos','signed_done'))
				self.emit(f'\tlda ${b:02X}', f'\tbmi {negative}', f'\tbne {clamppos}', f'\tlda ${a:02X}', f'\tbmi {clamppos}', f'\tjmp {done}', negative + ':', '\tcmp #$FF', f'\tbne {clampneg}', f'\tlda ${a:02X}', f'\tbpl {clampneg}', f'\tjmp {done}', clampneg + ':', '\tlda #$80', f'\tsta ${a:02X}', f'\tjmp {done}', clamppos + ':', '\tlda #$7F', f'\tsta ${a:02X}', done + ':')
			elif source == 'p8' and target == 'p16':
				for _ in range(4): self.emit(f'\tasl ${a:02X}', f'\trol ${b:02X}')
			elif source == 'p16' and target == 'p8':
				ok, done = label('fixed_ok'), label('fixed_done')
				self.emit(f'\tlda ${b:02X}', '\tcmp #$10', f'\tbcc {ok}', '\tlda #$FF', f'\tsta ${a:02X}', f'\tjmp {done}', ok + ':')
				for _ in range(4): self.emit(f'\tlsr ${b:02X}', f'\tror ${a:02X}')
				self.emit(done + ':')
			else:
				if source == 'p8':
					for _ in range(4): self.emit(f'\tlsr ${a:02X}')
				elif source == 'p16': self.emit(f'\tlda ${b:02X}', f'\tsta ${a:02X}', '\tlda #$00', f'\tsta ${b:02X}')
				if target == 'p8':
					ok, clamp, done = (label(x) for x in ('p8_ok','p8_clamp','p8_done'))
					self.emit(f'\tlda ${b:02X}', f'\tbne {clamp}', f'\tlda ${a:02X}', '\tcmp #$10', f'\tbcc {ok}', clamp + ':', '\tlda #$FF', f'\tsta ${a:02X}', f'\tjmp {done}', ok + ':')
					for _ in range(4): self.emit(f'\tasl ${a:02X}')
					self.emit(done + ':')
				elif target == 'p16':
					ok, done = label('p16_ok'), label('p16_done')
					self.emit(f'\tlda ${b:02X}', f'\tbeq {ok}', '\tlda #$FF', f'\tsta ${a:02X}', f'\tsta ${b:02X}', f'\tjmp {done}', ok + ':', f'\tlda ${a:02X}', f'\tsta ${b:02X}', '\tlda #$00', f'\tsta ${a:02X}', done + ':')
				elif target in ('u8','s8','s16'):
					maximum = 0x7fff if target == 's16' else 0x7f if target == 's8' else 0xff
					if source not in ('b1','b8'):
						ok, clamp, done = (label(x) for x in ('range_ok','range_clamp','range_done'))
						if target == 's16': self.emit(f'\tlda ${b:02X}', '\tcmp #$80', f'\tbcc {ok}')
						else:
							self.emit(f'\tlda ${b:02X}', f'\tbne {clamp}')
							if target == 's8': self.emit(f'\tlda ${a:02X}', '\tcmp #$80', f'\tbcc {ok}', f'\tjmp {clamp}')
							else: self.emit(f'\tjmp {ok}')
						self.emit(clamp + ':', f'\tlda #${maximum & 255:02X}', f'\tsta ${a:02X}')
						if target == 's16': self.emit('\tlda #$7F', f'\tsta ${b:02X}')
						self.emit(f'\tjmp {done}', ok + ':', done + ':')
		self.emit(f'\tldx ${b:02X}', f'\tlda ${a:02X}')

	def bcd_runtime_to_scalar(self, value, target):
		"""Convert the numeric BCD value to a scalar in A, or A/X for a word."""
		data, result, saved, digit = self.arithmetic, self.arithmetic + 4, self.arithmetic + 6, self.arithmetic + 8
		self.bcd_load_registers(value)
		self.emit(f'\tsta ${data:04X}', f'\tstx ${data + 1:04X}', f'\tsty ${data + 2:04X}')
		ordinary = self.label('convert_bcd_ordinary')
		self.emit('\tcmp #$FF', f'\tbne {ordinary}', f'\tlda ${data + 1:04X}', f'\tsta ${data:04X}',
			f'\tlda ${data + 2:04X}', f'\tsta ${data + 1:04X}', '\tlda #$00', f'\tsta ${data + 2:04X}', ordinary + ':')
		if target in ('b8', 'b1'):
			false, done = self.label('convert_bcd_false'), self.label('convert_bcd_bool_done')
			self.emit(f'\tlda ${data:04X}', f'\tora ${data + 1:04X}', f'\tora ${data + 2:04X}',
				f'\tbeq {false}', '\tlda #$01', f'\tjmp {done}', false + ':', '\tlda #$00', done + ':', '\tldx #$00')
			return
		maximum = {'u8': 255, 's8': 127, 'u16': 65535, 's16': 32767, 'p8': 15, 'p16': 255}[target]
		limits = self.bcd_encode(maximum, 3)
		clamp, within, done = (self.label('convert_bcd_' + name) for name in ('clamp', 'within', 'done'))
		for i in reversed(range(3)):
			self.emit(f'\tlda ${data + i:04X}', f'\tcmp #${limits[i]:02X}', f'\tbcc {within}', '\tbeq :+', f'\tjmp {clamp}', ':')
		self.emit(within + ':', '\tlda #$00', f'\tsta ${result:04X}', f'\tsta ${result + 1:04X}')
		for byte in reversed(range(3)):
			for high in (True, False):
				self.emit(f'\tlda ${data + byte:04X}')
				if high: self.emit('\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a')
				self.emit('\tand #$0F', f'\tsta ${digit:04X}',
					f'\tlda ${result:04X}', f'\tsta ${saved:04X}', f'\tlda ${result + 1:04X}', f'\tsta ${saved + 1:04X}',
					f'\tasl ${result:04X}', f'\trol ${result + 1:04X}', f'\tasl ${result:04X}', f'\trol ${result + 1:04X}',
					'\tclc', f'\tlda ${result:04X}', f'\tadc ${saved:04X}', f'\tsta ${result:04X}',
					f'\tlda ${result + 1:04X}', f'\tadc ${saved + 1:04X}', f'\tsta ${result + 1:04X}',
					f'\tasl ${result:04X}', f'\trol ${result + 1:04X}', '\tclc',
					f'\tlda ${result:04X}', f'\tadc ${digit:04X}', f'\tsta ${result:04X}',
					f'\tlda ${result + 1:04X}', '\tadc #$00', f'\tsta ${result + 1:04X}')
		if target == 'p8':
			for _ in range(4): self.emit(f'\tasl ${result:04X}')
		elif target == 'p16':
			self.emit(f'\tlda ${result:04X}', f'\tsta ${result + 1:04X}', '\tlda #$00', f'\tsta ${result:04X}')
		self.emit(f'\tjmp {done}', clamp + ':')
		clamped = {'u8': 0xff, 's8': 0x7f, 'u16': 0xffff, 's16': 0x7fff, 'p8': 0xff, 'p16': 0xffff}[target]
		self.emit(f'\tlda #${clamped & 0xff:02X}', f'\tsta ${result:04X}',
			f'\tlda #${clamped >> 8:02X}', f'\tsta ${result + 1:04X}', done + ':',
			f'\tldx ${result + 1:04X}', f'\tlda ${result:04X}')

	def binary(self, node):
		op = node['operator']
		if op in ('==', '!=', '<>', '<', '>=', '>', '<='):
			self.comparison(node)
		elif op in ('&&', '||'):
			self.logical(node)
		elif op in ('&', '|') and node.get('inferred_type') in (
				'u8', 's8', 'c8', 'b8', 'f8'):
			self.byte_bitwise(node)
		elif op in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>'):
			type_name = node.get('inferred_type')
			self.expression_arithmetic(node, type_name if type_name in ('s8', 'p8') else 'u8')
		else:
			self.fail(node, f'operator {op} is not supported yet')

	def byte_bitwise(self, node):
		"""Evaluate a bytewise AND/OR without using the general arithmetic workspace."""
		right = self.arithmetic + 4
		self.arithmetic_load(node['left'], 0, node.get('inferred_type'))
		self.emit('\tpha')
		self.arithmetic_load(node['right'], 0, node.get('inferred_type'))
		self.emit(f'\tsta ${right:04X}', '\tpla',
			f"\t{'and' if node['operator'] == '&' else 'ora'} ${right:04X}")

	def requires_word(self, node):
		if node.get('inferred_type') in ('u16', 's16', 'p16'): return True
		if node.get('kind') == 'literal' and isinstance(node.get('value'), int): return node['value'] > 255
		if node.get('inferred_type') == 'integer' and node.get('kind') == 'binary':
			return self.requires_word(node['left']) or self.requires_word(node['right'])
		if node.get('inferred_type') == 'integer' and node.get('kind') == 'unary':
			return self.requires_word(node['operand'])
		return False

	def truth(self, value):
		"""Load zero for false and a nonzero value for true, considering both word bytes."""
		if value.get('inferred_type') == 'bcd24':
			self.bcd_load_registers(value)
			ordinary = self.label('bcd_truth_ordinary')
			self.emit('\tcmp #$FF', f'\tbne {ordinary}', '\tlda #$00', ordinary + ':',
				f'\tsta ${self.scratch:02X}', '\ttxa', f'\tora ${self.scratch:02X}',
				f'\tsta ${self.scratch:02X}', '\ttya', f'\tora ${self.scratch:02X}')
			return
		wide = self.requires_word(value)
		if wide:
			self.load_word(value, value.get('inferred_type') if value.get('inferred_type') in ('u16', 's16', 'p16') else 'u16')
			self.emit('\tpha', '\ttxa', f'\tsta ${self.scratch:02X}', '\tpla', f'\tora ${self.scratch:02X}')
		else:
			self.load(value)

	def logical(self, node):
		short, done = self.label('logical_short'), self.label('logical_done')
		is_and = node['operator'] == '&&'
		for operand in (node['left'], node['right']):
			proceed = self.label('logical_continue')
			self.truth(operand)
			self.emit('\tcmp #$00', f"\t{'bne' if is_and else 'beq'} {proceed}",
				f'\tjmp {short}', proceed + ':')
		self.emit(f'\tlda #${int(is_and):02X}', f'\tjmp {done}', short + ':',
			f'\tlda #${int(not is_and):02X}', done + ':')

	def condition_branch(self, value, true_label, false_label, preserve_result=True):
		# Branch from a bitfield directly, without first materializing the
		# bit and then comparing it. Preserve the condition's A and C/N/Z state.
		combined = self.same_bitfield_mask(value)
		if combined is not None:
			address, mask, require_all = combined
			self.emit(f'\tlda ${address:04X}', f'\tand #${mask:02X}')
			if require_all:
				self.emit(f'\tcmp #${mask:02X}', f'\tbeq {true_label}',
					f'\tjmp {false_label}')
			else:
				self.emit(f'\tbne {true_label}', f'\tjmp {false_label}')
			return
		bit, invert = value, False
		if value.get('kind') == 'binary' and value.get('operator') in ('==', '!=', '<>'):
			left, right = value['left'], value['right']
			if right.get('kind') == 'literal' and right.get('value') in (0, 1):
				bit = left
				invert = (right['value'] == 0) == (value['operator'] == '==')
		base = bit.get('base', {})
		indexed = base.get('kind') == 'index' and base.get('base', {}).get('inferred_type') == 'arr'
		named = base.get('kind') == 'name' and not self.symbols[base['symbol']].get('constant')
		if (self.optimize_assembly_output and bit.get('kind') == 'index'
			and bit.get('inferred_type') == 'b1' and (named or indexed)):
			if indexed:
				self.index_pointer(base)
				self.save_index_pointer()
			self.bit_mask(bit)
			if indexed:
				self.emit('\ttax')
				self.restore_index_pointer()
				self.emit('\ttxa', '\tldy #$00')
			self.emit(f'\tand (${self.scratch:02X}),y' if indexed else f'\tand ${self.bit_address(bit):04X}')
			zero = self.label('bit_branch_zero')
			self.emit(f'\tbeq {zero}', f'\tlda #${int(not invert):02X}', '\tsec',
				f'\tjmp {false_label if invert else true_label}', zero + ':',
				f'\tlda #${int(invert):02X}', '\tsec', f'\tjmp {true_label if invert else false_label}')
			return
		if self.optimize_assembly_output and value.get('kind') == 'binary' and value.get('operator') in ('==', '!=', '<>', '<', '<=', '>', '>='):
			self.comparison(value, (true_label, false_label),
				materialize_branch_result=preserve_result)
		else:
			self.truth(value)
			self.emit('\tcmp #$00', f'\tbne {true_label}', f'\tjmp {false_label}')

	def same_bitfield_mask(self, value):
		"""Return address and mask for static same-field bitwise boolean operands."""
		if value.get('kind') != 'binary' or value.get('operator') not in ('&&', '||'):
			return None
		operands = (value.get('left', {}), value.get('right', {}))
		if any(operand.get('kind') != 'index' or
				operand.get('base', {}).get('inferred_type') != 'f8'
				for operand in operands):
			return None
		bases = [operand['base'] for operand in operands]
		if bases[0].get('kind') != 'name' or bases[1].get('kind') != 'name' or (
				bases[0].get('symbol') != bases[1].get('symbol')):
			return None
		bit_numbers = []
		for operand in operands:
			index = operand['index']
			bit = self.bits.get(index.get('symbol'))
			if bit is None and operand.get('access') == 'field':
				decl = self.symbols.get(bases[0].get('symbol'), {})
				bit = next((i for i, field in enumerate((decl.get('value') or {}).get('items', ()))
					if field.get('symbol') == index.get('symbol')), None)
			if bit is None and index.get('kind') == 'literal':
				bit = self.literal(index)
			if bit is None or not 0 <= bit < 8: return None
			bit_numbers.append(bit)
		return self.address(bases[0]), (1 << bit_numbers[0]) | (
			1 << bit_numbers[1]), value['operator'] == '&&'

	def bcd_comparison(self, node, branch_targets=None):
		left, right, op = node['left'], node['right'], node['operator']
		base = self.arithmetic
		left_bytes, right_bytes = base, base + 3
		self.bcd_load_registers(left)
		self.emit('\tpha', '\ttxa', '\tpha', '\ttya', '\tpha')
		self.bcd_load_registers(right)
		self.emit(f'\tsta ${right_bytes:04X}', f'\tstx ${right_bytes + 1:04X}', f'\tsty ${right_bytes + 2:04X}',
			'\tpla', f'\tsta ${left_bytes + 2:04X}', '\tpla', f'\tsta ${left_bytes + 1:04X}',
			'\tpla', f'\tsta ${left_bytes:04X}')
		def normalize(dest):
			# The $FF suffix denotes a four-digit number; normalize it for numeric ordering.
			ordinary, done = self.label('bcd_cmp_ordinary'), self.label('bcd_cmp_done')
			self.emit(f'\tlda ${dest:04X}', '\tcmp #$FF', f'\tbne {ordinary}',
				f'\tlda ${dest + 1:04X}', f'\tsta ${dest:04X}', f'\tlda ${dest + 2:04X}',
				f'\tsta ${dest + 1:04X}', '\tlda #$00', f'\tsta ${dest + 2:04X}', f'\tjmp {done}', ordinary + ':', done + ':')
		normalize(left_bytes); normalize(right_bytes)
		less, equal, greater, finish = (self.label('bcd_less'), self.label('bcd_equal'), self.label('bcd_greater'), self.label('bcd_compare_end'))
		for offset in (2, 1, 0):
			self.emit(f'\tlda ${left_bytes + offset:04X}', f'\tcmp ${right_bytes + offset:04X}', f'\tbcc {less}', f'\tbne {greater}')
		self.emit(f'\tjmp {equal}')
		truths = {less: op in ('<', '<=', '!=', '<>'), equal: op in ('==', '<=', '>='), greater: op in ('>', '>=', '!=', '<>')}
		if branch_targets:
			for label, truth in truths.items(): self.emit(label + ':', f'\tjmp {branch_targets[0] if truth else branch_targets[1]}')
		else:
			for label, truth in truths.items(): self.emit(label + ':', f'\tlda #${int(truth):02X}', f'\tjmp {finish}')
			self.emit(finish + ':')

	def graphic_zero_branch(self, graphic, true_when_empty, branch_targets):
		if graphic.get('typed_graphic_literal'):
			if branch_targets:
				target = branch_targets[0] if true_when_empty else branch_targets[1]
				self.emit(f'\tjmp {target}')
			else:
				self.emit(f'\tlda #${int(true_when_empty):02X}')
			return
		self.load_address_word(graphic)
		self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
		size = SIZES[graphic['inferred_type']]
		empty, nonempty = self.label('graphic_empty'), self.label('graphic_nonempty')
		self.emit('\tldy #$00', empty + ':', f'\tlda (${self.scratch:02X}),y',
			f'\tbne {nonempty}', '\tiny', f'\tcpy #${size:02X}', f'\tbne {empty}')
		if branch_targets:
			self.emit(f'\tjmp {branch_targets[0] if true_when_empty else branch_targets[1]}',
				nonempty + ':',
				f'\tjmp {branch_targets[1] if true_when_empty else branch_targets[0]}')
		else:
			done = self.label('graphic_empty_done')
			self.emit(f'\tlda #${int(true_when_empty):02X}', f'\tjmp {done}',
				nonempty + ':', f'\tlda #${int(not true_when_empty):02X}', done + ':')

	def typed_scalar_literal_number(self, node):
		value = node.get('value', {})
		sign = 1
		if value.get('kind') == 'unary':
			sign = -1 if value.get('operator') == '-' else 1
			value = value['operand']
		number = value.get('value')
		if value.get('type') == 'character': return self.char(number, node)
		if value.get('type') == 'fixed_point':
			try: return sign * Decimal(str(number))
			except InvalidOperation: self.fail(node, 'typed literal requires a literal value')
		if not isinstance(number, int): self.fail(node, 'typed literal requires a literal value')
		return sign * number

	def typed_scalar_literal_bytes(self, number, target):
		if target in ('b1', 'b8'): return [int(number != 0)]
		if target == 'bcd24': return self.bcd_encode(int(number), 3)
		if target in ('p8', 'p16'):
			number = int((Decimal(str(number)) * (16 if target == 'p8' else 256)).to_integral_value(
				rounding=ROUND_HALF_UP))
		bits = 16 if target in ('u16', 's16', 'p16') else 8
		value = (number & ((1 << bits) - 1))
		return [(value >> (8 * byte)) & 0xFF for byte in range(bits // 8)]

	def comparison(self, node, branch_targets=None, materialize_branch_result=True):
		if node.get('graphic_zero_compare'):
			graphic = node['left'] if node.get('graphic_zero_on_left') else node['right']
			self.graphic_zero_branch(graphic, node['operator'] == '==', branch_targets)
			return
		left, right = node['left'], node['right']
		if node['operator'] in ('==', '!=', '<>', '<', '>', '<=', '>=') and any(operand.get('inferred_type') in ('bcd24', 'bcd_literal') for operand in (left, right)):
			return self.bcd_comparison(node, branch_targets)
		types = [operand.get('inferred_type') for operand in (left, right)]
		signed = any(t in ('s8', 's16') for t in types)
		mixed = signed and any(t in ('u8', 'u16', 'c8', 'b8', 'b1', 'f8') for t in types)
		if signed and any(t in ('p8', 'p16') for t in types):
			self.fail(node, 'comparison between signed and fixed-point types is not supported yet')
		wide = self.requires_word(left) or self.requires_word(right)
		type_name = ('s16' if signed else 'u16') if wide else ('s8' if signed else 'u8')
		if 'p16' in types: type_name = 'p16'
		elif 'p8' in types: type_name = 'p8'
		constant = None
		if self.optimize_assembly_output and not mixed and type_name not in ('p8', 'p16'):
			if right['kind'] == 'literal' and right.get('type') != 'fixed_point':
				constant = self.literal(right)
			elif right['kind'] == 'unary' and right['operator'] in ('+', '-') and right['operand']['kind'] == 'literal' and right['operand'].get('type') != 'fixed_point':
				constant = self.literal(right['operand']) * (-1 if right['operator'] == '-' else 1)
			elif right['kind'] == 'name':
				decl = self.symbols[right['symbol']]
				if decl.get('constant') and canonical(decl['type']) in ('u8', 's8', 'u16', 's16', 'c8', 'b8', 'f8'):
					constant = self.scalar_constant(decl, right)
		if constant is not None:
			constant &= 0xffff if wide else 0xff
		if wide:
			self.load_word(left, type_name)
			if constant is not None:
				self.emit('\tpha', '\ttxa', f'\tldx #${constant >> 8:02X}')
			else:
				self.emit('\tpha', '\ttxa', '\tpha')
				self.load_word(right, type_name)
				self.emit(f'\tsta ${self.scratch:02X}', '\ttxa')
		else:
			self.arithmetic_load(left, 0, type_name)
			if constant is None:
				self.emit('\tpha')
				self.arithmetic_load(right, 0, type_name)
		op = node['operator']
		materialize_true = materialize_false = materialize_branch_result is True
		if branch_targets and isinstance(materialize_branch_result, tuple):
			materialize_true, materialize_false = materialize_branch_result
		if branch_targets and (materialize_true or materialize_false):
			true_result = self.label('compare_true') if materialize_true else branch_targets[0]
			false_result = self.label('compare_false') if materialize_false else branch_targets[1]
			less = true_result if op in ('<', '<=', '!=', '<>') else false_result
			equal = true_result if op in ('==', '<=', '>=') else false_result
			greater = true_result if op in ('>', '>=', '!=', '<>') else false_result
		elif branch_targets:
			true_result, false_result = branch_targets
			less = true_result if op in ('<', '<=', '!=', '<>') else false_result
			equal = true_result if op in ('==', '<=', '>=') else false_result
			greater = true_result if op in ('>', '>=', '!=', '<>') else false_result
		else:
			less, equal, greater, done = (self.label('compare_less'), self.label('compare_equal'),
				self.label('compare_greater'), self.label('compare_done'))
		if constant is None:
			if signed and not mixed: self.emit('\teor #$80')
			self.emit(f'\tsta ${self.scratch + (1 if wide else 0):02X}', '\tpla')
		if mixed:
			# Narrow values are zero-extended before a word comparison, as in assignment.
			left_signed = types[0] == ('s16' if wide else 's8')
			right_signed = types[1] == ('s16' if wide else 's8')
			if left_signed or right_signed:
				nonnegative = self.label('compare_nonnegative')
				if right_signed:
					self.emit('\ttax', f'\tlda ${self.scratch + (1 if wide else 0):02X}')
				self.emit(f'\tbpl {nonnegative}')
				if wide: self.emit('\tpla')
				self.emit(f"\tjmp {less if left_signed else greater}", nonnegative + ':')
				if right_signed: self.emit('\ttxa')
		if signed and not mixed: self.emit('\teor #$80')
		if constant is not None:
			byte = (constant >> 8) if wide else constant
			self.emit(f'\tcmp #${byte ^ (0x80 if signed else 0):02X}')
		else: self.emit(f'\tcmp ${self.scratch + (1 if wide else 0):02X}')
		if wide:
			high_less, high_greater, high_equal = self.label('high_less'), self.label('high_greater'), self.label('high_equal')
			low_compare = f'\tcmp #${constant & 0xff:02X}' if constant is not None else f'\tcmp ${self.scratch:02X}'
			self.emit(f'\tbcc {high_less}', f'\tbeq {high_equal}', f'\tjmp {high_greater}',
				high_less + ':', '\tpla', f'\tjmp {less}', high_greater + ':', '\tpla', f'\tjmp {greater}',
				high_equal + ':', '\tpla', low_compare)
		self.emit(f'\tbcc {less}', f'\tbeq {equal}', f'\tjmp {greater}')
		if branch_targets and (materialize_true or materialize_false):
			if materialize_true:
				self.emit(true_result + ':', '\tlda #$01', '\tsec', f'\tjmp {branch_targets[0]}')
			if materialize_false:
				self.emit(false_result + ':', '\tlda #$00', '\tsec', f'\tjmp {branch_targets[1]}')
			return
		if branch_targets: return
		for label, truth in ((less, op in ('<', '<=', '!=', '<>')),
			(equal, op in ('==', '<=', '>=')), (greater, op in ('>', '>=', '!=', '<>'))):
			self.emit(label + ':', f'\tlda #${int(truth):02X}', f'\tjmp {done}')
		self.emit(done + ':')

	def call(self, node):
		symbol = node['callee'].get('symbol')
		if symbol not in self.symbols: self.fail(node, 'unsupported built-in call as a statement')
		function = self.symbols[symbol]
		params = function['parameters']
		for arg, param in zip(node['arguments'], params):
			type_name = canonical(param['type'])
			size = 2 if type_name in ('u16', 's16', 'p16', 'str', 'arr') else 1
			if param.get('reference'):
				address_arg = arg
				if param['symbol'] in self.bank_parameter_slots:
					if arg['kind'] == 'call' and id(arg) == self.banked_return_id:
						self.load_address_word(arg)
						address = self.graphic_results[id(arg)]
						if type_name == 'sprite':
							for plane in (0, 32):
								loop = self.label('bank_return_swap')
								self.emit('\tldx #$07', loop + ':', f'\tlda ${address + plane + 8:04X},x', '\tpha',
									f'\tlda ${address + plane + 16:04X},x', f'\tsta ${address + plane + 8:04X},x',
									'\tpla', f'\tsta ${address + plane + 16:04X},x', '\tdex', f'\tbpl {loop}')
						self.emit('\tlda #$00', '\tpha')
						if not param.get('bank_selector_only'):
							self.emit(f'\tlda #${address & 255:02X}', '\tpha', f'\tlda #${address >> 8:02X}', '\tpha')
						continue
					if arg['kind'] == 'index' and arg['base']['kind'] == 'name' and arg['base'].get('inferred_type') == 'arr':
						collection = self.symbols[arg['base']['symbol']]
						if not collection.get('constant'):
							self.fail(arg, 'banked graphics parameters currently require constant images')
						if self.bank_static_index(arg['index']) is None:
							if self.requires_word(arg['index']): self.fail(arg, 'graphics bank array index must be an 8-bit value')
							self.load(arg['index'])
							self.emit(f"\tsta ${self.addresses['bank_argument_index']:04X}")
							index = {'kind': 'name', 'name': 'graphics argument index', 'symbol': 'bank_argument_index', 'inferred_type': 'u8'}
							address_arg = dict(arg, index=index)
							self.load({'kind': 'index', 'base': address_arg, 'access': 'selector'})
						else:
							selector = self.bank_graphic_access({'base': arg, 'location': arg['location']})
							self.emit(f'\tlda #${selector:02X}')
					elif arg['kind'] != 'name':
						self.fail(arg, 'banked graphics parameters currently require a named constant or constant array element')
					elif arg['symbol'] in self.bank_parameter_slots:
						self.emit(f"\tlda ${self.bank_parameter_slots[arg['symbol']]:04X}")
					else:
						decl = self.symbols[arg['symbol']]
						if decl.get('reference'):
							self.fail(arg, 'banked graphics parameters currently require a tracked image')
						selector = self.bank_graphic_access({'base': arg, 'location': arg['location']})
						self.emit(f'\tlda #${selector:02X}')
					self.emit('\tpha')
				if param.get('bank_selector_only'):
					continue
				self.load_address_word(address_arg)
				self.emit('\tpha', '\ttxa', '\tpha')
				continue
			if type_name in ('tile', 'glyph', 'sprite'):
				self.load_address(arg, 0)
				self.emit(f'\tsta ${self.scratch:02X}')
				self.load_address(arg, 1)
				self.emit(f'\tsta ${self.scratch + 1:02X}')
				for byte in range(SIZES[type_name]):
					self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', '\tpha')
				continue
			if type_name == 'bcd24':
				self.bcd_load_registers(arg)
				self.emit('\tpha', '\ttxa', '\tpha', '\ttya', '\tpha')
				continue
			if type_name in ('u16', 's16', 'p16'):
				self.load_word(arg, type_name)
				self.emit('\tpha', '\ttxa', '\tpha')
				continue
			if type_name in ('str', 'arr'):
				self.load_address_word(arg)
				self.emit('\tpha', '\ttxa', '\tpha')
				continue
			for byte in range(size):
				if byte and arg.get('conversion', {}).get('kind') == 'zero_extend': self.emit('\tlda #$00')
				else: self.arithmetic_load(arg, byte, type_name)
				self.emit('\tpha')
		for param in reversed(params):
			type_name = canonical(param['type'])
			size = 0 if param.get('bank_selector_only') else 2 if param.get('reference') else SIZES[type_name] if type_name in ('tile', 'glyph', 'sprite') else 2 if type_name in ('u16', 's16', 'p16', 'str', 'arr') else SIZES[type_name]
			for byte in reversed(range(size)):
				self.emit('\tpla')
				if not param.get('unused'): self.emit(f'\tsta ${self.address(param) + byte:04X}')
			if param['symbol'] in self.bank_parameter_slots:
				self.emit('\tpla', f"\tsta ${self.bank_parameter_slots[param['symbol']]:04X}")
		self.emit(f"\tjsr wl_fn_{function['symbol']}")

	def byte_target_address(self, target):
		if target['kind'] == 'name':
			return self.address(target)
		elif target['kind'] == 'index' and target['base']['kind'] == 'name' and target['index']['kind'] == 'literal':
			base = target['base']
			decl = self.symbols[base['symbol']]
			element = canonical(decl['element_type']) if decl.get('element_type') else None
			if canonical(decl['type']) != 'arr' or element not in SIZES or SIZES[element] not in (1, 2):
				self.fail(target, 'only constant indexes into local scalar arrays are supported')
			if decl in self.parameters: self.fail(target, 'indexed writes through array parameters are not supported yet')
			index = self.literal(target['index'])
			if index < 0 or index >= len(decl['value']['items']): self.fail(target, 'array index is out of bounds')
			return self.address(base) + 1 + index * SIZES[element]
		else: self.fail(target, 'unsupported assignment target')

	def byte_offset(self, node):
		if node['access'] == 'lo': return 0
		if node['access'] == 'mid': return 1
		return 2 if node['base'].get('inferred_type') == 'bcd24' else 1

	def load_abs(self, node, byte=0):
		base = node['base']
		type_name = base.get('inferred_type')
		if type_name == 's8':
			self.load(base)
			done = self.label('abs_done')
			self.emit(f'\tbpl {done}', '\teor #$FF', '\tclc', '\tadc #$01', done + ':')
			if byte: self.emit('\tlda #$00')
			return
		if type_name != 's16':
			self.fail(node, 'abs requires an s8 or s16 value')
		self.load_word(base, 's16')
		positive, done = self.label('abs_positive'), self.label('abs_done')
		self.emit('\tpha', '\ttxa', f'\tbpl {positive}', '\tpla', '\teor #$FF',
			'\tclc', '\tadc #$01', '\tpha', '\ttxa', '\teor #$FF', '\tadc #$00',
			'\ttax', '\tpla', f'\tjmp {done}', positive + ':', '\tpla', done + ':')
		if byte: self.emit('\ttxa')

	def index_pointer(self, node, writing=False):
		"""Evaluate a collection index once and put its effective address in scratch."""
		base = node['base']
		if node.get('access') in ('lo', 'mid', 'hi'):
			if base['kind'] == 'name':
				self.load_address_word(base)
				self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
			elif base['kind'] == 'index' and base['base'].get('inferred_type') == 'arr':
				self.index_pointer(base, writing=writing)
			else: self.fail(node, 'byte assignment requires a variable or array element')
			for _ in range(self.byte_offset(node)):
				no_carry = self.label('byte_no_carry')
				self.emit(f'\tinc ${self.scratch:02X}', f'\tbne {no_carry}', f'\tinc ${self.scratch + 1:02X}', no_carry + ':')
			return
		converted = bool(base.get('collection_conversion'))
		if base['kind'] == 'name': decl = self.symbols[base['symbol']]
		elif base.get('access') in ('g0', 'g1') and base['base'].get('inferred_type') == 'tile':
			self.load_address_word(base)
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}')
			self.load_word(node['index'], 'u16')
			self.emit('\tclc', f'\tadc ${self.scratch:02X}', f'\tsta ${self.scratch:02X}',
				'\ttxa', f'\tadc ${self.scratch + 1:02X}', f'\tsta ${self.scratch + 1:02X}')
			return
		elif converted:
			if writing: self.fail(node, 'cannot write to a collection conversion')
			decl = {'type': base['inferred_type'], 'element_type': base.get('inferred_element_type')}
		else: self.fail(node, 'indexing requires a named array or string')
		kind = canonical(decl['type'])
		if kind not in ('arr', 'str', 'bitmap', 'glyph', 'tile'):
			self.fail(node, 'only array, string, bitmap, glyph, and tile indexing is supported')
		if writing and decl.get('constant'): self.fail(node, 'cannot write to a constant collection')
		element = canonical(decl['element_type']) if kind == 'arr' else 'u8' if kind in ('bitmap', 'glyph', 'tile') else 'c8'
		if node.get('access') not in ('length', 'width', 'height') and (element not in SIZES or SIZES[element] not in (1, 2, 3, 8, 16, 64)):
			self.fail(node, 'unsupported array element type')
		if node.get('access') in ('length', 'width', 'height'):
			self.emit(f"\tlda #${int(node.get('access') == 'height'):02X}", '\tldx #$00')
		else:
			index = node['index']
			if index['kind'] == 'literal' and decl not in self.parameters:
				count = self.allocator.size(decl) - 2 if kind == 'bitmap' else SIZES[kind] if kind in ('glyph', 'tile') else self.collection_capacity(base)
				if self.literal(index) >= count: self.fail(node, 'collection index is out of bounds')
				if kind == 'arr' and decl.get('constant'):
					offset = 1 + self.literal(index) * SIZES[element]
					label = self.constant_label(decl, base)
					self.emit(f'\tlda #<({label} + {offset})', f'\tsta ${self.scratch:02X}',
						f'\tlda #>({label} + {offset})', f'\tsta ${self.scratch + 1:02X}')
					return
			if (kind == 'arr' and SIZES[element] == 2 and index.get('inferred_type') == 'u8'
				and decl not in self.parameters):
				if decl.get('constant'):
					label = self.constant_label(decl, base)
					low_address, high_address = f'<({label} + 1)', f'>({label} + 1)'
				else:
					base_address = self.address(base) + 1
					low_address = f'${base_address & 255:02X}'
					high_address = f'${base_address >> 8:02X}'
				self.load(index)
				self.emit('\tasl a', '\ttay', '\tlda #$00', '\trol a', '\ttax', '\ttya',
					'\tclc', f'\tadc #{low_address}', f'\tsta ${self.scratch:02X}', '\ttxa',
					f'\tadc #{high_address}', f'\tsta ${self.scratch + 1:02X}')
				return
			self.load_word(index, 'u16')
			if SIZES[element] == 3:
				self.emit(f'\tsta ${self.index_scratch:04X}', f'\tstx ${self.index_scratch + 1:04X}',
					'\tasl a', '\ttay', '\ttxa', '\trol a', '\ttax', '\ttya', '\tclc',
					f'\tadc ${self.index_scratch:04X}', '\ttay', '\ttxa', f'\tadc ${self.index_scratch + 1:04X}', '\ttax', '\ttya')
			else:
				for _ in range(SIZES[element].bit_length() - 1):
					self.emit('\tasl a', '\ttay', '\ttxa', '\trol a', '\ttax', '\ttya')
		self.emit(f'\tsta ${self.index_scratch:04X}', f'\tstx ${self.index_scratch + 1:04X}')
		if converted:
			self.load_address_word(base)
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}',
				f'\tlda ${self.scratch:02X}', '\tclc', f'\tadc ${self.index_scratch:04X}', f'\tsta ${self.scratch:02X}',
				f'\tlda ${self.scratch + 1:02X}', f'\tadc ${self.index_scratch + 1:04X}', f'\tsta ${self.scratch + 1:02X}')
		else:
			self.load_address(base, 0)
			self.emit('\tclc', f'\tadc ${self.index_scratch:04X}', f'\tsta ${self.scratch:02X}')
			self.load_address(base, 1)
			self.emit(f'\tadc ${self.index_scratch + 1:04X}', f'\tsta ${self.scratch + 1:02X}')
		if node.get('access') not in ('length', 'width', 'height'):
			prefix = 2 if kind == 'bitmap' else 1 if kind in ('arr', 'str') else 0
			for _ in range(prefix):
				no_carry = self.label('index_no_carry')
				self.emit(f'\tinc ${self.scratch:02X}', f'\tbne {no_carry}', f'\tinc ${self.scratch + 1:02X}', no_carry + ':')

	def save_index_pointer(self):
		self.emit(f'\tlda ${self.scratch:02X}', '\tpha', f'\tlda ${self.scratch + 1:02X}', '\tpha')

	def restore_index_pointer(self):
		self.emit('\tpla', f'\tsta ${self.scratch + 1:02X}', '\tpla', f'\tsta ${self.scratch:02X}')

	def bit_address(self, node):
		base = node['base']
		if base['kind'] == 'name': return self.address(base)
		self.fail(node, 'bitfield must be a named value')

	def bit_mask(self, node):
		index = node['index']
		if index.get('symbol') in self.bits:
			self.emit(f'\tlda #${1 << self.bits[index["symbol"]]:02X}')
		elif node.get('access') == 'field' and node['base'].get('symbol') in self.symbols:
			decl = self.symbols[node['base']['symbol']]
			fields = (decl.get('value') or {}).get('items', [])
			bit = next((i for i, field in enumerate(fields) if field.get('symbol') == index.get('symbol')), None)
			if bit is None: self.fail(node, 'unknown bitfield member')
			self.emit(f'\tlda #${1 << bit:02X}')
		elif index['kind'] == 'literal':
			bit = self.literal(index)
			if not 0 <= bit < 8: self.fail(index, 'bit index must be between 0 and 7')
			self.emit(f'\tlda #${1 << bit:02X}')
		else:
			if self.requires_word(index): self.fail(index, 'dynamic bit index must be an 8-bit value')
			valid, loop, done = self.label('bit_valid'), self.label('bit_shift'), self.label('bit_mask_done')
			self.load(index)
			self.emit('\tcmp #$08', f'\tbcc {valid}', '\tlda #$00', f'\tjmp {done}', valid + ':',
				'\ttax', '\tlda #$01', '\tcpx #$00', f'\tbeq {done}', loop + ':', '\tasl a',
				'\tdex', f'\tbne {loop}', done + ':')

	def load_bit(self, node):
		base = node['base']
		decl = self.symbols.get(base.get('symbol'), {})
		constant = decl.get('constant', False)
		indexed = base['kind'] == 'index' and base['base'].get('inferred_type') == 'arr'
		addr = None if constant or indexed else self.bit_address(node)
		if indexed:
			self.index_pointer(base)
			self.save_index_pointer()
		self.bit_mask(node)
		if indexed:
			self.emit('\ttax')
			self.restore_index_pointer()
			self.emit('\ttxa', '\tldy #$00')
		zero, done = self.label('bit_zero'), self.label('bit_done')
		operand = f'(${self.scratch:02X}),y' if indexed else f'#${self.scalar_constant(decl, node):02X}' if constant else f'${addr:04X}'
		self.emit(f'\tand {operand}', f'\tbeq {zero}', '\tlda #$01', f'\tjmp {done}',
			zero + ':', '\tlda #$00', done + ':')

	def store_bit(self, node, value):
		base = node['base']
		indexed = base['kind'] == 'index' and base['base'].get('inferred_type') == 'arr'
		addr = None if indexed else self.bit_address(node)
		if indexed:
			self.index_pointer(base)
			self.save_index_pointer()
		index = node['index']
		bit = self.bits.get(index.get('symbol'))
		if bit is None and node.get('access') == 'field':
			decl = self.symbols[node['base']['symbol']]
			bit = next((i for i, field in enumerate((decl.get('value') or {}).get('items', []))
				if field.get('symbol') == index.get('symbol')), None)
		if bit is None and index['kind'] == 'literal':
			bit = self.literal(index)
			if not 0 <= bit < 8: self.fail(index, 'bit index must be between 0 and 7')
		if bit is not None and value['kind'] == 'literal':
			mask = 1 << bit
			set_bit = self.literal(value) != 0
			if indexed:
				self.restore_index_pointer()
				self.emit('\tldy #$00')
				operand = f'(${self.scratch:02X}),y'
			else:
				operand = f'${addr:04X}'
			self.emit(f'\tlda {operand}',
				f'\t{"ora" if set_bit else "and"} #${mask if set_bit else mask ^ 0xFF:02X}',
				f'\tsta {operand}')
			return
		if bit is not None and value.get('inferred_type') in ('b1', 'b8'):
			mask = 1 << bit
			set_bit, clear_bit, done = (
				self.label('bit_condition_set'), self.label('bit_condition_clear'),
				self.label('bit_condition_done'))
			self.condition_branch(value, set_bit, clear_bit, preserve_result=False)
			self.emit(set_bit + ':')
			if indexed:
				self.restore_index_pointer()
				self.emit('\tldy #$00')
				operand = f'(${self.scratch:02X}),y'
			else:
				operand = f'${addr:04X}'
			self.emit(f'\tlda {operand}', f'\tora #${mask:02X}', f'\tjmp {done}',
				clear_bit + ':')
			if indexed:
				self.restore_index_pointer()
				self.emit('\tldy #$00')
			self.emit(f'\tlda {operand}', f'\tand #${mask ^ 0xFF:02X}',
				done + ':', f'\tsta {operand}')
			return
		self.bit_mask(node)
		self.emit('\tpha')
		self.arithmetic_load(value, 0, 'b1')
		self.emit(f'\tsta ${self.index_scratch:04X}', '\tpla', f'\tsta ${self.index_scratch + 1:04X}')
		if indexed:
			self.restore_index_pointer()
			self.emit('\tldy #$00')
			operand = f'(${self.scratch:02X}),y'
		else:
			operand = f'${addr:04X}'
		clear, done = self.label('bit_clear'), self.label('bit_store_done')
		self.emit(f'\tlda ${self.index_scratch:04X}', f'\tbeq {clear}',
			f'\tlda ${self.index_scratch + 1:04X}', f'\tora {operand}', f'\tjmp {done}',
			clear + ':', f'\tlda ${self.index_scratch + 1:04X}', '\teor #$FF', f'\tand {operand}',
			done + ':', f'\tsta {operand}')

	def store(self, target):
		self.emit(f'\tsta ${self.byte_target_address(target):04X}')

	def scalar_constant(self, decl, node, active=None):
		type_name = canonical(decl['type'])
		if type_name == 'bcd24':
			data = self.bcd_bytes(decl.get('value'))
			return sum(byte << (8 * index) for index, byte in enumerate(data))
		if type_name not in ('u8', 's8', 'p8', 'c8', 'b8', 'f8', 'u16', 's16', 'p16'):
			self.fail(node, f"constant '{decl['name']}' is not a supported scalar")
		if type_name in ('p8', 'p16'): value = self.fixed_constant(decl, node, active)
		else: value = self.constant_number(decl, node, active)
		return value & (0xFFFF if type_name in ('u16', 's16', 'p16') else 0xFF)

	def static_collection_element(self, node):
		"""Resolve a scalar constant collection element at a compile-time index."""
		if node.get('kind') != 'index' or node.get('access') is not None:
			return None
		base = node.get('base')
		if base is None or base.get('kind') != 'name':
			return None
		collection = self.symbols.get(base.get('symbol'))
		if collection is None or not collection.get('constant'):
			return None
		collection_type = canonical(collection.get('type'))
		if collection_type not in ('arr', 'str'):
			return None
		index = self.bank_static_index(node.get('index', {}))
		if index is None:
			return None
		if collection_type == 'str':
			data = self.constant_collection_bytes(collection, node)
			if not 0 <= index < data[0]:
				return None
			return 'c8', data[1 + index]
		_, items = self.constant_collection_value(collection, node)
		if not items or items.get('kind') != 'list':
			return None
		element_count = len(items.get('items', []))
		if not 0 <= index < element_count:
			return None
		element = canonical(collection.get('element_type'))
		if element not in SIZES or SIZES[element] not in (1, 2, 3):
			return None
		item_decl = {
			'name': f"{collection['name']}[{index}]",
			'symbol': f"{collection['symbol']}:element:{index}",
			'type': element,
			'value': items['items'][index],
		}
		return element, self.scalar_constant(item_decl, node)

	def constant_collection_bytes(self, decl, node, active=None):
		active = set() if active is None else active
		if decl['symbol'] in active: self.fail(node, f"circular constant '{decl['name']}'")
		if not decl.get('constant'): self.fail(node, 'constant collection requires a constant initializer')
		active.add(decl['symbol'])
		try:
			value = decl.get('value')
			if not value: self.fail(node, 'constant collection requires an initializer')
			if value['kind'] == 'name': return self.constant_collection_bytes(self.symbols[value['symbol']], node, active)
			if value.get('collection_conversion'):
				data = self.constant_collection_bytes(self.symbols[value['value']['symbol']], node, active)
				if value['source_element_type'] == 'b8' or value.get('inferred_element_type') == 'b8':
					data = data[:1] + [int(byte != 0) for byte in data[1:]]
				return data
			if canonical(decl['type']) == 'str':
				if value['kind'] != 'literal' or value['type'] != 'string': self.fail(node, 'string constant requires a constant initializer')
				return [len(value['value'])] + [self.char(char, node) for char in value['value']]
			element = canonical(decl['element_type'])
			if element not in SIZES or SIZES[element] not in (1, 2, 3, 8, 16, 64): self.fail(node, 'unsupported constant array element type')
			if value['kind'] != 'list': self.fail(node, 'constant array requires a list initializer')
			if len(value['items']) > 255: self.fail(node, 'array exceeds 255 elements')
			data = [len(value['items'])]
			for index, item in enumerate(value['items']):
				if element in ('tile', 'glyph', 'sprite'):
					data.extend(self.graphic_bytes(item, node, element, {decl['symbol']}))
				else:
					scalar = {'name': f"{decl['name']}[{index}]", 'symbol': f"{decl['symbol']}:element:{index}", 'type': element, 'value': item}
					encoded = self.scalar_constant(scalar, item)
					data.extend((encoded >> (8 * byte)) & 255 for byte in range(SIZES[element]))
			return data
		finally: active.remove(decl['symbol'])

	def bcd_bytes(self, value, active=None):
		active = set() if active is None else active
		if value.get('bcd_constant_conversion'):
			result = self.bcd_constant_conversion(value, active)
			return [(result >> (8 * i)) & 0xff for i in range(3)]
		if value.get('kind') in ('index', 'conversion') and value.get('inferred_type') == 'bcd24':
			decl = {'name': 'bcd constant value', 'symbol': self.label('constant_bcd_value'), 'type': 'u16', 'value': value}
			result = self.constant_number(decl, value, active)
			return [(result >> (8 * i)) & 0xff for i in range(3)]
		if value['kind'] == 'list': return [item['value'] for item in reversed(value['items'])]
		if value['kind'] == 'literal':
			data = bcd_literal_bytes(value)
			if data is None: self.fail(value, 'invalid bcd24 literal')
			return data
		if value['kind'] == 'unary' and value.get('operator') == '+':
			return self.bcd_bytes(value['operand'], active)
		if value['kind'] == 'unary' and value.get('operator') == '-': self.fail(value, 'bcd24 is unsigned; negative values are invalid')
		if value['kind'] == 'name':
			decl = self.symbols[value['symbol']]
			if decl.get('constant') and decl.get('value'):
				if decl['symbol'] in active: self.fail(value, f"circular constant '{decl['name']}'")
				active.add(decl['symbol'])
				try: return self.bcd_bytes(decl['value'], active)
				finally: active.remove(decl['symbol'])
		if value['kind'] == 'binary' and value.get('operator') in ('+', '-', '*', '/', '%'):
			left = self.bcd_bytes(value['left'], active)
			right = self.bcd_numeric(value['right'], active)
			suffix = left[0] == 0xFF
			base = self.bcd_numeric_bytes(left[1:] if suffix else left)
			result = base + right if value['operator'] == '+' else base - right if value['operator'] == '-' else base * right if value['operator'] == '*' else (base // right if right else 0) if value['operator'] == '/' else (base % right if right else 0)
			modulus = 10000 if suffix else 1000000
			if not 0 <= result < modulus:
				self.fail(value, 'bcd24 constant arithmetic overflows or underflows its range')
			return ([0xFF] + self.bcd_encode(result, 2)) if suffix else self.bcd_encode(result, 3)
		self.fail(value, 'bcd24 constant expression requires constant operands')

	def bcd_numeric_bytes(self, data):
		return sum(((byte >> 4) * 10 + (byte & 15)) * (100 ** index) for index, byte in enumerate(data))

	def bcd_encode(self, number, pairs):
		return [(((number // (100 ** i) // 10) % 10) << 4) | ((number // (100 ** i)) % 10) for i in range(pairs)]

	def bcd_numeric(self, value, active=None):
		data = self.bcd_bytes(value, active)
		return self.bcd_numeric_bytes(data[1:] if data[0] == 0xFF else data)

	def bcd_constant_conversion(self, node, active=None):
		value = node['value']
		decl = self.symbols[value['symbol']]
		raw = self.scalar_constant(decl, value, active)
		try:
			return constant_conversion(raw, value['inferred_type'], canonical(node['target_type']))
		except ValueError as error:
			self.fail(node, str(error))

	def bcd_operand(self, value):
		if value['kind'] == 'literal': return [f'#${byte:02X}' for byte in self.bcd_bytes(value)]
		decl = self.symbols[value['symbol']]
		if decl.get('constant'):
			label = self.constant_label(decl, value)
			return [f'{label}+{i}' for i in range(3)]
		address = self.address(value)
		return [f'${address + i:04X}' for i in range(3)]

	def bcd_copy(self, target, value):
		address = self.address(target)
		if value.get('kind') in ('call', 'binary', 'index', 'conversion') or (
			value.get('kind') == 'unary' and value.get('operator') == '+'):
			self.bcd_load_registers(value)
			self.emit(f'\tsta ${address:04X}', f'\tstx ${address + 1:04X}', f'\tsty ${address + 2:04X}')
			return
		for i, source in enumerate(self.bcd_operand(value)):
			self.emit(f'\tlda {source}', f'\tsta ${address + i:04X}')

	def bcd_load_registers(self, value):
		"""Load bcd24 into A (low), X (middle), and Y (high)."""
		if value.get('bcd_constant_conversion') or value.get('bcd_runtime_conversion'):
			self.convert_value(value)
			return
		if value.get('kind') == 'call':
			self.call(value)
			return
		if value.get('kind') == 'unary' and value.get('operator') == '+':
			self.bcd_load_registers(value['operand'])
			return
		if value.get('kind') == 'binary' and value.get('operator') in ('+', '-', '*', '/', '%'):
			self.bcd_arithmetic_expression(value)
			return
		if value.get('kind') == 'index':
			self.index_pointer(value)
			self.emit('\tldy #$00', f'\tlda (${self.scratch:02X}),y', '\tpha',
				'\tiny', f'\tlda (${self.scratch:02X}),y', '\ttax',
				'\tiny', f'\tlda (${self.scratch:02X}),y', '\ttay', '\tpla')
			return
		if value.get('kind') == 'literal':
			data = self.bcd_bytes(value)
			self.emit(f'\tlda #${data[0]:02X}', f'\tldx #${data[1]:02X}', f'\tldy #${data[2]:02X}')
			return
		if value.get('kind') == 'name':
			decl = self.symbols[value['symbol']]
			if not decl.get('constant') and canonical(decl['type']) == 'bcd24':
				address = self.address(value)
				self.emit(f'\tlda ${address:04X}', f'\tldx ${address + 1:04X}',
					f'\tldy ${address + 2:04X}')
				return
		self.load(value, 0)
		self.emit('\tpha')
		self.load(value, 1)
		self.emit('\ttax')
		self.load(value, 2)
		self.emit('\ttay', '\tpla')

	def bcd_arithmetic_expression(self, node):
		"""Evaluate bcd24 addition or subtraction into A (low), X (middle), Y (high)."""
		a, b = self.arithmetic, self.arithmetic + 4
		if node['operator'] == '%':
			self.bcd_remainder(node['left'], node['right'])
			return
		if node['operator'] in ('*', '/') and node['right'].get('kind') != 'literal':
			if node['operator'] == '*': self.bcd_runtime_product(node['left'], node['right'])
			else: self.bcd_remainder(node['left'], node['right'], quotient=True)
			return
		if node['operator'] == '/' and node['right'].get('kind') == 'literal':
			factor = self.bcd_numeric(node['right'])
			fast_divisors = (0, 1, 2, 3, 5, 7, 10, 11, 13, 17, 19, 23, 29,
				100, 1000, 10000, 100000)
			if factor not in fast_divisors:
				# Use the shared runtime divider for uncommon literals. Its emitted
				# code is smaller than the unrolled literal path, with little added
				# runtime cost for the full-width values it handles.
				self.bcd_remainder(node['left'], node['right'], quotient=True)
				return
		if node['operator'] in ('*', '/'):
			self.bcd_load_registers(node['left'])
			self.emit(f'\tsta ${a:04X}', f'\tstx ${a + 1:04X}', f'\tsty ${a + 2:04X}')
			four, done = self.label('bcd_shift_four'), self.label('bcd_shift_done')
			self.emit(f'\tlda ${a:04X}', '\tcmp #$FF', '\tbne :+', f'\tjmp {four}', ':')
			def shift(start, width):
				factor = self.bcd_numeric(node['right'])
				def shift10(left):
					for _ in range(4):
						if left:
							self.emit(f'\tasl ${start:04X}')
							for i in range(1, width): self.emit(f'\trol ${start + i:04X}')
						else:
							self.emit(f'\tlsr ${start + width - 1:04X}')
							for i in reversed(range(width - 1)): self.emit(f'\tror ${start + i:04X}')
				def double():
					self.emit('\tsed', '\tclc')
					for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tadc ${start + i:04X}', f'\tsta ${start + i:04X}')
					self.emit('\tlda #$00', '\tadc #$00', f'\tsta ${b + 1:04X}', '\tcld')
				def half():
					# Carry between decimal byte pairs is either 0 or 50 in packed BCD.
					self.emit('\tlda #$00', f'\tsta ${b:04X}')
					for i in reversed(range(width)):
						addr = start + i
						self.emit(f'\tlda ${addr:04X}', '\tand #$0F', '\tlsr a', f'\tsta ${b + 2:04X}',
							f'\tlda ${addr:04X}', '\tand #$10', '\tbeq :+', f'\tlda ${b + 2:04X}',
							'\tclc', '\tadc #$05', f'\tsta ${b + 2:04X}', ':',
							f'\tlda ${addr:04X}', '\tand #$E0', '\tlsr a', '\tclc', f'\tadc ${b + 2:04X}',
							'\tclc', f'\tadc ${b:04X}', f'\tsta ${b + 2:04X}',
							f'\tlda ${addr:04X}', '\tand #$01', f'\tsta ${b + 1:04X}',
							'\tbeq :+', '\tlda #$50', ':', f'\tsta ${b:04X}',
							f'\tlda ${b + 2:04X}', f'\tsta ${addr:04X}')
				powers = (10, 100, 1000, 10000, 100000)
				if factor == 0:
					self.emit('\tlda #$00')
					for i in range(width): self.emit(f'\tsta ${start + i:04X}')
				elif factor == 1:
					pass
				elif factor not in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29) + powers and node['operator'] == '*':
					for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tsta ${b + i:04X}')
					self.emit('\tsed')
					for bit in bin(factor)[3:]:
						self.emit('\tclc')
						for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tadc ${start + i:04X}', f'\tsta ${start + i:04X}')
						if bit == '1':
							self.emit('\tclc')
							for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tadc ${b + i:04X}', f'\tsta ${start + i:04X}')
					self.emit('\tcld')
				elif factor not in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29) + powers:
					remainder = b + 4
					divisor = self.bcd_encode(factor, 4)
					self.emit('\tlda #$00')
					for i in range(4): self.emit(f'\tsta ${remainder + i:04X}')
					def divide_digit(high):
						loop, subtract, complete = (self.label('bcd_general_divide') for _ in range(3))
						for _ in range(4):
							self.emit(f'\tasl ${remainder:04X}')
							for j in range(1, 4): self.emit(f'\trol ${remainder + j:04X}')
						self.emit(f'\tlda ${b + 3:04X}')
						if high: self.emit('\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a')
						self.emit('\tand #$0F', f'\tora ${remainder:04X}', f'\tsta ${remainder:04X}', '\tldx #$00', loop + ':')
						for j in reversed(range(4)):
							self.emit(f'\tlda ${remainder + j:04X}', f'\tcmp #${divisor[j]:02X}', f'\tbcc {complete}', f'\tbne {subtract}')
						self.emit(subtract + ':', '\tsed', '\tsec')
						for j in range(4): self.emit(f'\tlda ${remainder + j:04X}', f'\tsbc #${divisor[j]:02X}', f'\tsta ${remainder + j:04X}')
						self.emit('\tcld', '\tinx', f'\tjmp {loop}', complete + ':', '\ttxa')
					for i in reversed(range(width)):
						self.emit(f'\tlda ${start + i:04X}', f'\tsta ${b + 3:04X}')
						divide_digit(True)
						self.emit('\tasl a', '\tasl a', '\tasl a', '\tasl a', '\tpha')
						divide_digit(False)
						self.emit(f'\tsta ${b + 2:04X}', '\tpla', f'\tora ${b + 2:04X}', f'\tsta ${start + i:04X}')
				elif factor in (3, 7, 11, 13, 17, 19, 23, 29) and node['operator'] == '*':
					for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tsta ${b + i:04X}')
					loop = self.label('bcd_multiply_loop')
					self.emit(f'\tldx #${factor - 1:02X}', '\tsed', loop + ':', '\tclc')
					for i in range(width): self.emit(f'\tlda ${start + i:04X}', f'\tadc ${b + i:04X}', f'\tsta ${start + i:04X}')
					self.emit('\tdex', f'\tbne {loop}', '\tcld')
				elif factor in (17, 19, 23, 29):
					# Decimal long division: combine the previous remainder and one digit.
					self.emit('\tlda #$00', f'\tsta ${b:04X}')
					def digit(high):
						loop, subtract, complete = (self.label('bcd_divide_step') for _ in range(3))
						self.emit(f'\tlda ${b:04X}', f'\tsta ${b + 3:04X}', '\tlda #$00', f'\tsta ${b + 4:04X}')
						for _ in range(2): self.emit(f'\tasl ${b + 3:04X}', f'\trol ${b + 4:04X}')
						self.emit('\tclc', f'\tlda ${b + 3:04X}', f'\tadc ${b:04X}', f'\tsta ${b + 3:04X}',
							'\tlda #$00', f'\tadc ${b + 4:04X}', f'\tsta ${b + 4:04X}',
							f'\tasl ${b + 3:04X}', f'\trol ${b + 4:04X}', f'\tlda ${b + 1:04X}')
						if high: self.emit('\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a')
						self.emit('\tand #$0F', '\tclc', f'\tadc ${b + 3:04X}', f'\tsta ${b + 3:04X}',
							'\tlda #$00', f'\tadc ${b + 4:04X}', f'\tsta ${b + 4:04X}', '\tldx #$00',
							loop + ':', f'\tlda ${b + 4:04X}', f'\tbne {subtract}', f'\tlda ${b + 3:04X}',
							f'\tcmp #${factor:02X}', f'\tbcc {complete}', subtract + ':', '\tsec',
							f'\tlda ${b + 3:04X}', f'\tsbc #${factor:02X}', f'\tsta ${b + 3:04X}',
							f'\tlda ${b + 4:04X}', '\tsbc #$00', f'\tsta ${b + 4:04X}', '\tinx', f'\tjmp {loop}',
							complete + ':', f'\tlda ${b + 3:04X}', f'\tsta ${b:04X}', '\ttxa')
					for i in reversed(range(width)):
						addr = start + i
						self.emit(f'\tlda ${addr:04X}', f'\tsta ${b + 1:04X}')
						digit(True)
						self.emit('\tasl a', '\tasl a', '\tasl a', '\tasl a', f'\tsta ${b + 2:04X}')
						digit(False)
						self.emit(f'\tora ${b + 2:04X}', f'\tsta ${addr:04X}')
				elif factor in (3, 7, 11, 13):
					table = self.label('bcd_divide_digit')
					values = [((10 * rem + digit) % factor << 4) | ((10 * rem + digit) // factor) if digit < 10 else 0 for rem in range(factor) for digit in range(16)]
					self.data.extend([table + ':', '\t.byte ' + ', '.join(f'${v:02X}' for v in values)])
					self.emit('\tlda #$00', f'\tsta ${b:04X}')
					for i in reversed(range(width)):
						addr = start + i
						self.emit(f'\tlda ${addr:04X}', f'\tsta ${b + 1:04X}', '\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a',
							f'\tora ${b:04X}', '\ttax', f'\tlda {table},x', '\tpha', '\tand #$0F',
							'\tasl a', '\tasl a', '\tasl a', '\tasl a', f'\tsta ${b + 2:04X}',
							'\tpla', '\tand #$F0', f'\tsta ${b:04X}', f'\tlda ${b + 1:04X}', '\tand #$0F',
							f'\tora ${b:04X}', '\ttax', f'\tlda {table},x', '\tpha', '\tand #$0F',
							f'\tora ${b + 2:04X}', f'\tsta ${addr:04X}', '\tpla', '\tand #$F0', f'\tsta ${b:04X}')
				elif factor == 2 and node['operator'] == '*': double()
				elif factor == 2: half()
				elif factor == 5 and node['operator'] == '*':
					half()
					shift10(True)
					self.emit(f'\tlda ${b + 1:04X}', '\tbeq :+', f'\tlda ${start:04X}', '\tora #$05', f'\tsta ${start:04X}', ':')
				elif factor == 5:
					double()
					shift10(False)
					self.emit(f'\tlda ${b + 1:04X}', '\tbeq :+', f'\tlda ${start + width - 1:04X}', '\tora #$10', f'\tsta ${start + width - 1:04X}', ':')
				else:
					for _ in range(len(str(factor)) - 1): shift10(node['operator'] == '*')

			shift(a, 3)
			self.emit(f'\tjmp {done}', four + ':')
			shift(a + 1, 2)
			self.emit(done + ':', f'\tlda ${a:04X}', f'\tldx ${a + 1:04X}', f'\tldy ${a + 2:04X}')
			return
		self.bcd_load_registers(node['left'])
		self.emit('\tpha', '\ttxa', '\tpha', '\ttya', '\tpha')
		self.bcd_load_registers(node['right'])
		self.emit(f'\tsta ${b:04X}', f'\tstx ${b + 1:04X}', f'\tsty ${b + 2:04X}',
			'\tpla', f'\tsta ${a + 2:04X}', '\tpla', f'\tsta ${a + 1:04X}', '\tpla', f'\tsta ${a:04X}')
		ordinary, ready = self.label('bcd_expression_rhs_normal'), self.label('bcd_expression_rhs_ready')
		self.emit(f'\tlda ${b:04X}', '\tcmp #$FF', f'\tbne {ordinary}',
			f'\tlda ${b + 1:04X}', f'\tsta ${b:04X}', f'\tlda ${b + 2:04X}',
			f'\tsta ${b + 1:04X}', '\tlda #$00', f'\tsta ${b + 2:04X}',
			f'\tjmp {ready}', ordinary + ':', ready + ':')
		four, done = self.label('bcd_expression_four'), self.label('bcd_expression_done')
		self.emit(f'\tlda ${a:04X}', '\tcmp #$FF', f'\tbeq {four}', '\tsed',
			'\tclc' if node['operator'] == '+' else '\tsec')
		instruction = 'adc' if node['operator'] == '+' else 'sbc'
		for i in range(3): self.emit(f'\tlda ${a + i:04X}', f'\t{instruction} ${b + i:04X}', f'\tsta ${a + i:04X}')
		self.emit('\tcld', f'\tjmp {done}', four + ':', '\tsed',
			'\tclc' if node['operator'] == '+' else '\tsec')
		for i in range(2): self.emit(f'\tlda ${a + i + 1:04X}', f'\t{instruction} ${b + i:04X}', f'\tsta ${a + i + 1:04X}')
		self.emit('\tcld', done + ':', f'\tlda ${a:04X}', f'\tldx ${a + 1:04X}', f'\tldy ${a + 2:04X}')

	def bcd_runtime_product(self, left, right):
		"""Multiply numeric BCD values modulo one million, preserving the left suffix."""
		a, multiplicand, multiplier, flag = self.arithmetic, self.arithmetic + 4, self.arithmetic + 8, self.arithmetic + 12
		self.bcd_load_registers(left)
		self.emit('\tpha', '\ttxa', '\tpha', '\ttya', '\tpha')
		self.bcd_load_registers(right)
		self.emit(f'\tsta ${multiplier:04X}', f'\tstx ${multiplier + 1:04X}', f'\tsty ${multiplier + 2:04X}',
			'\tpla', f'\tsta ${multiplicand + 2:04X}', '\tpla', f'\tsta ${multiplicand + 1:04X}',
			'\tpla', f'\tsta ${multiplicand:04X}', '\tlda #$00', f'\tsta ${flag:04X}')
		for address, left_operand in ((multiplicand, True), (multiplier, False)):
			ordinary = self.label('bcd_product_ordinary')
			self.emit(f'\tlda ${address:04X}', '\tcmp #$FF', f'\tbne {ordinary}')
			if left_operand: self.emit('\tlda #$01', f'\tsta ${flag:04X}')
			self.emit(f'\tlda ${address + 1:04X}', f'\tsta ${address:04X}', f'\tlda ${address + 2:04X}',
				f'\tsta ${address + 1:04X}', '\tlda #$00', f'\tsta ${address + 2:04X}', ordinary + ':')
		self.emit('\tlda #$00')
		for i in range(3): self.emit(f'\tsta ${a + i:04X}')
		for byte in reversed(range(3)):
			for high in (True, False):
				for _ in range(4):
					self.emit(f'\tasl ${a:04X}', f'\trol ${a + 1:04X}', f'\trol ${a + 2:04X}')
				self.emit(f'\tlda ${multiplier + byte:04X}')
				if high: self.emit('\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a')
				loop, done = self.label('bcd_mul_digit'), self.label('bcd_mul_digit_done')
				self.emit('\tand #$0F', '\ttax', f'\tbeq {done}', '\tsed', loop + ':', '\tclc')
				for i in range(3): self.emit(f'\tlda ${a + i:04X}', f'\tadc ${multiplicand + i:04X}', f'\tsta ${a + i:04X}')
				self.emit('\tdex', f'\tbne {loop}', '\tcld', done + ':')
		done = self.label('bcd_product_done')
		self.emit(f'\tlda ${flag:04X}', f'\tbeq {done}', f'\tlda ${a + 1:04X}', f'\tsta ${a + 2:04X}',
			f'\tlda ${a:04X}', f'\tsta ${a + 1:04X}', '\tlda #$FF', f'\tsta ${a:04X}', done + ':',
			f'\tlda ${a:04X}', f'\tldx ${a + 1:04X}', f'\tldy ${a + 2:04X}')

	def bcd_remainder(self, left, right, quotient=False):
		"""Compute decimal remainder; operands may call functions and are evaluated once."""
		a, divisor, rem, flag = self.arithmetic, self.arithmetic + 4, self.arithmetic + 8, self.arithmetic + 12
		literal_divisor = None
		if right.get('kind') == 'literal':
			literal_divisor = self.bcd_bytes(right)
			if literal_divisor[0] == 0xFF:
				literal_divisor = [literal_divisor[1], literal_divisor[2], 0]
		def divisor_operand(index):
			if literal_divisor is not None:
				return f'#${literal_divisor[index]:02X}'
			return f'${divisor + index:04X}'
		self.bcd_load_registers(left)
		self.emit('\tpha', '\ttxa', '\tpha', '\ttya', '\tpha')
		self.bcd_load_registers(right)
		self.emit(f'\tsta ${divisor:04X}', f'\tstx ${divisor + 1:04X}', f'\tsty ${divisor + 2:04X}',
			'\tpla', f'\tsta ${a + 2:04X}', '\tpla', f'\tsta ${a + 1:04X}', '\tpla', f'\tsta ${a:04X}')
		def normalize(address, save_flag):
			ordinary = self.label('bcd_mod_ordinary')
			if save_flag: self.emit('\tlda #$00', f'\tsta ${flag:04X}')
			self.emit(f'\tlda ${address:04X}', '\tcmp #$FF', f'\tbne {ordinary}')
			if save_flag: self.emit('\tlda #$01', f'\tsta ${flag:04X}')
			self.emit(f'\tlda ${address + 1:04X}', f'\tsta ${address:04X}',
				f'\tlda ${address + 2:04X}', f'\tsta ${address + 1:04X}', '\tlda #$00', f'\tsta ${address + 2:04X}', ordinary + ':')
		normalize(a, True)
		normalize(divisor, False)
		self.emit('\tlda #$00')
		for i in range(4): self.emit(f'\tsta ${rem + i:04X}')
		zero, finish = self.label('bcd_mod_zero'), self.label('bcd_mod_finish')
		self.emit(f'\tlda ${divisor:04X}', f'\tora ${divisor + 1:04X}', f'\tora ${divisor + 2:04X}',
			'\tbne :+', f'\tjmp {zero}', ':')
		for byte in reversed(range(3)):
			for high in (True, False):
				loop, subtract, complete = (self.label('bcd_mod_digit') for _ in range(3))
				for _ in range(4):
					self.emit(f'\tasl ${rem:04X}')
					for i in range(1, 4): self.emit(f'\trol ${rem + i:04X}')
				self.emit(f'\tlda ${a + byte:04X}')
				if high: self.emit('\tlsr a', '\tlsr a', '\tlsr a', '\tlsr a')
				self.emit('\tand #$0F', f'\tora ${rem:04X}', f'\tsta ${rem:04X}', '\tldx #$00', loop + ':',
					f'\tlda ${rem + 3:04X}', f'\tbne {subtract}')
				for i in reversed(range(3)):
					self.emit(f'\tlda ${rem + i:04X}', f'\tcmp {divisor_operand(i)}', f'\tbcc {complete}', f'\tbne {subtract}')
				self.emit(subtract + ':', '\tsed', '\tsec')
				for i in range(3): self.emit(f'\tlda ${rem + i:04X}', f'\tsbc {divisor_operand(i)}', f'\tsta ${rem + i:04X}')
				self.emit(f'\tlda ${rem + 3:04X}', '\tsbc #$00', f'\tsta ${rem + 3:04X}', '\tcld', '\tinx', f'\tjmp {loop}', complete + ':')
				if quotient:
					if high: self.emit('\ttxa', '\tasl a', '\tasl a', '\tasl a', '\tasl a', f'\tsta ${divisor + 3:04X}')
					else: self.emit('\ttxa', f'\tora ${divisor + 3:04X}', f'\tsta ${a + byte:04X}')
		result = a if quotient else rem
		if quotient:
			end = self.label('bcd_div_nonzero')
			self.emit(f'\tjmp {end}', zero + ':', '\tlda #$00')
			for i in range(3): self.emit(f'\tsta ${a + i:04X}')
			self.emit(end + ':')
		else: self.emit(zero + ':')
		self.emit(f'\tlda ${flag:04X}', f'\tbeq {finish}',
			f'\tlda ${result + 1:04X}', f'\tsta ${result + 2:04X}', f'\tlda ${result:04X}', f'\tsta ${result + 1:04X}',
			'\tlda #$FF', f'\tsta ${result:04X}', finish + ':',
			f'\tlda ${result:04X}', f'\tldx ${result + 1:04X}', f'\tldy ${result + 2:04X}')

	def bcd_index_write(self, target, value, operator):
		self.index_pointer(target, writing=True)
		self.save_index_pointer()
		if operator != '=':
			for byte in range(3):
				self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', f'\tsta ${self.bcd_index_snapshot + byte:04X}')
			snapshot = {'kind': 'name', 'symbol': 'bcd_index_snapshot', 'inferred_type': 'bcd24'}
			self.symbols['bcd_index_snapshot'] = {'kind': 'declaration', 'name': 'bcd indexed value', 'symbol': 'bcd_index_snapshot', 'type': 'bcd24'}
			self.bcd_arithmetic_expression({'left': snapshot, 'right': value, 'operator': operator[0]})
		else:
			self.bcd_load_registers(value)
		self.emit(f'\tsta ${self.bcd_index_snapshot:04X}', f'\tstx ${self.bcd_index_snapshot + 1:04X}', f'\tsty ${self.bcd_index_snapshot + 2:04X}')
		self.restore_index_pointer()
		for byte in range(3):
			self.emit(f'\tlda ${self.bcd_index_snapshot + byte:04X}', f'\tldy #${byte:02X}', f'\tsta (${self.scratch:02X}),y')

	def bcd_compound(self, node):
		target, value = node['target'], node['value']
		if target['kind'] == 'index':
			self.bcd_index_write(target, value, node['operator'])
			return
		address = self.address(target)
		step = self.bcd_numeric(value) if value.get('kind') == 'literal' else None
		if (self.optimize_assembly_output and step in (1, 10, 100, 1000, 10000, 100000) and
			node['operator'] in ('+=', '-=')):
			self.bcd_small_compound(address, node['operator'] == '-=', step)
			return
		self.bcd_arithmetic_expression({'left': target, 'right': value, 'operator': node['operator'][0]})
		self.emit(f'\tsta ${address:04X}', f'\tstx ${address + 1:04X}', f'\tsty ${address + 2:04X}')

	def bcd_small_compound(self, address, subtract, step):
		"""Update a named bcd24 by a decimal power of ten directly."""
		four, done = self.label('bcd_small_four'), self.label('bcd_small_done')
		operation = 'sbc' if subtract else 'adc'
		first_byte = 0 if step < 100 else 1 if step < 10000 else 2
		four_byte = 1 if first_byte == 0 else first_byte + 1
		operand = 0x10 if step in (10, 1000, 100000) else 0x01
		four_operand = 0 if step >= 10000 else operand
		def adjust(offset, amount):
			self.emit(f'\tlda ${address + offset:04X}', f'\t{operation} #${amount:02X}',
				f'\tsta ${address + offset:04X}')
		self.emit(f'\tlda ${address:04X}', '\tcmp #$FF', f'\tbeq {four}', '\tsed',
			'\tsec' if subtract else '\tclc')
		for offset in range(first_byte, 3):
			adjust(offset, operand if offset == first_byte else 0)
		self.emit('\tcld', f'\tjmp {done}', four + ':', '\tsed',
			'\tsec' if subtract else '\tclc')
		for offset in range(four_byte, 3):
			adjust(offset, four_operand if offset == four_byte else 0)
		self.emit('\tcld', done + ':', f'\tlda ${address:04X}',
			f'\tldx ${address + 1:04X}', f'\tldy ${address + 2:04X}')

	def constant_label(self, decl, node):
		symbol = decl['symbol']
		if symbol not in self.constant_labels:
			type_name = canonical(decl['type'])
			if type_name == 'bcd24':
				data = self.bcd_bytes(decl['value'])
			elif type_name in ('tile', 'glyph', 'sprite', 'bitmap'):
				data = self.graphic_bytes(decl.get('value'), node, type_name, {symbol})
			elif type_name in ('arr', 'str'):
				data = self.constant_collection_bytes(decl, node)
			else:
				value = self.scalar_constant(decl, node)
				size = SIZES[type_name]
				data = [(value >> (8 * byte)) & 255 for byte in range(size)]
			label = self.label('constant')
			self.constant_labels[symbol] = label
			self.data.append(label + ':')
			for offset in range(0, len(data), 16):
				self.data.append('\t.byte ' + ', '.join(f'${v:02X}' for v in data[offset:offset + 16]))
		return self.constant_labels[symbol]

	def fixed_constant(self, decl, node, active=None):
		active = set() if active is None else active
		if decl['symbol'] in active: self.fail(node, f"circular constant '{decl['name']}'")
		active.add(decl['symbol'])
		def evaluate(value, type_name):
			if value is None: self.fail(node, f"constant '{decl['name']}' needs an initializer")
			fixed = self.fixed_literal(value, type_name)
			if fixed is not None: return fixed
			if value['kind'] == 'conversion':
				conversion_decl = {'name': decl['name'], 'symbol': decl['symbol'] + ':conversion', 'type': canonical(value['target_type']), 'value': value}
				return self.constant_number(conversion_decl, node, active)
			if value['kind'] == 'index' and value.get('access') in ('lo', 'mid', 'hi'):
				byte_decl = {'name': decl['name'], 'symbol': decl['symbol'] + ':byte', 'type': 'u8', 'value': value}
				return self.constant_number(byte_decl, node, active)
			if value['kind'] == 'name':
				other = self.symbols[value['symbol']]
				if not other.get('constant'): self.fail(node, 'constant expression requires constant values')
				return self.scalar_constant(other, node, active)
			if value['kind'] == 'binary' and value['operator'] in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>'):
				operation_type = value.get('inferred_type')
				if operation_type not in ('p8', 'p16'): operation_type = type_name
				left, right = evaluate(value['left'], operation_type), evaluate(value['right'], operation_type)
				op = value['operator']
				fraction = 4 if operation_type == 'p8' else 8
				if op == '+': result = left + right
				elif op == '-': result = left - right
				elif op == '*': result = (left * right) >> fraction
				elif op == '&': result = left & right
				elif op == '|': result = left | right
				elif op == '<<': result = left << right
				elif op == '>>': result = left >> right
				else:
					if not right: return 0
					result = (left << fraction) // right if op == '/' else left % right
				return result & (0xFF if operation_type == 'p8' else 0xFFFF)
			self.fail(node, f"unsupported constant expression for '{decl['name']}'")
		try:
			return evaluate(decl.get('value'), canonical(decl['type']))
		finally:
			active.remove(decl['symbol'])

	def constant_number(self, decl, node, active=None):
		active = set() if active is None else active
		if decl['symbol'] in active:
			self.fail(node, f"circular constant '{decl['name']}'")
		active.add(decl['symbol'])

		def evaluate(value):
			if value is None: self.fail(node, f"constant '{decl['name']}' needs an initializer")
			kind = value['kind']
			if kind == 'conversion':
				if value.get('bcd_constant_conversion'): return self.bcd_constant_conversion(value, active)
				raw = evaluate(value['value'])
				return constant_conversion(raw, value['value']['inferred_type'], canonical(value['target_type']))
			if kind == 'literal': return self.literal(value)
			if kind == 'index' and value.get('access') == 'selector':
				if value['base']['kind'] == 'index' and self.bank_static_index(value['base']['index']) is None:
					self.fail(value, 'constant selector requires a constant array index')
				return self.bank_graphic_access(value)
			if kind == 'name':
				other = self.symbols[value['symbol']]
				if not other.get('constant'): self.fail(node, 'constant expression requires constant values')
				if canonical(other['type']) in ('p8', 'p16') or value.get('conversion', {}).get('kind') == 'zero_extend':
					return self.scalar_constant(other, node, active)
				return self.constant_number(other, node, active)
			if kind == 'index' and value.get('access') in ('lo', 'mid', 'hi'):
				base = value['base']
				if base.get('inferred_type') == 'bcd24' and base['kind'] == 'name':
					source = self.symbols[base['symbol']]
					if not source.get('constant'): self.fail(node, 'constant expression requires constant values')
					return self.bcd_bytes(source['value'])[self.byte_offset(value)]
				return (evaluate(base) >> (8 * self.byte_offset(value))) & 0xFF
			if kind == 'index' and value.get('access') == 'abs':
				number = evaluate(value['base'])
				type_name = value['base'].get('inferred_type')
				bits = 8 if type_name == 's8' else 16
				raw = number & ((1 << bits) - 1)
				signed = raw - (1 << bits) if raw & (1 << (bits - 1)) else raw
				return -signed if signed < 0 else signed
			if kind == 'index' and value['base'].get('inferred_type') == 'bitmap' and value['base']['kind'] == 'name':
				bitmap = self.symbols[value['base']['symbol']]
				if not bitmap.get('constant'): self.fail(node, 'constant expression requires a constant bitmap')
				data = self.graphic_bytes(bitmap.get('value'), node, 'bitmap', {bitmap['symbol']})
				if value.get('access') == 'width': return data[0]
				if value.get('access') == 'height': return data[1]
				index = evaluate(value['index'])
				if not 0 <= index < len(data) - 2: self.fail(value, 'bitmap index is out of bounds')
				return data[index + 2]
			if kind == 'index' and value['base'].get('inferred_type') == 'f8':
				bit = value['index']
				if value.get('access') == 'field':
					base = self.symbols[value['base']['symbol']]
					items = (base.get('value') or {}).get('items', [])
					position = next((i for i, item in enumerate(items) if item.get('symbol') == bit.get('symbol')), None)
					if position is None: self.fail(value, 'unknown bitfield member')
				else: position = evaluate(bit)
				if not 0 <= position < 8: self.fail(value, 'bit index must be between 0 and 7')
				return (evaluate(value['base']) >> position) & 1
			if kind == 'index' and value.get('access') is None and value['base']['kind'] == 'name':
				collection = self.symbols[value['base']['symbol']]
				if not collection.get('constant') or canonical(collection['type']) not in ('arr', 'str'):
					self.fail(node, 'constant expression requires a constant collection')
				if canonical(collection['type']) == 'str':
					data = self.constant_collection_bytes(collection, node)
					index = evaluate(value['index'])
					if not 0 <= index < data[0]: self.fail(value, 'collection index is out of bounds')
					return data[1 + index]
				_, items = self.constant_collection_value(collection, node)
				if items and items.get('collection_conversion'):
					data = self.constant_collection_bytes(collection, node)
					index = evaluate(value['index'])
					if not 0 <= index < data[0]: self.fail(value, 'collection index is out of bounds')
					return data[1 + index]
				if not items or items['kind'] != 'list': self.fail(node, 'constant array requires a list initializer')
				index = evaluate(value['index'])
				if not 0 <= index < len(items['items']): self.fail(value, 'collection index is out of bounds')
				item_decl = {'name': collection['name'], 'symbol': collection['symbol'] + ':element:' + str(index),
					'type': canonical(collection['element_type']), 'value': items['items'][index]}
				return self.scalar_constant(item_decl, node, active)
			if kind == 'list' and canonical(decl['type']) == 'f8':
				if len(value['items']) > 8: self.fail(node, 'bitfield exceeds eight named bits')
				bits = 0
				for bit, item in enumerate(value['items']):
					if item['kind'] != 'named_value': self.fail(node, 'bitfield constant requires named bits')
					flag = evaluate(item['value'])
					if flag not in (0, 1): self.fail(item, 'bitfield constant value must be 0 or 1')
					bits |= flag << bit
				return bits
			if kind == 'unary' and value['operator'] in ('+', '-'):
				result = evaluate(value['operand'])
				return -result if value['operator'] == '-' else result
			if kind == 'unary' and value['operator'] == '!':
				return int(evaluate(value['operand']) == 0)
			if kind == 'binary' and value['operator'] in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>'):
				left, right = evaluate(value['left']), evaluate(value['right'])
				op = value['operator']
				if op == '+': return left + right
				if op == '-': return left - right
				if op == '*': return left * right
				if op == '&': return left & right
				if op == '|': return left | right
				if op == '<<': return left << right
				if op == '>>': return left >> right
				if not right: return 0
				quotient = (abs(left) // abs(right)) * (-1 if (left < 0) != (right < 0) else 1)
				return left // right if op == '/' else left - quotient * right
			self.fail(node, f"unsupported constant expression for '{decl['name']}'")

		try:
			return evaluate(decl.get('value'))
		finally:
			active.remove(decl['symbol'])

	def assembly_constant(self, decl, node):
		number = self.scalar_constant(decl, node)
		type_name = canonical(decl['type'])
		if type_name in ('u8', 's8', 'p8', 'c8', 'b8', 'f8'):
			return f'${number & 0xFF:02X}'
		if type_name in ('u16', 's16', 'p16'):
			return f'${number & 0xFFFF:04X}'
		self.fail(node, f"inline assembly constant '{decl['name']}' must be numeric or character")

	def assembly(self, node):
		bindings = {name: self.symbols[symbol] for name, symbol in node.get('bindings', {}).items() if symbol in self.symbols}
		for line in node['body'].splitlines():
			quote = None
			escaped = False
			comment_start = len(line)
			for i, char in enumerate(line):
				if escaped:
					escaped = False
				elif quote and char == '\\':
					escaped = True
				elif quote and char == quote:
					quote = None
				elif not quote and char in ('"', "'"):
					quote = char
				elif not quote and char == ';':
					comment_start = i
					break
			code, comment = line[:comment_start], line[comment_start:]
			instruction = re.match(r'^(\s*(?:[A-Za-z_][A-Za-z_0-9]*:\s*)?\S+)(.*)$', code)
			if not instruction:
				if comment: self.emit(comment)
				continue
			operands = instruction.group(2)
			def replace_byte(match):
				if match.group(1) is None: return match.group(0)
				name, part = match.group(1), match.group(2).lower()
				decl = bindings.get(name.lower())
				if decl is None: self.fail(node, f"unknown byte accessor value '{name}' in inline assembly")
				type_name = canonical(decl['type'])
				if type_name != 'bcd24' and (type_name not in ('u16', 's16', 'p16') or part == 'mid'):
					self.fail(node, 'lo and hi require a 16-bit value or bcd24; mid requires bcd24')
				offset = 0 if part == 'lo' else 1 if part == 'mid' or type_name != 'bcd24' else 2
				if decl.get('constant'):
					value = self.bcd_bytes(decl['value'])[offset] if type_name == 'bcd24' else (self.scalar_constant(decl, node) >> (8 * offset)) & 255
					return f"${value:02X}"
				return f'${self.address(decl) + offset:04X}'
			operands = re.sub(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?<![\w$])([A-Za-z_][A-Za-z_0-9]*)\s*\[\s*(lo|mid|hi)\s*\]''',
				replace_byte, operands, flags=re.IGNORECASE)
			def replace(match):
				name = match.group(0)
				if name[0] in ('"', "'"):
					return name
				if name.lower() in ('x', 'y') and operands[:match.start()].rstrip().endswith(','):
					return name
				decl = bindings.get(name.lower())
				if decl is None: return name
				if decl.get('constant'):
					return self.assembly_constant(decl, node)
				return f'${self.address(decl):04X}'
			code = instruction.group(1) + re.sub(
				r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?<![\w$])[A-Za-z_][A-Za-z_0-9]*''',
				replace, operands)
			if code.strip() or comment:
				self.emit(code + comment)

	def fixed_literal(self, node, type_name):
		literal = node
		sign = 1
		if node['kind'] == 'unary' and node['operator'] in ('+', '-'):
			literal = node['operand']
			if node['operator'] == '-': sign = -1
		if literal['kind'] != 'literal' or literal['type'] not in ('integer', 'hex_integer', 'binary_integer', 'fixed_point'):
			return None
		try:
			value = Decimal(str(literal['value'])) * sign
			fraction = 4 if type_name == 'p8' else 8
			maximum = Decimal(255 if type_name == 'p8' else 65535) / (1 << fraction)
			if value < 0 or value > maximum: self.fail(node, f'literal out of range for {type_name}')
			return int((value * (1 << fraction)).to_integral_value(rounding=ROUND_HALF_UP))
		except (InvalidOperation, ValueError):
			self.fail(node, 'invalid fixed-point literal')

	def arithmetic_load(self, value, byte, target_type):
		if value.get('raw_unit'):
			self.emit(f'\tlda #${1 if byte == 0 else 0:02X}')
			return
		if (byte == 0 and value['kind'] == 'binary' and value['operator'] in ('&', '|') and
				value.get('inferred_type') in ('u8', 's8', 'c8', 'b8', 'f8')):
			self.byte_bitwise(value)
			return
		if value['kind'] == 'binary' and value['operator'] in ('+', '-', '*', '/', '%', '&', '|', '<<', '>>') and target_type in ('u8', 's8', 'p8', 'c8', 'b8', 'f8'):
			type_name = value.get('inferred_type')
			self.expression_arithmetic(value, type_name if type_name in ('u8', 's8', 'p8', 'c8', 'b8', 'f8') else target_type)
			return
		if target_type in ('p8', 'p16'):
			fixed = self.fixed_literal(value, target_type)
			if fixed is not None:
				self.emit(f'\tlda #${(fixed >> (8 * byte)) & 255:02X}')
				return
		if byte and value.get('conversion', {}).get('kind') == 'zero_extend':
			self.emit('\tlda #$00')
		else:
			self.load(value, byte)

	def load_word(self, value, target_type):
		"""Evaluate a word once, returning its low byte in A and high byte in X."""
		type_name = value.get('inferred_type')
		if value['kind'] == 'unary' and value['operator'] == '-':
			self.load_word(value['operand'], target_type)
			self.emit('\teor #$FF', '\tclc', '\tadc #$01', '\tpha', '\ttxa',
				'\teor #$FF', '\tadc #$00', '\ttax', '\tpla')
			return
		if value['kind'] == 'index' and value.get('access') == 'abs':
			self.load_abs(value, 0)
			return
		if value['kind'] == 'conversion':
			self.convert_value(value)
			if type_name not in ('u16', 's16', 'p16'): self.emit('\tldx #$00')
			return
		if value['kind'] == 'unary' and value['operator'] == '@':
			self.load_address_word(value['operand'])
			return
		if value['kind'] == 'call' and type_name in ('u16', 's16', 'p16'):
			self.call(value)
			return
		if value['kind'] == 'index' and value.get('access') in ('plane_zero', 'plane_one'):
			if value['base'].get('symbol') not in self.bank_parameter_slots:
				self.bank_graphic_access(value)
			if value['base']['kind'] == 'index' and self.bank_static_index(value['base']['index']) is None:
				self.load(value['base']['index'])
			address = self.writable_bank_plane(value)
			if address is not None:
				self.emit(f'\tlda #${address & 255:02X}', f'\tldx #${address >> 8:02X}')
			else:
				label = 'wl_graphics_plane_' + ('0' if value['access'] == 'plane_zero' else '1')
				self.emit(f'\tlda #<{label}', f'\tldx #>{label}')
			return
		if value['kind'] == 'name':
			decl = self.symbols[value['symbol']]
			if not decl.get('constant') and type_name in ('u16', 's16', 'p16'):
				address = self.address(value)
				self.emit(f'\tlda ${address:04X}', f'\tldx ${address + 1:04X}')
				return
		if value['kind'] == 'index':
			static = self.static_collection_element(value)
			if static is not None:
				element, raw = static
				if SIZES[element] == 2:
					self.emit(f'\tlda #${raw & 255:02X}', f'\tldx #${(raw >> 8) & 255:02X}')
					return
		if value['kind'] == 'index' and type_name in ('u16', 's16', 'p16'):
			self.index_pointer(value)
			self.emit('\tldy #$00', f'\tlda (${self.scratch:02X}),y', '\tpha',
				'\tiny', f'\tlda (${self.scratch:02X}),y', '\ttax', '\tpla')
			return
		if value['kind'] == 'binary' and type_name not in ('u8', 's8', 'p8', 'c8', 'b8', 'b1', 'f8'):
			op = value['operator']
			if op in ('*', '/', '%', '&', '|', '<<', '>>'):
				self.expression_arithmetic(value, type_name if type_name in ('u16', 's16', 'p16') else target_type)
				return
			if op not in ('+', '-'):
				self.fail(value, f'16-bit operator {op} is not supported yet')
			if self.optimize_assembly_output and type_name in ('u16', 's16', 'p16'):
				right = value['right']
				constant = None
				if type_name == 'p16' and right.get('kind') in ('literal', 'unary'):
					constant = self.fixed_literal(right, type_name)
				elif right.get('kind') in ('literal', 'unary'):
					sign = 1
					if right.get('kind') == 'unary' and right.get('operator') in ('+', '-'):
						sign = -1 if right['operator'] == '-' else 1
						right = right['operand']
					if right.get('kind') == 'literal' and right.get('type') in ('integer', 'hex_integer', 'binary_integer'):
						constant = right.get('value') * sign & 0xffff
				if constant is not None:
					self.load_word(value['left'], target_type)
					operation = 'adc' if op == '+' else 'sbc'
					self.emit('\tclc' if operation == 'adc' else '\tsec',
						f'\t{operation} #${constant & 255:02X}', '\tpha', '\ttxa',
						f'\t{operation} #${constant >> 8:02X}', '\ttax', '\tpla')
					return
			self.load_word(value['left'], target_type)
			self.emit('\tpha', '\ttxa', '\tpha')
			self.load_word(value['right'], target_type)
			self.emit(f'\tsta ${self.scratch:02X}', f'\tstx ${self.scratch + 1:02X}',
				'\tpla', '\ttax', '\tpla', '\tclc' if op == '+' else '\tsec',
				f"\t{'adc' if op == '+' else 'sbc'} ${self.scratch:02X}", '\tpha',
				'\ttxa', f"\t{'adc' if op == '+' else 'sbc'} ${self.scratch + 1:02X}",
				'\ttax', '\tpla')
			return
		if type_name in ('u8', 's8', 'p8', 'c8', 'b8', 'b1', 'f8'):
			self.load(value)
			self.emit('\tldx #$00')
			return
		self.arithmetic_load(value, 0, target_type)
		self.emit('\tpha')
		self.arithmetic_load(value, 1, target_type)
		self.emit('\ttax', '\tpla')

	def expression_arithmetic(self, node, type_name):
		width = 2 if type_name in ('u16', 's16', 'p16') else 1
		if width == 1 and type_name in ('u8', 's8', 'c8', 'b8', 'f8') and (
				node['operator'] in ('+', '-') and node['right'].get('kind') == 'literal' and
				node['right'].get('type') in ('integer', 'hex_integer', 'binary_integer')):
			amount = self.literal(node['right'])
			self.arithmetic_load(node['left'], 0, type_name)
			self.emit('\tclc' if node['operator'] == '+' else '\tsec',
				f"\t{'adc' if node['operator'] == '+' else 'sbc'} #${amount & 0xFF:02X}")
			return
		if node['operator'] in ('<<', '>>') and node['right'].get('kind') == 'literal':
			amount = self.literal(node['right'])
			if isinstance(amount, int) and 0 <= amount <= 255:
				if amount >= width * 8:
					self.emit('\tlda #$00')
					if width == 2: self.emit('\tldx #$00')
					return
				if width == 2:
					self.load_word(node['left'], type_name)
					self.emit(f'\tsta ${self.arithmetic:04X}',
						f'\tstx ${self.arithmetic + 1:04X}')
				else:
					self.arithmetic_load(node['left'], 0, type_name)
					self.emit(f'\tsta ${self.arithmetic:04X}')
				for _ in range(amount):
					if node['operator'] == '<<':
						self.emit(f'\tasl ${self.arithmetic:04X}')
						if width == 2: self.emit(f'\trol ${self.arithmetic + 1:04X}')
					else:
						self.emit(f'\tlsr ${self.arithmetic + width - 1:04X}')
						if width == 2: self.emit(f'\tror ${self.arithmetic:04X}')
				self.emit(f'\tlda ${self.arithmetic:04X}')
				if width == 2: self.emit(f'\tldx ${self.arithmetic + 1:04X}')
				return
		if width == 1 and node['operator'] in ('+', '-'):
			self.arithmetic_load(node['left'], 0, type_name)
			self.emit('\tpha')
			self.arithmetic_load(node['right'], 0, type_name)
			self.emit(f'\tsta ${self.scratch:02X}', '\tpla',
				'\tclc' if node['operator'] == '+' else '\tsec',
				f"\t{'adc' if node['operator'] == '+' else 'sbc'} ${self.scratch:02X}")
			return
		# A literal on the right has no side effects and need not be staged when
		# arithmetic_op can use it directly. Evaluate the left exactly once.
		right = node['right']
		shortcut = False
		if right.get('kind') == 'literal' and node['operator'] in ('*', '/', '%'):
			if type_name in ('p8', 'p16'):
				factor = self.fixed_literal(right, type_name)
				shortcut = factor == 0 or node['operator'] in ('*', '/') and factor == (16 if type_name == 'p8' else 256)
			elif right.get('type') in ('integer', 'hex_integer', 'binary_integer'):
				factor = right.get('value')
				if isinstance(factor, int) and 0 <= factor < 1 << (8 * width):
					power = factor > 0 and factor & (factor - 1) == 0
					unsigned = type_name not in ('s8', 's16', 'p8', 'p16')
					shortcut = (type_name not in ('p8', 'p16') and
						(node['operator'] == '*' and (factor == 0 or power or factor in (3, 5, 10)) or
						node['operator'] in ('/', '%') and factor == 0 or
						node['operator'] == '/' and not unsigned and power and factor < 1 << (8 * width - 1) or
						unsigned and node['operator'] in ('/', '%') and (power or factor in (3, 5, 10))))
		if shortcut:
			a = self.arithmetic
			if width == 2:
				self.load_word(node['left'], type_name)
				self.emit(f'\tsta ${a:04X}', f'\tstx ${a + 1:04X}')
			else:
				self.arithmetic_load(node['left'], 0, type_name)
				self.emit(f'\tsta ${a:04X}')
			self.arithmetic_op(node['operator'] + '=', type_name, a, node)
			if width == 2: self.emit(f'\tldx ${a + 1:04X}')
			self.emit(f'\tlda ${a:04X}')
			return
		for operand in (node['left'], node['right']):
			if width == 2:
				self.load_word(operand, type_name)
				self.emit('\tpha', '\ttxa', '\tpha')
			else:
				self.arithmetic_load(operand, 0, type_name)
				self.emit('\tpha')
		a, b = self.arithmetic, self.arithmetic + 4
		for i in reversed(range(width)): self.emit('\tpla', f'\tsta ${b + i:04X}')
		for i in reversed(range(width)): self.emit('\tpla', f'\tsta ${a + i:04X}')
		self.arithmetic_op(node['operator'] + '=', type_name, a, node)
		if width == 2: self.emit(f'\tldx ${a + 1:04X}')
		self.emit(f'\tlda ${a:04X}')

	def negate_word(self, address):
		self.emit('\tsec', '\tlda #$00', f'\tsbc ${address:04X}', f'\tsta ${address:04X}',
			'\tlda #$00', f'\tsbc ${address + 1:04X}', f'\tsta ${address + 1:04X}')

	def compound(self, node):
		target, value, op = node['target'], node['value'], node['operator']
		type_name = target.get('inferred_type')
		if (self.optimize_assembly_output and target['kind'] == 'name'
			and type_name in ('u8', 's8') and op in ('+=', '-=')
			and value.get('kind') == 'literal' and self.literal(value) == 1
			and not self.symbols[target['symbol']].get('reference')):
			self.emit('\tclc' if op == '+=' else '\tsec', f'\tlda ${self.address(target):04X}',
				f"\t{'adc' if op == '+=' else 'sbc'} #$01", f'\tsta ${self.address(target):04X}')
			return
		if type_name == 'bcd24':
			self.bcd_compound(node)
			return
		if type_name not in ('u8', 's8', 'p8', 'c8', 'b8', 'f8', 'u16', 's16', 'p16'):
			self.fail(target, f'compound assignment to {type_name} is not supported')
		width = 2 if type_name in ('u16', 's16', 'p16') else 1
		a, b, result, flags = self.arithmetic, self.arithmetic + 4, self.arithmetic + 8, self.arithmetic + 12
		indexed = target['kind'] == 'index'
		if indexed:
			self.index_pointer(target, writing=True)
			self.save_index_pointer()
			address = a
		else: address = self.byte_target_address(target)
		# Preserve the original target on the stack while the right side is evaluated.
		for i in range(width):
			if indexed: self.emit(f'\tldy #${i:02X}', f'\tlda (${self.scratch:02X}),y', '\tpha')
			else: self.emit(f'\tlda ${address + i:04X}', '\tpha')
		if width == 2:
			self.load_word(value, type_name)
			self.emit('\tpha', '\ttxa', '\tpha')
		else:
			self.arithmetic_load(value, 0, type_name)
			self.emit('\tpha')
		for i in reversed(range(width)): self.emit('\tpla', f'\tsta ${b + i:04X}')
		for i in reversed(range(width)): self.emit('\tpla', f'\tsta ${a + i:04X}')
		self.arithmetic_op(op, type_name, address, node)
		if indexed:
			self.restore_index_pointer()
			for i in range(width):
				self.emit(f'\tlda ${a + i:04X}', f'\tldy #${i:02X}', f'\tsta (${self.scratch:02X}),y')

	def arithmetic_op(self, op, type_name, address, node):
		width = 2 if type_name in ('u16', 's16', 'p16') else 1
		a, b, result, flags = self.arithmetic, self.arithmetic + 4, self.arithmetic + 8, self.arithmetic + 12
		# Fixed-point identities use the encoded scale, not integer literal bits.
		if type_name in ('p8', 'p16') and op in ('*=', '/=', '%='):
			right = node.get('right') if node.get('kind') == 'binary' else node.get('value')
			left = node.get('left') if node.get('kind') == 'binary' else None
			def fixed_factor(value):
				if not isinstance(value, dict): return None
				factor = self.fixed_literal(value, type_name)
				if value.get('kind') == 'name':
					decl = self.symbols.get(value.get('symbol'), {})
					if decl.get('constant') and canonical(decl.get('type', '')) == type_name:
						factor = self.scalar_constant(decl, value)
				return factor
			factor = fixed_factor(right)
			swap = False
			if op == '*=' and factor not in (0, 16 if type_name == 'p8' else 256):
				factor, swap = fixed_factor(left), True
			if factor == 0 or op in ('*=', '/=') and factor == (16 if type_name == 'p8' else 256):
				if swap:
					for i in range(width): self.emit(f'\tlda ${b + i:04X}', f'\tsta ${a + i:04X}')
				if factor == 0: self.emit('\tlda #$00')
				for i in range(width):
					if factor != 0: self.emit(f'\tlda ${a + i:04X}')
					self.emit(f'\tsta ${address + i:04X}')
				return
		if (self.optimize_assembly_output
			and type_name in ('u8', 's8', 'p8', 'c8', 'b8', 'f8', 'u16', 's16', 'p16')
			and op in ('+=', '-=')):
			self.emit('\tclc' if op == '+=' else '\tsec')
			for i in range(width):
				self.emit(f'\tlda ${a + i:04X}', f"\t{'adc' if op == '+=' else 'sbc'} ${b + i:04X}",
					f'\tsta ${address + i:04X}')
			return
		if type_name not in ('p8', 'p16') and op in ('*=', '/=', '%='):
			right = node.get('right') if node.get('kind') == 'binary' else node.get('value')
			left = node.get('left') if node.get('kind') == 'binary' else None
			def literal(value):
				if not isinstance(value, dict): return None
				if value.get('kind') == 'name':
					decl = self.symbols.get(value.get('symbol'), {})
					if not decl.get('constant') or canonical(decl.get('type', '')) not in ('u8', 'u16', 's8', 's16'): return None
					number = self.scalar_constant(decl, value)
				elif value.get('kind') == 'literal' and value.get('type') in ('integer', 'hex_integer', 'binary_integer'):
					number = value.get('value')
				else: return None
				return number if isinstance(number, int) and 0 <= number < (1 << (8 * width)) else None
			factor = literal(right)
			swap = False
			if factor is None and op == '*=':
				factor, swap = literal(left), True
			unsigned = type_name not in ('s8', 's16')
			power = factor is not None and factor > 0 and factor & (factor - 1) == 0
			signed_shift = not unsigned and op == '/=' and power and factor < (1 << (8 * width - 1))
			if factor is not None and (op == '*=' and (factor == 0 or power or factor in (3, 5, 10)) or
					op in ('/=', '%=') and factor == 0 or signed_shift or
					unsigned and op in ('/=', '%=') and (factor in (3, 5, 10) or power)):
				if swap:
					for i in range(width): self.emit(f'\tlda ${b + i:04X}', f'\tsta ${a + i:04X}')
				if factor == 0:
					self.emit('\tlda #$00')
					for i in range(width): self.emit(f'\tsta ${address + i:04X}')
					return
				if op in ('/=', '%=') and factor in (3, 5, 10):
					loop, skip = self.label('div_small_loop'), self.label('div_small_skip')
					self.emit('\tlda #$00', f'\tsta ${result:04X}', f'\tldx #${width * 8:02X}', loop + ':', f'\tasl ${a:04X}')
					if width == 2: self.emit(f'\trol ${a + 1:04X}')
					self.emit(f'\trol ${result:04X}', f'\tlda ${result:04X}', f'\tcmp #${factor:02X}', f'\tbcc {skip}',
						f'\tsbc #${factor:02X}', f'\tsta ${result:04X}', f'\tinc ${a:04X}', skip + ':', '\tdex', f'\tbne {loop}')
					if op == '%=':
						self.emit(f'\tlda ${result:04X}', f'\tsta ${a:04X}')
						if width == 2: self.emit('\tlda #$00', f'\tsta ${a + 1:04X}')
				elif op == '%=':
					mask = factor - 1
					for i in range(width): self.emit(f'\tlda ${a + i:04X}', f'\tand #${(mask >> (8 * i)) & 255:02X}', f'\tsta ${a + i:04X}')
				elif op == '*=' and factor in (3, 5, 10):
					for i in range(width): self.emit(f'\tlda ${a + i:04X}', f'\tsta ${result + i:04X}')
					for bit in bin(factor)[3:]:
						self.emit(f'\tasl ${a:04X}')
						if width == 2: self.emit(f'\trol ${a + 1:04X}')
						if bit == '1':
							self.emit('\tclc')
							for i in range(width): self.emit(f'\tlda ${a + i:04X}', f'\tadc ${result + i:04X}', f'\tsta ${a + i:04X}')
				else:
					for _ in range(factor.bit_length() - 1):
						if op == '*=':
							self.emit(f'\tasl ${a:04X}')
							if width == 2: self.emit(f'\trol ${a + 1:04X}')
						else:
							if signed_shift: self.emit(f'\tlda ${a + width - 1:04X}', '\tcmp #$80', f'\tror ${a + width - 1:04X}')
							else: self.emit(f'\tlsr ${a + width - 1:04X}')
							if width == 2: self.emit(f'\tror ${a:04X}')
				for i in range(width):
					if a + i != address + i: self.emit(f'\tlda ${a + i:04X}', f'\tsta ${address + i:04X}')
				return
		self.emit('\tlda #$00')
		for i in range(width, 4): self.emit(f'\tsta ${a + i:04X}', f'\tsta ${b + i:04X}')
		if op in ('+=', '-='):
			self.emit('\tclc' if op == '+=' else '\tsec')
			for i in range(width):
				self.emit(f'\tlda ${a + i:04X}', f"\t{'adc' if op == '+=' else 'sbc'} ${b + i:04X}", f'\tsta ${address + i:04X}')
			return
		if op in ('&=', '|='):
			instruction = 'and' if op == '&=' else 'ora'
			for i in range(width):
				self.emit(f'\tlda ${a + i:04X}', f'\t{instruction} ${b + i:04X}',
					f'\tsta ${address + i:04X}')
			return
		if op in ('<<=', '>>='):
			loop, done = self.label('shift_loop'), self.label('shift_done')
			self.emit(f'\tldx ${b:04X}', f'\tbeq {done}', loop + ':')
			if op == '<<=':
				self.emit(f'\tasl ${a:04X}')
				if width == 2: self.emit(f'\trol ${a + 1:04X}')
			else:
				self.emit(f'\tlsr ${a + width - 1:04X}')
				if width == 2: self.emit(f'\tror ${a:04X}')
			self.emit('\tdex', f'\tbne {loop}', done + ':')
			for i in range(width):
				self.emit(f'\tlda ${a + i:04X}', f'\tsta ${address + i:04X}')
			return
		if op == '*=':
			right = node.get('right') if node.get('kind') == 'binary' else node.get('value')
			byte_multiplier = (self.optimize_assembly_output and type_name == 'u16' and
				isinstance(right, dict) and right.get('kind') == 'conversion' and
				canonical(right.get('target_type', '')) == 'u16' and
				right.get('value', {}).get('inferred_type') == 'u8')
			self.emit('\tlda #$00')
			for i in range(4): self.emit(f'\tsta ${result + i:04X}')
			loop, skip, end = self.label('mul_loop'), self.label('mul_skip'), self.label('mul_end')
			self.emit('\tldx #$08' if byte_multiplier else '\tldx #$10', loop + ':', f'\tlda ${b:04X}', '\tand #$01', f'\tbeq {skip}', '\tclc')
			for i in range(4): self.emit(f'\tlda ${result + i:04X}', f'\tadc ${a + i:04X}', f'\tsta ${result + i:04X}')
			self.emit(skip + ':', f'\tasl ${a:04X}')
			for i in range(1, 4): self.emit(f'\trol ${a + i:04X}')
			# For a zero-extended byte the high multiplier stays zero, so
			# clearing carry has the same effect before rotating the low byte.
			self.emit('\tclc' if byte_multiplier else f'\tlsr ${b + 1:04X}',
				f'\tror ${b:04X}', '\tdex', f'\tbeq {end}', f'\tjmp {loop}', end + ':')
			if byte_multiplier:
				# The upper multiplier byte is zero. Reproduce the eight remaining
				# multiplicand shifts in one byte move, including scratch residue.
				for i in range(3, 0, -1): self.emit(f'\tlda ${a + i - 1:04X}', f'\tsta ${a + i:04X}')
				self.emit('\tlda #$00', f'\tsta ${a:04X}', '\tclc')
			fraction = 4 if type_name == 'p8' else 8 if type_name == 'p16' else 0
			for _ in range(fraction):
				self.emit(f'\tlsr ${result + 3:04X}', f'\tror ${result + 2:04X}', f'\tror ${result + 1:04X}', f'\tror ${result:04X}')
			for i in range(width): self.emit(f'\tlda ${result + i:04X}', f'\tsta ${address + i:04X}')
			return
		if op not in ('/=', '%='): self.fail(node, f'unsupported compound assignment {op}')
		zero, finish = self.label('div_zero'), self.label('div_finish')
		self.emit(f'\tlda ${b:04X}', f'\tora ${b + 1:04X}', f'\tbne {zero}_nonzero', f'\tjmp {zero}', zero + '_nonzero:')
		self.emit('\tlda #$00', f'\tsta ${flags:04X}')
		if type_name in ('s8', 's16'):
			if width == 1:
				for word in (a, b):
					positive = self.label('sign_extend_done')
					self.emit(f'\tlda ${word:04X}', f'\tbpl {positive}', '\tlda #$FF', f'\tsta ${word + 1:04X}', positive + ':')
			positive_a, positive_b = self.label('div_positive_a'), self.label('div_positive_b')
			self.emit(f'\tlda ${a + 1:04X}', f'\tbpl {positive_a}', '\tlda #$03', f'\tsta ${flags:04X}')
			self.negate_word(a)
			self.emit(positive_a + ':', f'\tlda ${b + 1:04X}', f'\tbpl {positive_b}',
				f'\tlda ${flags:04X}', '\teor #$01', f'\tsta ${flags:04X}')
			self.negate_word(b)
			self.emit(positive_b + ':')
		fraction = 4 if type_name == 'p8' and op == '/=' else 8 if type_name == 'p16' and op == '/=' else 0
		for _ in range(fraction):
			self.emit(f'\tasl ${a:04X}', f'\trol ${a + 1:04X}', f'\trol ${a + 2:04X}', f'\trol ${a + 3:04X}')
		self.emit('\tlda #$00')
		for i in range(4): self.emit(f'\tsta ${result + i:04X}')
		loop, subtract, skip, divided = (self.label('div_loop'), self.label('div_subtract'),
			self.label('div_skip'), self.label('div_done'))
		self.emit('\tldx #$20', loop + ':', f'\tasl ${a:04X}')
		for i in range(1, 4): self.emit(f'\trol ${a + i:04X}')
		for i in range(4): self.emit(f'\trol ${result + i:04X}')
		for i in reversed(range(4)):
			self.emit(f'\tlda ${result + i:04X}', f'\tcmp ${b + i:04X}', f'\tbcc {skip}', f'\tbne {subtract}')
		self.emit(subtract + ':', '\tsec')
		for i in range(4): self.emit(f'\tlda ${result + i:04X}', f'\tsbc ${b + i:04X}', f'\tsta ${result + i:04X}')
		self.emit(f'\tinc ${a:04X}', skip + ':', '\tdex', f'\tbeq {divided}', f'\tjmp {loop}', divided + ':')
		answer = a if op == '/=' else result
		if type_name in ('s8', 's16'):
			if op == '/=':
				exact = self.label('div_floor_exact')
				self.emit(f'\tlda ${flags:04X}', '\tand #$01', f'\tbeq {exact}',
					f'\tlda ${result:04X}', f'\tora ${result + 1:04X}',
					f'\tora ${result + 2:04X}', f'\tora ${result + 3:04X}', f'\tbeq {exact}',
					f'\tinc ${a:04X}', f'\tbne {exact}', f'\tinc ${a + 1:04X}', exact + ':')
			positive = self.label('div_positive_result')
			self.emit(f'\tlda ${flags:04X}', f"\tand #${1 if op == '/=' else 2:02X}", f'\tbeq {positive}')
			self.negate_word(answer)
			self.emit(positive + ':')
		for i in range(width): self.emit(f'\tlda ${answer + i:04X}', f'\tsta ${address + i:04X}')
		self.emit(f'\tjmp {finish}', zero + ':', '\tlda #$00')
		for i in range(width): self.emit(f'\tsta ${address + i:04X}')
		self.emit(finish + ':')

	def for_loop(self, node):
		iterator = self.addresses[node['iterator_symbol']]
		state = self.loop_state[node['iterator_symbol']]
		iterable = node['iterable']
		start, body, end = self.label('for_start'), self.label('for_body'), self.label('for_end')
		if iterable['kind'] == 'range':
			first, limit = iterable['start'], iterable['end']
			if node.get('iterator_type') == 'bcd24':
				self.bcd_load_registers(first)
				self.emit(f'\tsta ${iterator:04X}', f'\tstx ${iterator + 1:04X}', f'\tsty ${iterator + 2:04X}')
				self.bcd_load_registers(limit)
				self.emit(f'\tsta ${state:04X}', f'\tstx ${state + 1:04X}', f'\tsty ${state + 2:04X}')
				for address in (iterator, state):
					normal, normalized = self.label('range_bcd_normal'), self.label('range_bcd_normalized')
					self.emit(f'\tlda ${address:04X}', '\tcmp #$FF', f'\tbne {normal}',
						f'\tlda ${address + 1:04X}', f'\tsta ${address:04X}', f'\tlda ${address + 2:04X}',
						f'\tsta ${address + 1:04X}', '\tlda #$00', f'\tsta ${address + 2:04X}',
						normal + ':', normalized + ':')
				limit_symbol = f'loop_limit_{node["iterator_symbol"]}'
				self.addresses[limit_symbol] = state
				self.symbols[limit_symbol] = {'kind': 'declaration', 'name': 'loop_limit',
					'symbol': limit_symbol, 'type': 'bcd24', 'constant': False}
				iterator_expr = {'kind': 'name', 'symbol': node['iterator_symbol'], 'inferred_type': 'bcd24'}
				limit_expr = {'kind': 'name', 'symbol': limit_symbol, 'inferred_type': 'bcd24'}
				self.emit(start + ':')
				self.bcd_comparison({'left': iterator_expr, 'right': limit_expr, 'operator': '<'}, (body, end))
				self.emit(body + ':')
			else:
				for bound, is_limit in ((first, False), (limit, True)):
					bound_type = bound.get('inferred_type')
					if bound['kind'] == 'unary' and bound['operator'] == '-' and bound['operand']['kind'] == 'literal':
						self.fail(bound, 'range bound is outside the supported u8 range')
					if bound_type == 'integer' and bound['kind'] == 'literal':
						if not 0 <= bound['value'] <= (256 if is_limit else 255):
							self.fail(bound, 'range bound is outside the supported u8 range')
					elif bound_type not in ('integer', 'u8', 'b8', 'c8', 'f8') or self.requires_word(bound):
						self.fail(bound, 'range bound must be an 8-bit value or the literal 256 as an exclusive end')
				self.load(first)
				self.emit('\tpha')
				is_256 = limit['kind'] == 'literal' and limit.get('value') == 256
				if is_256: self.emit('\tlda #$00')
				else: self.load(limit)
				self.emit(f'\tsta ${state:04X}', f'\tlda #${int(is_256):02X}', f'\tsta ${state + 1:04X}',
					'\tpla', f'\tsta ${iterator:04X}', start + ':', f'\tlda ${state + 1:04X}',
					f'\tbne {body}', f'\tlda ${iterator:04X}', f'\tcmp ${state:04X}',
					f'\tbcc {body}', f'\tjmp {end}', body + ':')
		else:
			if iterable['kind'] == 'list':
				data = [len(iterable['items'])]
				if data[0] > 255: self.fail(iterable, 'loop list exceeds 255 elements')
				for item in iterable['items']:
					if item['kind'] != 'literal': self.fail(item, 'loop list elements must be byte literals')
					value = self.literal(item)
					if not 0 <= value <= 255: self.fail(item, 'loop list element does not fit in a byte')
					data.append(value)
				label = self.label('for_list')
				self.data.extend([label + ':', '\t.byte ' + ', '.join(f'${v:02X}' for v in data)])
				self.emit(f'\tlda #<{label}', '\tpha', f'\tlda #>{label}')
			else:
				if iterable.get('inferred_type') not in ('arr', 'str'):
					self.fail(iterable, 'for loop requires a range, array, string, or literal list')
				self.load_address(iterable, 0)
				self.emit('\tpha')
				self.load_address(iterable, 1)
			size = SIZES.get(node.get('iterator_type', 'u8'))
			if size is None: self.fail(iterable, 'unsupported collection element type')
			self.emit(f'\tsta ${state + 1:04X}', '\tpla', f'\tsta ${state:04X}',
				f'\tsta ${self.scratch:02X}', f'\tlda ${state + 1:04X}', f'\tsta ${self.scratch + 1:02X}',
				'\tldy #$00', f'\tlda (${self.scratch:02X}),y', f'\tsta ${state + 2:04X}',
				'\tclc', f'\tlda ${state:04X}', '\tadc #$01', f'\tsta ${state:04X}',
				f'\tlda ${state + 1:04X}', '\tadc #$00', f'\tsta ${state + 1:04X}',
				'\tlda #$00', f'\tsta ${state + 3:04X}', start + ':', f'\tlda ${state + 3:04X}',
				f'\tcmp ${state + 2:04X}', f'\tbcc {body}', f'\tjmp {end}', body + ':',
				f'\tlda ${state:04X}', f'\tsta ${self.scratch:02X}', f'\tlda ${state + 1:04X}',
				f'\tsta ${self.scratch + 1:02X}')
			for byte in range(size):
				self.emit(f'\tldy #${byte:02X}', f'\tlda (${self.scratch:02X}),y', f'\tsta ${iterator + byte:04X}')
			self.emit('\tclc', f'\tlda ${state:04X}', f'\tadc #${size:02X}', f'\tsta ${state:04X}',
				f'\tlda ${state + 1:04X}', '\tadc #$00', f'\tsta ${state + 1:04X}', f'\tinc ${state + 3:04X}')
		for child in node['body']: self.statement(child)
		if iterable['kind'] == 'range':
			if node.get('iterator_type') == 'bcd24':
				normal, normalized = self.label('range_bcd_counter_normal'), self.label('range_bcd_counter_normalized')
				self.emit(f'\tlda ${iterator:04X}', '\tcmp #$FF', f'\tbne {normal}',
					f'\tlda ${iterator + 1:04X}', f'\tsta ${iterator:04X}', f'\tlda ${iterator + 2:04X}',
					f'\tsta ${iterator + 1:04X}', '\tlda #$00', f'\tsta ${iterator + 2:04X}',
					normal + ':', normalized + ':')
				self.emit('\tsed', '\tclc')
				for byte in range(3): self.emit(f'\tlda ${iterator + byte:04X}', f'\tadc #${1 if byte == 0 else 0:02X}', f'\tsta ${iterator + byte:04X}')
				self.emit('\tcld', '\tbcc :+', f'\tjmp {end}', ':')
			else:
				self.emit(f'\tinc ${iterator:04X}', f'\tbne {start}_continue', f'\tjmp {end}', start + '_continue:')
		self.emit(f'\tjmp {start}', end + ':')

	def statement(self, node):
		kind = node['kind']
		if kind == 'declaration':
			if node['constant'] or node['value'] is None: return
			decl_type = canonical(node['type'])
			value = node['value']
			if decl_type == 'bcd24':
				if value['kind'] == 'list':
					for offset, item in enumerate(self.bcd_bytes(value)):
						self.emit(f'\tlda #${item:02X}', f'\tsta ${self.address(node) + offset:04X}')
				else: self.bcd_copy(node, value)
			elif decl_type == 'f8' and value['kind'] == 'list':
				fields = value['items']
				has_handler = any(n.get('kind') == 'function' and n.get('interrupt') for n in self.tree['body'])
				if fields and not has_handler and all(field['value']['kind'] == 'literal' for field in fields):
					initial = sum((1 << bit) for bit, field in enumerate(fields) if self.literal(field['value']) != 0)
					last = initial if self.literal(fields[-1]['value']) != 0 else 0
					self.emit(f'\tlda #${initial:02X}', f'\tsta ${self.address(node):04X}')
					if last != initial: self.emit(f'\tlda #${last:02X}')
					self.emit('\tcmp #$00')
					return
				self.emit('\tlda #$00', f'\tsta ${self.address(node):04X}')
				for bit, field in enumerate(value['items']):
					if field['value'].get('kind') == 'literal':
						if self.literal(field['value']) != 0:
							self.emit(f'\tlda ${self.address(node):04X}',
								f'\tora #${1 << bit:02X}',
								f'\tsta ${self.address(node):04X}')
						continue
					predicate = field['value'].get('inferred_type') in ('b1', 'b8')
					if predicate:
						set_bit, next_bit = self.label('bit_init_set'), self.label('bit_init_next')
						self.condition_branch(field['value'], set_bit, next_bit,
							preserve_result=False)
						self.emit(set_bit + ':', f'\tlda ${self.address(node):04X}',
							f'\tora #${1 << bit:02X}', f'\tsta ${self.address(node):04X}',
							next_bit + ':')
						continue
					skip = self.label('bit_init_skip')
					self.arithmetic_load(field['value'], 0, 'b1')
					self.emit('\tcmp #$00', f'\tbeq {skip}', f'\tlda ${self.address(node):04X}',
						f'\tora #${1 << bit:02X}', f'\tsta ${self.address(node):04X}', skip + ':')
			elif decl_type in ('str', 'arr') and (value['kind'] == 'name' or value.get('collection_conversion')):
				self.copy_collection(node, value)
			elif decl_type == 'str' and value['kind'] == 'literal' and value['type'] == 'string':
				data = [len(value['value'])] + [self.char(c, value) for c in value['value']]
				for offset, item in enumerate(data):
					self.emit(f'\tlda #${item:02X}', f'\tsta ${self.address(node) + offset:04X}')
			elif decl_type == 'bitmap':
				if value['kind'] == 'bitmap':
					for offset, item in enumerate(self.graphic_bytes(value, node, 'bitmap')):
						self.emit(f'\tlda #${item:02X}', f'\tsta ${self.address(node) + offset:04X}')
				else:
					for offset, item in enumerate(self.bitmap_shape(node)):
						self.emit(f'\tlda #${item:02X}', f'\tsta ${self.address(node) + offset:04X}')
					self.copy_bitmap(value, node)
			elif decl_type in ('tile', 'glyph', 'sprite'):
				if value['kind'] == decl_type:
					data = self.graphic_bytes(value, node, decl_type)
					if node['symbol'] in self.writable_bank_sprites:
						bank = GraphicsBank()
						bank.add('sprite', data)
						data = bank.planes[0] + bank.planes[1]
					for offset, item in enumerate(data):
						address = self.sprite_bank_address(node['symbol'], offset) if node['symbol'] in self.multi_bank_indices else self.address(node) + offset
						self.emit(f'\tlda #${item:02X}', f'\tsta ${address:04X}')
				elif node['symbol'] in self.writable_bank_sprites:
					self.copy_sprite_to_bank(value, self.address(node), node['symbol'])
				else: self.copy_graphic(value, self.address(node), decl_type)
			elif decl_type == 'arr' and value['kind'] == 'list' and canonical(node['element_type']) in ('u8', 's8', 'c8', 'b8', 'p8', 'f8', 'u16', 's16', 'p16', 'bcd24', 'tile', 'glyph', 'sprite'):
				element_type = canonical(node['element_type'])
				size = SIZES[element_type]
				self.emit(f'\tlda #${len(value["items"]):02X}', f'\tsta ${self.address(node):04X}')
				for i, item in enumerate(value['items']):
					if element_type in ('tile', 'glyph', 'sprite'):
						address = self.address(node) + 1 + i * size
						if item['kind'] == element_type:
							for offset, byte in enumerate(self.graphic_bytes(item, item, element_type)):
								self.emit(f'\tlda #${byte:02X}', f'\tsta ${address + offset:04X}')
						else: self.copy_graphic(item, address, element_type)
						continue
					if element_type == 'bcd24':
						address = self.address(node) + 1 + i * size
						self.bcd_load_registers(item)
						self.emit(f'\tsta ${address:04X}', f'\tstx ${address + 1:04X}', f'\tsty ${address + 2:04X}')
						continue
					if size == 2:
						self.load_word(item, element_type)
						self.emit(f'\tsta ${self.address(node) + 1 + i * size:04X}',
							f'\tstx ${self.address(node) + 2 + i * size:04X}')
						continue
					for byte in range(size):
						self.arithmetic_load(item, byte, element_type)
						self.emit(f'\tsta ${self.address(node) + 1 + i * size + byte:04X}')
			elif decl_type in ('u8', 's8', 'c8', 'b8', 'p8', 'f8'):
				self.arithmetic_load(value, 0, decl_type)
				self.emit(f'\tsta ${self.address(node):04X}')
			elif decl_type in ('u16', 's16', 'p16'):
				self.load_word(value, decl_type)
				self.emit(f'\tsta ${self.address(node):04X}', f'\tstx ${self.address(node) + 1:04X}')
			else: self.fail(node, f'initialization of {decl_type} is not supported yet')
		elif kind == 'assignment':
			if node['operator'] != '=':
				self.compound(node)
			else:
				target_type = node['target'].get('inferred_type')
				if target_type == 'bcd24':
					if node['target']['kind'] == 'index': self.bcd_index_write(node['target'], node['value'], '=')
					else: self.bcd_copy(node['target'], node['value'])
				elif target_type == 'bitmap':
					self.copy_bitmap(node['value'], node['target'])
				elif target_type in ('arr', 'str'):
					self.copy_collection(node['target'], node['value'])
				elif target_type in ('tile', 'glyph', 'sprite'):
					target = node['target']
					if (target_type == 'sprite' and target.get('symbol') in self.bank_parameter_slots
							and self.symbols[target['symbol']].get('reference')):
						if self.writable_bank_sprite is None:
							self.fail(target, 'banked sprite assignment requires a writable sprite')
						if node['value'].get('kind') != 'name' or node['value'].get('symbol') != target['symbol']:
							self.copy_sprite_to_bank_reference(node['value'], target)
						return
					if target.get('symbol') in self.writable_bank_sprites:
						if node['value'].get('kind') != 'name' or node['value'].get('symbol') != target['symbol']:
							self.copy_sprite_to_bank(node['value'], self.address(target), target['symbol'])
						return
					if target['kind'] == 'index' and target['base'].get('inferred_type') == 'arr':
						self.copy_graphic_to_index(node['value'], target, target_type)
						return
					if target['kind'] == 'name' and self.symbols[target['symbol']].get('reference'):
						self.copy_graphic_to_reference(node['value'], target, target_type)
						return
					if target['kind'] == 'name': address = self.address(target)
					else: self.fail(target, f'{target_type} assignment requires a named value')
					self.copy_graphic(node['value'], address, target_type)
				elif node['target']['kind'] == 'index' and node['target']['base'].get('inferred_type') == 'f8':
					self.store_bit(node['target'], node['value'])
				elif node['target']['kind'] == 'index':
					self.index_pointer(node['target'], writing=True)
					self.save_index_pointer()
					width = SIZES.get(target_type, 1)
					if width == 2:
						self.load_word(node['value'], target_type)
						self.emit(f'\tstx ${self.index_scratch + 1:04X}')
					else: self.arithmetic_load(node['value'], 0, target_type)
					self.emit(f'\tsta ${self.index_scratch:04X}')
					self.restore_index_pointer()
					for i in range(width):
						self.emit(f'\tlda ${self.index_scratch + i:04X}', f'\tldy #${i:02X}', f'\tsta (${self.scratch:02X}),y')
				elif target_type in ('u16', 's16', 'p16'):
					address = self.byte_target_address(node['target'])
					self.load_word(node['value'], target_type)
					self.emit(f'\tsta ${address:04X}', f'\tstx ${address + 1:04X}')
				else:
					self.arithmetic_load(node['value'], 0, target_type)
					self.store(node['target'])
		elif kind == 'discard':
			if node['type'] in ('u16', 's16', 'p16'): self.load_word(node['value'], node['type'])
			else: self.arithmetic_load(node['value'], 0, node['type'])
		elif kind == 'update':
			self.compound({'target': node['target'], 'operator': '+=' if node['operator'] == '++' else '-=',
				'value': {'kind': 'literal', 'type': 'integer', 'value': 1, 'inferred_type': 'integer', 'raw_unit': True},
				'location': node['location']})
		elif kind == 'for': self.for_loop(node)
		elif kind == 'expression_statement': self.call(node['expression'])
		elif kind == 'asm':
			start = len(self.lines)
			self.assembly(node)
			self.opaque_lines.update(range(start, len(self.lines)))
		elif kind == 'return':
			if self.return_label is None: self.fail(node, 'return outside function')
			if self.return_type not in ('void', 'u8', 's8', 'p8', 'c8', 'b8', 'f8', 'u16', 's16', 'p16', 'bcd24', 'tile', 'glyph', 'sprite'):
				self.fail(node, 'only scalar return values are supported yet')
			if node['value'] is not None:
				if self.return_type in ('tile', 'glyph', 'sprite'): self.load_address_word(node['value'])
				elif self.return_type in ('u16', 's16', 'p16'): self.load_word(node['value'], self.return_type)
				elif self.return_type == 'bcd24': self.bcd_load_registers(node['value'])
				else: self.arithmetic_load(node['value'], 0, self.return_type)
			self.emit(f'\tjmp {self.return_label}')
		elif kind == 'if':
			end = self.label('if_end')
			for branch_index, branch in enumerate(node['branches']):
				next_label, body_label = self.label('if_next'), self.label('if_body')
				preserve_true = bool(branch['body'] and branch['body'][0].get('kind') == 'asm')
				last_branch = branch_index == len(node['branches']) - 1
				if last_branch:
					else_body = node.get('else')
					preserve_false = else_body is None or bool(
						else_body and else_body[0].get('kind') == 'asm')
				else:
					preserve_false = False
				self.condition_branch(branch['condition'], body_label, next_label,
					(preserve_true, preserve_false))
				self.emit(body_label + ':')
				for child in branch['body']: self.statement(child)
				self.emit(f'\tjmp {end}', next_label + ':')
			if node['else'] is not None:
				for child in node['else']: self.statement(child)
			self.emit(end + ':')
		elif kind == 'while':
			start, body, end = self.label('while_start'), self.label('while_body'), self.label('while_end')
			self.emit(start + ':')
			preserve_true = bool(node['body'] and node['body'][0].get('kind') == 'asm')
			self.condition_branch(node['condition'], body, end, (preserve_true, True))
			self.emit(body + ':')
			for child in node['body']: self.statement(child)
			self.emit(f'\tjmp {start}', end + ':')
		else: self.fail(node, f'{kind} statements are not supported yet')

	def interrupt_workspace(self, handler, ranges, workspace):
		"""Find reusable RAM written by a handler and its generated callees.

		Unknown code and indirect or indexed RAM writes can reach arbitrary workspace,
		so retain the complete snapshot when their targets cannot be established.
		"""
		writes = set()
		pending = [handler['symbol']]
		visited = set()
		memory_writes = {'sta', 'stx', 'sty', 'inc', 'dec', 'asl', 'lsr', 'rol', 'ror'}
		while pending:
			symbol = pending.pop()
			if symbol in visited: continue
			visited.add(symbol)
			start, end = ranges[symbol]
			labels = {match.group(1).lower() for line in self.lines[start:end]
				if (match := re.match(r'^\s*([\w@.]+):', line))}
			for line in self.lines[start:end]:
				code = line.split(';', 1)[0].strip()
				code = re.sub(r'^[\w@.]+:\s*', '', code)
				if not code: continue
				match = re.fullmatch(r'([A-Za-z]{3})(?:\s+(.+?))?', code)
				if not match: return sorted(workspace)
				op, operand = match.group(1).lower(), (match.group(2) or '').lower().replace(' ', '')
				if op not in INLINE_OPS: return sorted(workspace)
				if op == 'jsr':
					if not operand.startswith('wl_fn_') or operand[6:] not in ranges: return sorted(workspace)
					pending.append(operand[6:])
				elif op in ('jmp', 'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs') and operand not in labels:
					return sorted(workspace)
				elif op in ('rti', 'brk', 'txs'):
					return sorted(workspace)
				elif op in memory_writes and operand != 'a':
					address = re.fullmatch(r'(\$[0-9a-f]+|[0-9]+)(?:,([xy]))?', operand)
					if not address: return sorted(workspace)
					value = int(address.group(1)[1:], 16) if operand.startswith('$') else int(address.group(1))
					if address.group(2):
						# Indexed I/O or ROM writes cannot wrap into work RAM.
						if value < 0x2000 or value > 0xff00: return sorted(workspace)
					elif value < 0x2000:
						physical = value & 0x3ff
						if physical in workspace: writes.add(physical)
		return sorted(writes)

	def infer_early_bitmap_headers(self, functions):
		"""Find safe header reads in the first two straight-line statements.

		Only a single direct call with a literal constant bitmap is considered.
		Unknown assembly and custom interrupts make parameter storage observable.
		"""
		if any(function.get('interrupt') for function in functions): return {}
		def walk(value):
			if isinstance(value, dict):
				yield value
				for child in value.values(): yield from walk(child)
			elif isinstance(value, list):
				for child in value: yield from walk(child)
		nodes = list(walk(self.tree))
		blocks = [node for node in nodes if node.get('kind') == 'asm']
		if any(unknown_assembly(block['body']) or re.search(r'\bwl_fn_', block['body'], re.I) for block in blocks): return {}
		calls = [node for node in nodes if node.get('kind') == 'call']
		callee_nodes = {id(call['callee']) for call in calls}
		function_symbols = {function['symbol'] for function in functions}
		exposed = {node.get('symbol') for node in nodes if node.get('kind') == 'name'
			and node.get('symbol') in function_symbols and id(node) not in callee_nodes}
		result = {}
		for function in functions:
			if function['symbol'] in exposed: continue
			name = re.compile(r'(?<![\w$])' + re.escape(function['name']) + r'(?!\w)', re.I)
			if any(name.search(line.split(';', 1)[0]) for block in blocks for line in block['body'].splitlines()): continue
			sites = [call for call in calls if call['callee'].get('symbol') == function['symbol']]
			if len(sites) != 1: continue
			body = function['body']
			if len(body) < 2 or body[0].get('kind') != 'declaration' or body[1].get('kind') != 'assignment': continue
			if body[1].get('target', {}).get('kind') != 'name' or body[1]['target'].get('symbol') != body[0].get('symbol'): continue
			values = (body[0].get('value'), body[1].get('value'))
			if any(node.get('kind') in ('call', 'asm', 'update') for value in values for node in walk(value)): continue
			for parameter, argument in zip(function['parameters'], sites[0]['arguments']):
				if canonical(parameter['type']) != 'bitmap' or argument.get('kind') != 'name': continue
				decl = self.symbols.get(argument.get('symbol'), {})
				literal = decl.get('value') or {}
				if not decl.get('constant') or literal.get('kind') != 'bitmap': continue
				for value in values:
					for node in walk(value):
						if (node.get('kind') == 'index' and node.get('access') in ('width', 'height') and
							node.get('base', {}).get('kind') == 'name' and node['base'].get('symbol') == parameter['symbol']):
							result[id(node)] = literal[node['access']]
		return result

	def generate(self, optimize_assembly_output=True, reserve_full_font_space=False):
		self.optimize_assembly_output = optimize_assembly_output
		functions = [n for n in self.tree['body'] if n['kind'] == 'function']
		self.parameters = [p for f in functions for p in f['parameters']]
		self.early_bitmap_headers = self.infer_early_bitmap_headers(functions) if optimize_assembly_output else {}
		self.reserve_dynamic_graphics_arrays()
		self.emit('; Generated by WhizLang; requires a ca65 CODE segment.', '.setcpu "6502"', '.segment "CODE"', '.export wl_entry', 'wl_entry:', '\tcld')
		for node in self.tree['body']:
			if node['kind'] != 'function': self.statement(node)
		self.emit('\trts')
		ranges = {}
		for function in functions:
			start = len(self.lines)
			self.return_label = self.label('return')
			self.return_type = canonical(function['return_type'] or 'void')
			self.emit(f"wl_fn_{function['symbol']}:")
			for node in function['body']: self.statement(node)
			self.emit(self.return_label + ':', '\trts')
			ranges[function['symbol']] = (start, len(self.lines))
		# Interrupts may preempt any call, including another invocation of a helper.
		temps = {n['symbol'] for n in self.symbols.values() if n.get('kind') == 'declaration' and 'temp' in n.get('modifiers', [])}
		workspace = sorted({address for entry in self.allocator.entries
			if entry['category'] in ('internal', 'parameter', 'iterator') or entry['symbol'] in temps
			for address in range(entry['address'], entry['address'] + entry['size'])})
		for kind in ('irq', 'nmi'):
			handler = next((f for f in functions if f.get('interrupt') == kind), None)
			self.emit(f'.export wl_{kind}', f'wl_{kind}:')
			if handler:
				snapshot = self.interrupt_workspace(handler, ranges, set(workspace))
				if len(snapshot) > 240: self.fail(handler, 'interrupt workspace exceeds stack capacity')
				self.emit('\tphp', '\tpha', '\ttxa', '\tpha', '\ttya', '\tpha', '\tcld')
				for address in snapshot: self.emit(f'\tlda ${address:04X}', '\tpha')
				self.emit(f"\tjsr wl_fn_{handler['symbol']}")
				for address in reversed(snapshot): self.emit('\tpla', f'\tsta ${address:04X}')
				self.emit('\tpla', '\ttay', '\tpla', '\ttax', '\tpla', '\tplp')
			self.emit('\trts')
		self.lines.extend(self.data)
		self.emit_graphics_bank()
		if self.font_positions or reserve_full_font_space:
			self.emit('.segment "FONT"')
			cursor = FONT_START
			for address, decl in self.font_positions:
				if address > cursor: self.emit(f'\t.res ${address - cursor:04X}, $00')
				data = self.graphic_bytes(decl.get('value'), decl, 'glyph', {decl['symbol']})
				self.emit(self.constant_labels[decl['symbol']] + ':',
					'\t.byte ' + ', '.join(f'${byte:02X}' for byte in data))
				cursor = address + 8
			if reserve_full_font_space and cursor <= FONT_END:
				self.emit(f'\t.res ${FONT_END + 1 - cursor:04X}, $00')
		if optimize_assembly_output:
			candidates = [(f"wl_fn_{f['symbol']}", self.lines[ranges[f['symbol']][1] - 2][:-1])
				for f in functions if not f.get('interrupt')]
			lines, opaque = inline_single_call_functions(self.lines, self.opaque_lines, candidates)
			protected = {address for entry in self.allocator.entries if entry['category'] == 'internal'
				for address in range(entry['address'], entry['address'] + entry['size'])}
			lines, opaque = expand_overlong_branches(lines, opaque)
			lines = optimize_assembly(lines, opaque, protected)
		else: lines = self.lines
		return '\n'.join(lines) + '\n'


def generate(tree, optimize_assembly_output=True, reserve_full_font_space=False):
	return Generator(tree).generate(optimize_assembly_output, reserve_full_font_space)


def main():
	cli = argparse.ArgumentParser(description='Generate a ca65 module from WhizLang source.')
	cli.add_argument('source', type=Path)
	cli.add_argument('-o', '--output', type=Path)
	cli.add_argument('--no-assembly-optimization', action='store_true', help='disable generated assembly optimization')
	cli.add_argument('--reserve-full-font-space', action='store_true', help='reserve the entire F012 font address range')
	args = cli.parse_args()
	try:
		tree, warnings = analyze_tree(parse_file(args.source))
		assembly = generate(tree, optimize_assembly_output=not args.no_assembly_optimization,
			reserve_full_font_space=args.reserve_full_font_space)
		for warning in warnings: print(f'warning: {warning}', file=sys.stderr)
		if args.output: args.output.write_text(assembly, encoding='ascii')
		else: print(assembly, end='')
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__': main()
