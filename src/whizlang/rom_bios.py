# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative proofs for pointer-bearing BIOS calls in banked builds."""

import re


def fixed_string_f012_blocks(generator):
	"""Find simple F012 wrappers called only with fixed nonempty strings.

	The wrapper must contain exactly one assembly block, initialize the F012
	pointer directly from one u16 parameter, and perform no other stores or
	calls in the block. All WhizLang callers must pass a constant string address.
	"""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	calls = {}
	def collect(node):
		if isinstance(node, dict):
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions: calls.setdefault(symbol, []).append(node)
			for key, value in node.items():
				if key != 'bindings': collect(value)
		elif isinstance(node, list):
			for value in node: collect(value)
	collect(generator.tree)
	parameter_owner = {parameter['symbol']: function for function in functions.values()
		for parameter in function.get('parameters', ())}
	def nonempty_string_argument(argument):
		if argument.get('kind') == 'literal' and argument.get('type') == 'string':
			return 0 < len(argument.get('value', '')) <= 255
		if argument.get('kind') != 'name': return False
		decl = generator.symbols.get(argument.get('symbol'), {})
		literal = decl.get('value') or {}
		return (decl.get('constant') and decl.get('type', '').lower() == 'str'
			and literal.get('kind') == 'literal' and literal.get('type') == 'string'
			and 0 < len(literal.get('value', '')) <= 255)
	def safe_forwarded_string(parameter_symbol, wrapper_symbol):
		function = parameter_owner.get(parameter_symbol)
		if not function: return False
		parameters = function.get('parameters', ())
		indexes = [i for i, parameter in enumerate(parameters)
			if parameter.get('symbol') == parameter_symbol and parameter.get('type', '').lower() == 'str']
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
			if parameter.get('symbol') == pointer_symbol and parameter.get('type', '').lower() == 'u16']
		if len(indexes) != 1: continue
		index = indexes[0]
		def safe_argument(call):
			arguments = call.get('arguments', ())
			if index >= len(arguments): return False
			argument = arguments[index]
			if argument.get('kind') != 'unary' or argument.get('operator') != '@': return False
			value = argument.get('operand', {})
			if value.get('kind') != 'name': return False
			decl = generator.symbols.get(value.get('symbol'), {})
			literal = decl.get('value') or {}
			return (decl.get('constant') and decl.get('type', '').lower() == 'str'
				and literal.get('kind') == 'literal' and literal.get('type') == 'string'
				and 0 < len(literal.get('value', '')) <= 255) or safe_forwarded_string(value.get('symbol'), symbol)
		if all(safe_argument(call) for call in calls[symbol]): approved.add(id(block))
	return frozenset(approved)


def fixed_graphic_f015_blocks(generator):
	"""Prove simple F015 wrappers with bounded tile or sprite plane inputs."""
	functions = {node['symbol']: node for node in generator.tree['body'] if node.get('kind') == 'function'}
	calls = {}
	decimal_asm = False
	def collect(node):
		nonlocal decimal_asm
		if isinstance(node, dict):
			if node.get('kind') == 'asm' and any(re.search(r'\bsed\b', line.split(';', 1)[0], re.I)
					for line in node['body'].splitlines()): decimal_asm = True
			if node.get('kind') == 'call':
				symbol = node.get('callee', {}).get('symbol')
				if symbol in functions: calls.setdefault(symbol, []).append(node)
			for key, value in node.items():
				if key != 'bindings': collect(value)
		elif isinstance(node, list):
			for value in node: collect(value)
	collect(generator.tree)
	parameter_owner = {parameter['symbol']: function for function in functions.values()
		for parameter in function.get('parameters', ())}
	def graphic_size(value, wrapper_symbol):
		if value.get('kind') != 'name': return None
		symbol = value.get('symbol')
		decl = generator.symbols.get(symbol, {})
		size = {'tile': 16, 'sprite': 64}.get(decl.get('type', '').lower())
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
			if argument_symbol in parameter_owner or argument.get('reference') or argument.get('type', '').lower() != decl.get('type', '').lower(): return None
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
				and parameter.get('type', '').lower() == type_name]
			return found[0] if len(found) == 1 else None
		indices = [param_index(matches[i].group(1), kind) for i, kind in ((2, 'u8'), (4, 'u8'), (6, 'u16'), (10, 'u16'))]
		if any(index is None for index in indices): continue
		width, height, first, second = indices
		def safe_call(call):
			args = call.get('arguments', ())
			if len(args) <= max(indices): return False
			w, h = args[width], args[height]
			if w.get('kind') != 'literal' or h.get('kind') != 'literal': return False
			w, h = w.get('value'), h.get('value')
			if not isinstance(w, int) or not isinstance(h, int) or not 8 <= w <= 255 or not 1 <= h <= 255: return False
			extent = (w >> 3) * h
			return plane(args[first], extent, symbol) and plane(args[second], extent, symbol)
		if all(safe_call(call) for call in calls[symbol]): approved.add(id(block))
	return frozenset(approved)
