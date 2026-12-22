# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bounds checks for F027 graphics reads in banked cartridges."""

import re

try:
	from .semantic import canonical
except ImportError:
	from semantic import canonical


def compositor_selectors(*, small_objects=(), large_objects=(), background=()):
	"""Return selectors read by the supplied possible record and map values.

	This models the documented binary-mode behavior. A current-object selector
	of $FF disables that object; a background-map
	selector of $FF remains drawable. Large objects advance through four
	selectors using eight-bit wrapping.
	"""
	small_objects = tuple(small_objects)
	large_objects = tuple(large_objects)
	background = tuple(background)
	for selector in small_objects + large_objects + background:
		if not isinstance(selector, int) or isinstance(selector, bool) or not 0 <= selector <= 255:
			raise ValueError('compositor selectors must be bytes')
	result = set(background)
	result.update(selector for selector in small_objects if selector != 0xff)
	for selector in large_objects:
		if selector != 0xff:
			result.update((selector + offset) & 0xff for offset in range(4))
	return frozenset(result)


def fixed_rom_planes_contain(selectors, planes):
	"""Check that every eight-byte selector read stays inside both ROM planes.

	``planes`` is an iterable of exactly two ``(base, size)`` pairs. The caller
	must independently prove binary mode, the bases, sizes, and complete selector set.
	"""
	selectors = tuple(selectors)
	planes = tuple(planes)
	if len(planes) != 2: raise ValueError('the compositor requires two planes')
	for selector in selectors:
		if not isinstance(selector, int) or isinstance(selector, bool) or not 0 <= selector <= 255:
			raise ValueError('compositor selectors must be bytes')
	for base, size in planes:
		if (not isinstance(base, int) or isinstance(base, bool) or not isinstance(size, int) or isinstance(size, bool)
			or size < 0 or not 0x6000 <= base < 0xa000 or base + size > 0xa000):
			return False
		if any(selector * 8 + 8 > size for selector in selectors): return False
	return True


def fixed_compositor_f027_blocks(generator, reachable, row_stream_blocks):
	"""Prove fixed-ROM F027 inputs for simple compositor wrappers."""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	calls = {}
	def collect(node, owner=None):
		if isinstance(node, dict):
			if node.get('kind') == 'function': owner = node.get('symbol')
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions and (owner is None or owner in reachable):
					calls.setdefault(symbol, []).append(node)
			for key, value in node.items():
				if key != 'bindings': collect(value, owner)
		elif isinstance(node, list):
			for value in node: collect(value, owner)
	collect(generator.tree)

	def lines(block):
		return [line.split(';', 1)[0].strip().lower() for line in block['body'].splitlines()
			if line.split(';', 1)[0].strip()]

	def assembly_constant(block, operand):
		literal = re.fullmatch(r'\$(?:00)?([0-9a-f]+)', operand)
		if literal: return int(literal.group(1), 16)
		bindings = {name.lower(): value for name, value in block.get('bindings', {}).items()}
		decl = generator.symbols.get(bindings.get(operand), {})
		try: value = generator.assembly_constant(decl, block)
		except ValueError: return None
		literal = re.fullmatch(r'\$([0-9a-f]+)', value, re.I)
		return int(literal.group(1), 16) if literal else None

	f027 = {}
	base_setters = {}
	record_blocks = {}
	selector_parameters = {}
	for symbol, function in functions.items():
		for block in function.get('body', ()):
			if block.get('kind') != 'asm': continue
			code = lines(block)
			identity = id(block)
			if code == ['jsr $f027']: f027[symbol] = identity
			pattern = (r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', r'sta\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)',
				r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', r'sta\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)',
				r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', r'sta\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)',
				r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', r'sta\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)')
			matches = [re.fullmatch(expression, line) for expression, line in zip(pattern, code)] if len(code) == len(pattern) else ()
			if (len(matches) == len(pattern) and all(matches) and matches[0].group(1) == matches[2].group(1)
					and matches[4].group(1) == matches[6].group(1)
					and [assembly_constant(block, matches[index].group(1)) for index in (1, 3, 5, 7)] == [6, 7, 8, 9]):
				bindings = {name.lower(): value for name, value in block.get('bindings', {}).items()}
				base_setters[symbol] = (identity, bindings.get(matches[0].group(1)), bindings.get(matches[4].group(1)))
			index = next((i for i, line in enumerate(code) if re.fullmatch(
				r'lda\s+[a-z_][a-z_0-9]*', line)), None)
			if (index is not None and len(code) > index + 4 and code[index + 1:index + 4]
					== ['asl', 'asl', 'asl'] and code[index + 4] == 'tax'):
				record_blocks[identity] = code
		parameters = function.get('parameters', ())
		for declaration in function.get('body', ()):
			value = declaration.get('value') or {}
			if (declaration.get('kind') == 'declaration' and value.get('kind') == 'index'
					and value.get('access') == 'selector' and value.get('base', {}).get('kind') == 'name'):
				graphic = value['base'].get('symbol')
				indexes = [i for i, parameter in enumerate(parameters) if parameter.get('symbol') == graphic]
				if len(indexes) == 1:
					for block in function.get('body', ()):
						if block.get('kind') == 'asm':
							selector_parameters[id(block)] = (declaration.get('name'), indexes[0], canonical(parameters[indexes[0]].get('type')))

	compositor_calls = [call for symbol in f027 for call in calls.get(symbol, ())]
	if not compositor_calls: return frozenset()
	for _, first, second in base_setters.values():
		if first is None or second is None: return frozenset()
	base_calls = [call for symbol in base_setters for call in calls.get(symbol, ())]
	if not base_calls: return frozenset()
	def fixed_plane(node, access):
		if node.get('kind') != 'index' or node.get('access') != access: return False
		image = node.get('base', {})
		if image.get('kind') != 'name': return False
		decl = generator.symbols.get(image.get('symbol'), {})
		if not decl.get('constant') or canonical(decl.get('type')) not in ('tile', 'sprite'): return False
		try: generator.bank_graphic_access(node)
		except ValueError: return False
		return True
	for call in base_calls:
		arguments = call.get('arguments', ())
		_, first, second = base_setters[call.get('callee', {}).get('symbol')]
		parameters = functions[call['callee']['symbol']].get('parameters', ())
		indexes = ([i for i, parameter in enumerate(parameters) if parameter.get('symbol') == first],
			[i for i, parameter in enumerate(parameters) if parameter.get('symbol') == second])
		if any(len(found) != 1 for found in indexes): return frozenset()
		zero, one = indexes[0][0], indexes[1][0]
		if len(arguments) <= max(zero, one) or not fixed_plane(arguments[zero], 'plane_zero') or not fixed_plane(arguments[one], 'plane_one'):
			return frozenset()

	recognized = set(f027.values()) | {identity for identity, _, _ in base_setters.values()}
	small, large = [], []
	background_enabled = False
	record_addresses = set(range(0x23, 0x60, 8)) | set(range(0x63, 0xa0, 8))
	gate_addresses = set(range(0x28, 0x61, 8)) | set(range(0x68, 0xa1, 8))
	for symbol, function in functions.items():
		for block in function.get('body', ()):
			identity = id(block)
			code = record_blocks.get(identity)
			if not code or symbol not in calls: continue
			writes = []
			valid = True
			for position, line in enumerate(code):
				store = re.fullmatch(r'st[axy]\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)(?:\s*,\s*[xy])?', line)
				if store:
					address = assembly_constant(block, store.group(1))
					writes.append((address, position, line))
			selector_source = selector_parameters.get(identity)
			for address, position, _ in writes:
				previous = code[position - 1] if position else ''
				if address in record_addresses:
					if not selector_source or not re.fullmatch(
							rf'lda\s+{re.escape(selector_source[0])}', previous):
						if previous != 'lda #$ff': valid = False
				elif address in gate_addresses:
					if previous not in ('lda #$80', 'lda #$ff'): valid = False
					if previous == 'lda #$80': background_enabled = True
				elif address in (6, 7, 8, 9):
					valid = False
			if not valid: return frozenset()
			recognized.add(identity)
			for call in calls[symbol]:
				arguments = call.get('arguments', ())
				index = arguments[0] if arguments else {}
				if (index.get('kind') != 'literal' or not isinstance(index.get('value'), int)
						or not 0 <= index['value'] < 8): return frozenset()
				if selector_source and selector_source[1] < len(arguments):
					argument = arguments[selector_source[1]]
					decl = generator.symbols.get(argument.get('symbol'), {}) if argument.get('kind') == 'name' else {}
					kind = canonical(decl.get('type'))
					if not decl.get('constant') or kind not in ('tile', 'sprite') or kind != selector_source[2]:
						return frozenset()
					try:
						selector = generator.bank_graphic_access({'base': argument, 'location': argument.get('location', {})})
					except ValueError: return frozenset()
					(large if kind == 'sprite' else small).append(selector)

	def sensitive_write(block, line):
		store = re.fullmatch(r'st[axy]\s+(\$[0-9a-f]+|[a-z_][a-z_0-9]*)(?:\s*,\s*([xy]))?', line)
		if not store: return False
		address = assembly_constant(block, store.group(1))
		if store.group(2):
			return address is not None and address < 0x100
		return address in ({6, 7, 8, 9} | record_addresses | gate_addresses)
	for function in functions.values():
		if function.get('symbol') not in reachable: continue
		for block in function.get('body', ()):
			if block.get('kind') == 'asm' and id(block) not in recognized and any(
					sensitive_write(block, line) for line in lines(block)):
				return frozenset()

	background = {0}
	row_symbols = set()
	if background_enabled:
		streams = 0
		for symbol, function in functions.items():
			asm = next((node for node in function.get('body', ()) if id(node) in row_stream_blocks), None)
			if asm is None: continue
			row_symbols.add(symbol)
			parameters = function.get('parameters', ())
			indexes = []
			for line in lines(asm)[:4]:
				match = re.fullmatch(r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*(?:lo|hi)\s*\]', line)
				if match:
					binding = {name.lower(): value for name, value in asm.get('bindings', {}).items()}.get(match.group(1))
					indexes.extend(i for i, parameter in enumerate(parameters) if parameter.get('symbol') == binding)
			if len(set(indexes)) != 1: return frozenset()
			index = indexes[0]
			for call in calls.get(symbol, ()):
				arguments = call.get('arguments', ())
				if index >= len(arguments): return frozenset()
				arg = arguments[index]
				if (arg.get('kind') != 'unary' or arg.get('operator') != '@'
						or arg.get('operand', {}).get('kind') != 'index'
						or arg.get('operand', {}).get('index', {}).get('kind') != 'literal'): return frozenset()
				array = arg['operand'].get('base', {})
				offset = arg['operand']['index'].get('value')
				decl = generator.symbols.get(array.get('symbol'), {})
				if (not decl.get('constant') or canonical(decl.get('type')) != 'arr'
						or canonical(decl.get('element_type')) != 'u8' or not isinstance(offset, int) or offset < 0):
					return frozenset()
				try: data = generator.constant_collection_bytes(decl, decl)[1 + offset:]
				except ValueError: return frozenset()
				position, terminated = 0, False
				while position < len(data):
					if data[position] == 0xfe:
						terminated = True
						break
					position += 1
					while position < len(data):
						selector = data[position]
						position += 1
						if selector == 0xff: break
						background.add(selector)
						if position >= len(data): return frozenset()
						position += 1
					else: return frozenset()
				if not terminated: return frozenset()
				streams += 1
		if not streams: return frozenset()

	bases_state, map_state, valid = 1, 2, True
	cache = {}
	def merge(states):
		return frozenset(states)
	def call(symbol, states, active):
		nonlocal valid
		if symbol in f027:
			required = bases_state | (map_state if background_enabled else 0)
			if any((state & required) != required for state in states): valid = False
			return states
		if symbol in base_setters:
			return merge(state | bases_state for state in states)
		if symbol in row_symbols:
			return merge(state | map_state for state in states)
		key = (symbol, states)
		if key in cache: return cache[key]
		function = functions.get(symbol)
		if function is None: return states
		if symbol in active:
			valid = False
			return states
		normal, returned = sequence(function.get('body', ()), states, active | {symbol})
		result = merge(normal | returned)
		cache[key] = result
		return result
	def evaluate(node, states):
		kind = node.get('kind') if isinstance(node, dict) else None
		if kind == 'call':
			for argument in node.get('arguments', ()):
				states = evaluate(argument, states)
			return call(node.get('callee', {}).get('symbol'), states, evaluate.active)
		if isinstance(node, dict):
			for key, value in node.items():
				if key not in ('bindings', 'callee', 'location'):
					states = evaluate(value, states)
		elif isinstance(node, list):
			for value in node: states = evaluate(value, states)
		return states
	evaluate.active = frozenset()
	def sequence(nodes, states, active):
		nonlocal valid
		states, returned = merge(states), frozenset()
		for node in nodes or ():
			normal, exits = statement(node, states, active)
			returned |= exits
			states = normal
			if not states: break
		return states, returned
	def statement(node, states, active):
		kind = node.get('kind')
		previous = evaluate.active
		evaluate.active = active
		try:
			if kind == 'function': return states, frozenset()
			if kind == 'return':
				return frozenset(), evaluate(node.get('value') or {}, states)
			if kind == 'if':
				paths, exits = set(), set()
				for branch in node.get('branches', ()):
					condition = evaluate(branch.get('condition') or {}, states)
					normal, returned = sequence(branch.get('body') or (), condition, active)
					paths |= normal
					exits |= returned
				normal = sequence(node.get('else') or (), states, active) if node.get('else') is not None else (states, frozenset())
				paths |= normal[0]
				exits |= normal[1]
				return merge(paths), merge(exits)
			if kind in ('while', 'for'):
				condition = evaluate(node.get('condition') or {}, states)
				normal, exits = sequence(node.get('body') or (), condition, active)
				return merge(states | normal), exits
			return evaluate(node, states), frozenset()
		finally:
			evaluate.active = previous
	roots = [node for node in functions.values() if node.get('interrupt')]
	sequence(generator.tree['body'], frozenset((0,)), frozenset())
	for function in roots:
		sequence(function.get('body', ()), frozenset((0,)), frozenset((function['symbol'],)))
	if not valid: return frozenset()

	try:
		selectors = compositor_selectors(small_objects=small, large_objects=large, background=background)
	except ValueError:
		return frozenset()
	planes = [(0x6000, len(plane)) for plane in generator.graphics_bank.planes]
	if not fixed_rom_planes_contain(selectors, planes): return frozenset()
	return frozenset(f027.values())
