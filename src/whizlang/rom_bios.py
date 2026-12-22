# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative proofs for pointer-bearing BIOS calls in banked builds."""

import re

try:
	from .semantic import canonical
except ImportError:
	from semantic import canonical


def _type(node, key='type'):
	return canonical((node.get(key) or '').lower())


def reachable_source_functions(generator):
	"""Overapproximate functions reachable from the entry and interrupt roots."""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	edges = {symbol: set() for symbol in functions}
	roots = {symbol for symbol, function in functions.items() if function.get('interrupt')}
	def scan(node, owner=None):
		if isinstance(node, dict):
			if node.get('kind') == 'function': owner = node.get('symbol')
			if node.get('kind') == 'call':
				target = node.get('callee', {}).get('symbol')
				if target in functions:
					if owner in edges: edges[owner].add(target)
					else: roots.add(target)
			for key, value in node.items():
				if key != 'bindings': scan(value, owner)
		elif isinstance(node, list):
			for value in node: scan(value, owner)
	scan(generator.tree)
	reachable, pending = set(), list(roots)
	while pending:
		symbol = pending.pop()
		if symbol in reachable: continue
		reachable.add(symbol)
		pending.extend(edges[symbol])
	return frozenset(reachable)


def fixed_string_f012_blocks(generator):
	"""Find simple F012 wrappers with proven bounded descriptors.

	The wrapper must contain exactly one assembly block, initialize the F012
	pointer directly from one u16 parameter, and perform no other stores or
	calls in the block. Callers may pass a fixed nonempty string or the fixed
	descriptor produced immediately before the call by an F033 wrapper.
	"""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	reachable = reachable_source_functions(generator)
	calls = {}
	call_owners = {}
	def collect(node, owner=None):
		if isinstance(node, dict):
			if node.get('kind') == 'function': owner = node.get('symbol')
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions and (owner is None or owner in reachable):
					calls.setdefault(symbol, []).append(node)
					call_owners[id(node)] = owner
			for key, value in node.items():
				if key != 'bindings': collect(value, owner)
		elif isinstance(node, list):
			for value in node: collect(value, owner)
	collect(generator.tree)
	def formatter_wrapper(symbol):
		function = functions.get(symbol, {})
		body = function.get('body', ())
		if len(body) != 1 or body[0].get('kind') != 'asm': return False
		lines = [line.split(';', 1)[0].strip().lower() for line in body[0]['body'].splitlines()
			if line.split(';', 1)[0].strip()]
		parameter_names = {parameter['name'].lower() for parameter in function.get('parameters', ())}
		if len(lines) < 2 or lines[-1] != 'jsr $f033': return False
		for line in lines[:-1]:
			match = re.fullmatch(r'(?:ld[axy])\s+([a-z_][a-z_0-9]*)(?:\s*\[\s*(?:lo|mid|hi)\s*\])?', line)
			if not match or match.group(1) not in parameter_names: return False
		return True
	def formatted_descriptor_argument(call):
		owner = call_owners.get(id(call))
		function = functions.get(owner, {})
		body = function.get('body', ())
		if len(body) != 2: return False
		first, second = body
		if (first.get('kind') != 'expression_statement' or second.get('kind') != 'expression_statement'
				or second.get('expression') is not call): return False
		format_call = first.get('expression', {})
		return (format_call.get('kind') == 'call'
			and formatter_wrapper(format_call.get('callee', {}).get('symbol')))
	parameter_owner = {parameter['symbol']: function for function in functions.values()
		for parameter in function.get('parameters', ())}
	def nonempty_string_argument(argument):
		if argument.get('kind') == 'literal' and argument.get('type') == 'string':
			return 0 < len(argument.get('value', '')) <= 255
		if argument.get('kind') != 'name': return False
		decl = generator.symbols.get(argument.get('symbol'), {})
		literal = decl.get('value') or {}
		return (decl.get('constant') and _type(decl) == 'str'
			and literal.get('kind') == 'literal' and literal.get('type') == 'string'
			and 0 < len(literal.get('value', '')) <= 255)
	def safe_forwarded_string(parameter_symbol, wrapper_symbol):
		function = parameter_owner.get(parameter_symbol)
		if not function: return False
		parameters = function.get('parameters', ())
		indexes = [i for i, parameter in enumerate(parameters)
			if parameter.get('symbol') == parameter_symbol and _type(parameter) == 'str']
		if len(indexes) != 1 or not calls.get(function['symbol']): return False
		valid = True
		def inspect(node, parent=None, ancestors=()):
			nonlocal valid
			if isinstance(node, dict):
				kind = node.get('kind')
				if kind in ('asm', 'assignment', 'update'): valid = False
				if kind == 'call' and node.get('callee', {}).get('symbol') != wrapper_symbol: valid = False
				if kind == 'name' and node.get('symbol') == parameter_symbol:
					length = (isinstance(parent, dict) and parent.get('kind') == 'index'
						and parent.get('base') is node and parent.get('access') == 'length')
					address = (isinstance(parent, dict) and parent.get('kind') == 'unary' and parent.get('operator') == '@'
						and any(a.get('kind') == 'call' and a.get('callee', {}).get('symbol') == wrapper_symbol
							and any(argument is parent for argument in a.get('arguments', ())) for a in ancestors))
					if not length and not address: valid = False
				for key, value in node.items():
					if key != 'bindings': inspect(value, node, ancestors + (node,))
			elif isinstance(node, list):
				for value in node: inspect(value, parent, ancestors)
		inspect(function.get('body', ()))
		index = indexes[0]
		return valid and all(index < len(call.get('arguments', ())) and nonempty_string_argument(call['arguments'][index])
			for call in calls[function['symbol']])
	approved = set()
	for symbol, function in functions.items():
		body = function.get('body', ())
		if len(body) != 1 or body[0].get('kind') != 'asm' or not calls.get(symbol): continue
		block = body[0]
		lines = [line.split(';', 1)[0].strip().lower() for line in block['body'].splitlines()]
		lines = [line for line in lines if line]
		if len(lines) < 5 or lines[-1] != 'jsr $f012': continue
		low = re.fullmatch(r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', lines[0])
		high = re.fullmatch(r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', lines[2])
		if not low or not high or low.group(1) != high.group(1): continue
		if not re.fullmatch(r'sta\s+\$0+', lines[1]) or not re.fullmatch(r'sta\s+\$0*1', lines[3]): continue
		if any(not re.fullmatch(r'ld[xy]\s+(?:#[^\s]+|[a-z_][a-z_0-9]*)', line) for line in lines[4:-1]): continue
		bindings = {name.lower(): value for name, value in block.get('bindings', {}).items()}
		pointer_symbol = bindings.get(low.group(1))
		parameters = function.get('parameters', ())
		indexes = [i for i, parameter in enumerate(parameters)
			if parameter.get('symbol') == pointer_symbol and _type(parameter) == 'u16']
		if len(indexes) != 1: continue
		index = indexes[0]
		def safe_argument(call):
			arguments = call.get('arguments', ())
			if index >= len(arguments): return False
			argument = arguments[index]
			if argument.get('kind') == 'name':
				decl = generator.symbols.get(argument.get('symbol'), {})
				if (_type(decl) == 'u16' and decl.get('constant') and decl.get('value', {}).get('kind') == 'literal'
						and decl['value'].get('value') == 0x0a1 and formatted_descriptor_argument(call)):
					return True
			if argument.get('kind') != 'unary' or argument.get('operator') != '@': return False
			value = argument.get('operand', {})
			if value.get('kind') != 'name': return False
			decl = generator.symbols.get(value.get('symbol'), {})
			literal = decl.get('value') or {}
			return (decl.get('constant') and _type(decl) == 'str'
				and literal.get('kind') == 'literal' and literal.get('type') == 'string'
				and 0 < len(literal.get('value', '')) <= 255) or safe_forwarded_string(value.get('symbol'), symbol)
		if all(safe_argument(call) for call in calls[symbol]): approved.add(id(block))
	return frozenset(approved)


def fixed_graphic_f015_blocks(generator):
	"""Prove simple F015 wrappers with bounded tile or sprite plane inputs."""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	reachable = reachable_source_functions(generator)
	calls = {}
	call_owners = {}
	decimal_asm = False
	def collect(node, owner=None):
		nonlocal decimal_asm
		if isinstance(node, dict):
			if node.get('kind') == 'function': owner = node
			if node.get('kind') == 'asm' and any(re.search(r'\bsed\b', line.split(';', 1)[0], re.I)
					for line in node['body'].splitlines()): decimal_asm = True
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions and (owner is None or owner.get('symbol') in reachable):
					calls.setdefault(symbol, []).append(node)
					call_owners[id(node)] = owner
			for key, value in node.items():
				if key != 'bindings': collect(value, owner)
		elif isinstance(node, list):
			for value in node: collect(value, owner)
	collect(generator.tree)
	parameter_owner = {parameter['symbol']: function for function in functions.values()
		for parameter in function.get('parameters', ())}
	def graphic_size(value, wrapper_symbol):
		if value.get('kind') != 'name': return None
		symbol = value.get('symbol')
		decl = generator.symbols.get(symbol, {})
		size = {'tile': 16, 'sprite': 64}.get(_type(decl))
		if size is None: return None
		if not decl.get('reference'):
			return size if symbol not in parameter_owner else None
		owner = parameter_owner.get(symbol)
		if owner is None or not calls.get(owner['symbol']): return None
		body = owner.get('body', ())
		if len(body) != 1 or body[0].get('kind') != 'expression_statement': return None
		forward = body[0].get('expression', {})
		if forward.get('kind') != 'call' or forward.get('callee', {}).get('symbol') != wrapper_symbol: return None
		indexes = [i for i, parameter in enumerate(owner.get('parameters', ())) if parameter.get('symbol') == symbol]
		if len(indexes) != 1: return None
		index = indexes[0]
		for call in calls[owner['symbol']]:
			args = call.get('arguments', ())
			if index >= len(args) or args[index].get('kind') != 'name': return None
			argument_symbol = args[index].get('symbol')
			argument = generator.symbols.get(argument_symbol, {})
			if argument_symbol in parameter_owner or argument.get('reference') or _type(argument) != _type(decl): return None
		return size
	def plane(value, extent, wrapper_symbol):
		offset = 0
		if value.get('kind') == 'binary' and value.get('operator') == '+':
			right = value.get('right', {})
			if decimal_asm or right.get('kind') != 'literal' or right.get('type') not in ('integer', 'hex_integer', 'binary_integer'): return False
			offset = right.get('value')
			value = value.get('left', {})
		if not isinstance(offset, int) or offset < 0 or value.get('kind') != 'unary' or value.get('operator') != '@': return False
		size = graphic_size(value.get('operand', {}), wrapper_symbol)
		return size is not None and offset + extent <= size
	def bitmap_call(call, indices):
		"""Recognize a bitmap header/plane calculation over fixed bitmaps."""
		if decimal_asm: return False
		owner = call_owners.get(id(call))
		if owner is None or not calls.get(owner['symbol']): return False
		body = owner.get('body', ())
		if len(body) != 3 or body[0].get('kind') != 'declaration' or _type(body[0]) != 'u16': return False
		if body[1].get('kind') != 'assignment' or body[1].get('operator') != '*=': return False
		if body[1].get('target', {}).get('symbol') != body[0].get('symbol'): return False
		if body[2].get('kind') != 'expression_statement' or body[2].get('expression') is not call: return False
		width_index, height_index, first_index, second_index = indices
		args = call.get('arguments', ())
		if len(args) <= max(indices): return False
		width, height = args[width_index], args[height_index]
		if width.get('kind') != 'index' or width.get('access') != 'width': return False
		graphic = width.get('base', {})
		if graphic.get('kind') != 'name': return False
		graphic_symbol = graphic.get('symbol')
		def header(value, part):
			return (value.get('kind') == 'index' and value.get('access') == part
				and value.get('base', {}).get('kind') == 'name' and value['base'].get('symbol') == graphic_symbol)
		def converted_header(value, part):
			return value.get('kind') == 'conversion' and _type(value, 'target_type') == 'u16' and header(value.get('value', {}), part)
		if not header(height, 'height'): return False
		calculation = body[0].get('value') or {}
		if (calculation.get('kind') != 'binary' or calculation.get('operator') != '/'
			or not converted_header(calculation.get('left', {}), 'width')
			or calculation.get('right', {}).get('kind') != 'literal' or calculation['right'].get('value') != 8
			or not converted_header(body[1].get('value', {}), 'height')): return False
		def first_plane(value):
			left, right = value.get('left', {}), value.get('right', {})
			return (value.get('kind') == 'binary' and value.get('operator') == '+'
				and right.get('kind') == 'literal' and right.get('value') == 2
				and left.get('kind') == 'unary' and left.get('operator') == '@'
				and left.get('operand', {}).get('kind') == 'name' and left['operand'].get('symbol') == graphic_symbol)
		second = args[second_index]
		if (not first_plane(args[first_index]) or second.get('kind') != 'binary' or second.get('operator') != '+'
			or not first_plane(second.get('left', {})) or second.get('right', {}).get('kind') != 'name'
			or second['right'].get('symbol') != body[0].get('symbol')): return False
		parameters = owner.get('parameters', ())
		indexes = [i for i, parameter in enumerate(parameters) if parameter.get('symbol') == graphic_symbol
			and _type(parameter) == 'bitmap' and parameter.get('reference')]
		if len(indexes) != 1: return False
		index = indexes[0]
		for caller in calls[owner['symbol']]:
			arguments = caller.get('arguments', ())
			if index >= len(arguments) or arguments[index].get('kind') != 'name': return False
			decl = generator.symbols.get(arguments[index].get('symbol'), {})
			if not decl.get('constant') or _type(decl) != 'bitmap': return False
			try:
				w, h = generator.bitmap_shape(decl)
				data = generator.graphic_bytes(decl.get('value'), decl, 'bitmap')
			except ValueError: return False
			if not isinstance(w, int) or not isinstance(h, int) or not 8 <= w <= 255 or w % 8 or not 1 <= h <= 255: return False
			if len(data) != 2 + 2 * (w // 8) * h: return False
		return True
	approved = set()
	for symbol, function in functions.items():
		body = function.get('body', ())
		if len(body) != 1 or body[0].get('kind') != 'asm' or not calls.get(symbol): continue
		block = body[0]
		lines = [line.split(';', 1)[0].strip().lower() for line in block['body'].splitlines()]
		lines = [line for line in lines if line]
		pattern = (r'ldx\s+([a-z_][a-z_0-9]*)', r'ldy\s+([a-z_][a-z_0-9]*)',
			r'lda\s+([a-z_][a-z_0-9]*)', r'sta\s+\$0*1c', r'lda\s+([a-z_][a-z_0-9]*)', r'sta\s+\$0*1d',
			r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', r'sta\s+\$0+',
			r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', r'sta\s+\$0*1',
			r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', r'sta\s+\$0*2',
			r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', r'sta\s+\$0*3', r'jsr\s+\$f015')
		if len(lines) != len(pattern): continue
		matches = [re.fullmatch(expression, line) for expression, line in zip(pattern, lines)]
		if not all(matches) or matches[6].group(1) != matches[8].group(1) or matches[10].group(1) != matches[12].group(1): continue
		bindings = {name.lower(): value for name, value in block.get('bindings', {}).items()}
		parameters = function.get('parameters', ())
		def param_index(name, type_name):
			found = [i for i, parameter in enumerate(parameters) if parameter.get('symbol') == bindings.get(name)
				and _type(parameter) == type_name]
			return found[0] if len(found) == 1 else None
		indices = [param_index(matches[i].group(1), kind) for i, kind in ((2, 'u8'), (4, 'u8'), (6, 'u16'), (10, 'u16'))]
		if any(index is None for index in indices): continue
		width, height, first, second = indices
		def safe_call(call):
			args = call.get('arguments', ())
			if len(args) <= max(indices): return False
			w, h = args[width], args[height]
			if w.get('kind') != 'literal' or h.get('kind') != 'literal': return bitmap_call(call, indices)
			w, h = w.get('value'), h.get('value')
			if not isinstance(w, int) or not isinstance(h, int) or not 8 <= w <= 255 or not 1 <= h <= 255: return False
			extent = (w >> 3) * h
			return plane(args[first], extent, symbol) and plane(args[second], extent, symbol)
		if all(safe_call(call) for call in calls[symbol]): approved.add(id(block))
	return frozenset(approved)


def fixed_row_stream_f01b_blocks(generator):
	"""Prove F01B wrappers reading terminated fixed constant byte arrays."""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	reachable = reachable_source_functions(generator)
	calls = {}
	def collect(node, owner=None):
		if isinstance(node, dict):
			if node.get('kind') == 'function': owner = node.get('symbol')
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions and (owner is None or owner in reachable): calls.setdefault(symbol, []).append(node)
			for key, value in node.items():
				if key != 'bindings': collect(value, owner)
		elif isinstance(node, list):
			for value in node: collect(value, owner)
	collect(generator.tree)
	def terminated(data):
		position = 0
		while position < len(data):
			row = data[position]
			position += 1
			if row == 0xfe: return True
			while position < len(data):
				value = data[position]
				position += 1
				if value == 0xff: break
				if position >= len(data): return False
				position += 1
		return False
	approved = set()
	for symbol, function in functions.items():
		body = function.get('body', ())
		if len(body) != 1 or body[0].get('kind') != 'asm' or not calls.get(symbol): continue
		block = body[0]
		lines = [line.split(';', 1)[0].strip().lower() for line in block['body'].splitlines()]
		lines = [line for line in lines if line]
		if lines[:3] in (['lda $015', 'and #%10111111', 'sta $015'], ['lda $015', 'and #$bf', 'sta $015']):
			lines = lines[3:]
		if len(lines) != 5 or lines[-1] != 'jsr $f01b': continue
		low = re.fullmatch(r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*lo\s*\]', lines[0])
		high = re.fullmatch(r'lda\s+([a-z_][a-z_0-9]*)\s*\[\s*hi\s*\]', lines[2])
		if not low or not high or low.group(1) != high.group(1): continue
		if not re.fullmatch(r'sta\s+\$0+', lines[1]) or not re.fullmatch(r'sta\s+\$0*1', lines[3]): continue
		bindings = {name.lower(): value for name, value in block.get('bindings', {}).items()}
		pointer_symbol = bindings.get(low.group(1))
		indexes = [i for i, parameter in enumerate(function.get('parameters', ()))
			if parameter.get('symbol') == pointer_symbol and _type(parameter) == 'u16']
		if len(indexes) != 1: continue
		index = indexes[0]
		def safe_call(call):
			args = call.get('arguments', ())
			if index >= len(args): return False
			arg = args[index]
			if arg.get('kind') != 'unary' or arg.get('operator') != '@': return False
			element = arg.get('operand', {})
			if element.get('kind') != 'index' or element.get('access') is not None: return False
			base, offset = element.get('base', {}), element.get('index', {})
			if base.get('kind') != 'name' or offset.get('kind') != 'literal': return False
			decl = generator.symbols.get(base.get('symbol'), {})
			if not decl.get('constant') or _type(decl) != 'arr' or _type(decl, 'element_type') != 'u8': return False
			start = offset.get('value')
			if not isinstance(start, int) or isinstance(start, bool) or start < 0: return False
			try: data = generator.constant_collection_bytes(decl, decl)
			except ValueError: return False
			return start < data[0] and terminated(data[1 + start:])
		if all(safe_call(call) for call in calls[symbol]): approved.add(id(block))
	return frozenset(approved)
