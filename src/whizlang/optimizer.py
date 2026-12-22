# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Remove unreachable functions and unused storage from a resolved program."""

from copy import deepcopy
import re

try:
	from .semantic import canonical
except ImportError:
	from semantic import canonical


OPCODES = set('adc and asl bcc bcs beq bit bmi bne bpl brk bvc bvs clc cld cli clv cmp cpx cpy dec dex dey eor inc inx iny jmp jsr lda ldx ldy lsr nop ora pha php pla plp rol ror rti rts sbc sec sed sei sta stx sty tax tay tsx txs tya'.split())
BIOS = {f'${entry:04x}' for entry in range(0xF000, 0xF034, 3)}


def unknown_assembly(body):
	lines = [line.split(';', 1)[0] for line in body.splitlines()]
	labels = set()
	anonymous = []
	code_lines = []
	for line_number, line in enumerate(lines):
		position = 0
		while match := re.match(r'\s*(?:([.@A-Za-z_][\w.@]*)\s*:|(:))', line[position:]):
			if match.group(1) and match.group(1).lower() in OPCODES and line[position + match.end():].startswith(('+', '-')):
				break
			if match.group(1): labels.add(match.group(1).lower())
			else: anonymous.append((line_number, position + match.start(2)))
			position += match.end()
		code_lines.append((line_number, position, line[position:].strip().lower()))
	for line_number, position, code in code_lines:
		if not code: continue
		match = re.match(r'^(jsr|jmp|rts|rti|brk|bcc|bcs|beq|bmi|bne|bpl|bvc|bvs|bra)\b(?:\s+(.*))?$', code)
		if match:
			op, target = match.group(1), (match.group(2) or '').strip()
			if (op == 'jsr' and target in BIOS) or (op not in ('jsr', 'rts', 'rti', 'brk') and target in labels): continue
			if op not in ('jsr', 'rts', 'rti', 'brk') and re.fullmatch(r':(?:\++|-+)', target):
				forward = target[1] == '+'
				origin = (line_number, position)
				if sum(label > origin if forward else label < origin for label in anonymous) >= len(target) - 1: continue
			return True
		if code.split(None, 1)[0] not in OPCODES: return True
	return False


def optimize(tree):
	"""Return an independent, conservatively pruned copy of an analyzed tree."""
	tree = deepcopy(tree)
	functions, declarations, owners, roots = {}, {}, {}, {}
	global_names, function_names = {}, {}

	def collect(value, owner=None, root=None):
		if isinstance(value, dict):
			kind = value.get('kind')
			if kind == 'function':
				owner = value['symbol']
				functions[owner] = value
				function_names[owner] = {}
			elif kind == 'declaration' and value.get('symbol'):
				symbol = value['symbol']
				declarations[symbol] = value
				owners[symbol] = owner
				roots[symbol] = root or symbol
				if owner is None: global_names[value['name'].lower()] = symbol
				else: function_names[owner][value['name'].lower()] = symbol
				root = root or symbol
			elif kind == 'named_value' and value.get('symbol'):
				roots[value['symbol']] = root
			for child in value.values(): collect(child, owner, root)
		elif isinstance(value, list):
			for child in value: collect(child, owner, root)
	collect(tree)

	live_functions = {symbol for symbol, function in functions.items() if function.get('interrupt')}
	live_declarations = {symbol for symbol, declaration in declarations.items() if 'placement' in declaration}
	all_functions, all_declarations = set(functions), set(declarations)

	def has_effect(value):
		if isinstance(value, dict):
			return value.get('kind') == 'call' or any(has_effect(child) for child in value.values())
		if isinstance(value, list): return any(has_effect(child) for child in value)
		return False

	def scan(value, owner=None):
		if isinstance(value, dict):
			kind = value.get('kind')
			if kind == 'function': return
			if kind == 'declaration':
				symbol = value.get('symbol')
				if symbol not in live_declarations and not (not value.get('constant') and has_effect(value.get('value'))): return
			if kind == 'name':
				symbol = roots.get(value.get('symbol'), value.get('symbol'))
				if symbol in declarations: live_declarations.add(symbol)
			if kind == 'call':
				symbol = value['callee'].get('symbol')
				if symbol in functions: live_functions.add(symbol)
			if kind == 'asm':
				body = value['body']
				if unknown_assembly(body):
					live_functions.update(all_functions)
					live_declarations.update(all_declarations)
				names = value.get('bindings')
				if names is None:
					names = dict(global_names)
					if owner is not None: names.update(function_names[owner])
				for line in body.splitlines():
					code = line.split(';', 1)[0]
					for word in re.findall(r'(?<![\w$])[A-Za-z_][A-Za-z_0-9]*', code):
						if word.lower().startswith('wl_fn_'):
							live_functions.update(all_functions)
						symbol = names.get(word.lower())
						if symbol in roots: live_declarations.add(roots[symbol])
					# An indirect read or indexed numeric address can name arbitrary RAM.
					if re.search(r'\([^)]*\)\s*,\s*y|\([^)]*,\s*x\s*\)|,\s*[xy]\b|\$[0-9a-f]+\s*[+*/-]', code, re.IGNORECASE):
						live_declarations.update(all_declarations)
					for match in re.finditer(r'(?<![\w$])(?:\$[0-9a-f]+|%[01]+|\d+)', code, re.IGNORECASE):
						prefix = code[:match.start()].rstrip()
						if prefix.endswith(('#', '#<', '#>')): continue
						raw = match.group()
						address = int(raw[1:], 16 if raw[0] == '$' else 2) if raw[0] in '$%' else int(raw)
						if address < 0x2000 and ((address & 0x3ff) in (4, 5, 0x16, 0x17, 0x20) or 0xa9 <= (address & 0x3ff) <= 0xff or 0x200 <= (address & 0x3ff) <= 0x2ff or 0x3c8 <= (address & 0x3ff) <= 0x3ff):
							live_declarations.update(all_declarations)
			for child in value.values(): scan(child, owner)
		elif isinstance(value, list):
			for child in value: scan(child, owner)

	while True:
		before = (len(live_functions), len(live_declarations))
		for symbol in list(live_declarations):
			owner = owners.get(symbol)
			if owner is not None: live_functions.add(owner)
		scan([node for node in tree['body'] if node['kind'] != 'function'])
		for symbol in list(live_functions): scan(functions[symbol]['body'], symbol)
		if before == (len(live_functions), len(live_declarations)): break
	for symbol in live_functions:
		for param in functions[symbol]['parameters']:
			param['unused'] = param['symbol'] not in live_declarations

	def effects(value, type_name):
		if not value: return []
		if value['kind'] == 'list':
			result = []
			for item in value['items']:
				if item['kind'] == 'named_value': result.extend(effects(item['value'], 'b8'))
				else: result.extend(effects(item, type_name))
			return result
		if has_effect(value): return [{'kind': 'discard', 'value': value, 'type': type_name, 'location': value.get('location', {})}]
		return []

	def prune_block(body):
		result = []
		for node in body:
			kind = node['kind']
			if kind == 'function':
				if node['symbol'] not in live_functions: continue
				node['body'] = prune_block(node['body'])
			elif kind == 'declaration' and node['symbol'] not in live_declarations:
				if not node.get('constant'):
					type_name = canonical(node['element_type']) if canonical(node['type']) == 'arr' else canonical(node['type'])
					result.extend(effects(node.get('value'), type_name))
				continue
			elif kind == 'if':
				for branch in node['branches']: branch['body'] = prune_block(branch['body'])
				if node['else'] is not None: node['else'] = prune_block(node['else'])
			elif kind in ('while', 'for'): node['body'] = prune_block(node['body'])
			result.append(node)
		return result
	tree['body'] = prune_block(tree['body'])
	# Fold only unsigned byte expressions whose intermediate values fit without
	# wrapping. Leave signed, fixed-point, and overflow cases to code generation.
	def byte_constant(node, active=frozenset()):
		if not isinstance(node, dict): return None
		kind = node.get('kind')
		if kind == 'literal' and node.get('type') in ('integer', 'hex_integer', 'binary_integer'):
			value = node.get('value')
			return value if isinstance(value, int) and 0 <= value <= 255 else None
		if kind == 'name' and node.get('inferred_type') == 'u8':
			symbol = node.get('symbol')
			decl = declarations.get(symbol, {})
			if symbol in active or not decl.get('constant'): return None
			return byte_constant(decl.get('value'), active | {symbol})
		if kind != 'binary' or node.get('inferred_type') != 'u8': return None
		left, right = byte_constant(node.get('left'), active), byte_constant(node.get('right'), active)
		if left is None or right is None: return None
		op = node.get('operator')
		if op == '+': result = left + right
		elif op == '-': result = left - right
		elif op == '*': result = left * right
		elif op == '/' and right: result = left // right
		elif op == '%' and right: result = left % right
		elif op == '&': result = left & right
		elif op == '|': result = left | right
		elif op == '<<': result = left << right
		elif op == '>>': result = left >> right
		else: return None
		return result if 0 <= result <= 255 else None

	def fold(value):
		if isinstance(value, list): return [fold(item) for item in value]
		if not isinstance(value, dict): return value
		if value.get('kind') == 'binary':
			result = byte_constant(value)
			if result is not None:
				return {'kind': 'literal', 'type': 'integer', 'value': result,
					'inferred_type': 'u8', 'location': value.get('location', {})}
		return {key: fold(child) for key, child in value.items()}
	tree = fold(tree)
	return tree
