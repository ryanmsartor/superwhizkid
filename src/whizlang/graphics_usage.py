# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Propagate graphics layout requirements from consumers to their callers."""

import re

try:
	from .semantic import canonical
	from .allocator import ZERO_PAGE, GENERAL
	from .optimizer import unknown_assembly
except ImportError:
	from semantic import canonical
	from allocator import ZERO_PAGE, GENERAL
	from optimizer import unknown_assembly


def assembly_allows_bank_only(tree, allow_compositor=False):
	"""Allow only assembly whose memory operands cannot alias parameter storage."""
	declarations = {}
	blocks = []
	def collect(value):
		if isinstance(value, dict):
			if value.get('kind') == 'declaration' and value.get('symbol'):
				declarations[value['symbol']] = value
			elif value.get('kind') == 'asm': blocks.append(value)
			for child in value.values(): collect(child)
		elif isinstance(value, list):
			for child in value: collect(child)
	collect(tree)
	memory_ops = set('adc and asl bit cmp cpx cpy dec eor inc lda ldx ldy lsr ora rol ror sbc sta stx sty'.split())
	safe_bios_calls = {'$f003', '$f006', '$f009'}
	if allow_compositor:
		# These services do not use caller-supplied pointers to RAM graphics.
		safe_bios_calls |= {'$f000', '$f00c', '$f00f', '$f024', '$f027',
			'$f02a', '$f02d', '$f030', '$f033'}

	def safe_address(address):
		if not 0 <= address <= 0xffff: return False
		if address >= 0x2000: return True
		physical = address & 0x3ff
		if 0x100 <= physical <= 0x1ff: return False
		return not any(start <= physical <= end for start, end in ZERO_PAGE + GENERAL)

	for block in blocks:
		if unknown_assembly(block['body']): return False
		bindings = {name.lower(): symbol for name, symbol in block.get('bindings', {}).items()}
		for line in block['body'].splitlines():
			code = line.split(';', 1)[0].strip().lower()
			while match := re.match(r'^(?:[.@a-z_][\w.@]*\s*:|:)\s*', code):
				code = code[match.end():]
			if not code: continue
			parts = code.split(None, 1)
			op, operand = parts[0], parts[1].strip() if len(parts) == 2 else ''
			if op in ('pha', 'pla', 'php', 'plp', 'tsx', 'txs'): return False
			if op == 'jsr':
				if operand not in safe_bios_calls: return False
				continue
			if op not in memory_ops or not operand or operand == 'a' or operand.startswith('#'):
				continue
			if '(' in operand or ',' in operand: return False
			if re.fullmatch(r'\$[0-9a-f]+|%[01]+|[0-9]+', operand):
				address = int(operand[1:], 16 if operand[0] == '$' else 2) if operand[0] in '$%' else int(operand)
				if not safe_address(address): return False
				continue
			match = re.fullmatch(r'([a-z_][\w]*)(?:\[(lo|hi|mid)\])?', operand)
			if not match or match.group(1) not in bindings: return False
			decl = declarations.get(bindings[match.group(1)], {})
			if not decl: return False
			if decl.get('constant'):
				value = decl.get('value') or {}
				if value.get('kind') != 'literal' or not isinstance(value.get('value'), int): return False
				if not safe_address(value['value']): return False
	return True


def graphics_layout_uses(tree, consumers):
	"""Return symbol-to-layout sets for resolved calls to specified consumers.

	Consumers maps a resolved function symbol to {parameter_index: layout}.
	Indexed graphics conservatively identify their entire containing collection.
	This analysis is context insensitive: a parameter's requirements apply to
	every argument passed to it, including calls through multiple wrappers.
	"""
	functions = {}
	calls = []
	bank_accesses = []
	address_accesses = []
	assembly_blocks = []
	declarations = {}

	def visit(value):
		if isinstance(value, dict):
			if value.get('kind') == 'function':
				functions[value['symbol']] = value
			elif value.get('kind') == 'declaration' and value.get('symbol'):
				declarations[value['symbol']] = value
			elif value.get('kind') == 'call':
				calls.append(value)
			elif value.get('kind') == 'index' and value.get('access') in ('selector', 'plane_zero', 'plane_one'):
				bank_accesses.append(value)
			elif value.get('kind') == 'unary' and value.get('operator') == '@':
				address_accesses.append(value['operand'])
			elif value.get('kind') == 'asm':
				assembly_blocks.append(value)
			for child in value.values():
				visit(child)
		elif isinstance(value, list):
			for child in value:
				visit(child)

	visit(tree)
	uses = {}
	edges = []
	reference_sprite_writes = set()

	def origin(value):
		while value.get('kind') == 'index':
			value = value['base']
		return value.get('symbol') if value.get('kind') == 'name' else None

	for access in bank_accesses:
		symbol = origin(access['base'])
		if symbol is not None:
			uses.setdefault(symbol, set()).add('bank')

	for access in address_accesses:
		if access.get('inferred_type') not in ('tile', 'sprite'):
			continue
		symbol = origin(access)
		if symbol is not None:
			uses.setdefault(symbol, set()).add('f015')

	for block in assembly_blocks:
		code = '\n'.join(line.split(';', 1)[0] for line in block['body'].splitlines())
		for name, symbol in block.get('bindings', {}).items():
			decl = declarations.get(symbol, {})
			kind = canonical(decl.get('type'))
			if kind == 'arr': kind = canonical(decl.get('element_type'))
			if kind in ('tile', 'sprite') and re.search(r'(?<![\w$])' + re.escape(name) + r'(?!\w)', code, re.IGNORECASE):
				uses.setdefault(symbol, set()).add('f015')

	def direct_uses(value):
		if isinstance(value, list):
			for child in value: direct_uses(child)
			return
		if not isinstance(value, dict): return
		kind = value.get('kind')
		if kind == 'asm': return
		if (kind == 'declaration' and value.get('constant') and canonical(value.get('type')) == 'arr'
				and canonical(value.get('element_type')) in ('tile', 'sprite')):
			return
		if kind == 'index' and value.get('access') in ('selector', 'plane_zero', 'plane_one'):
			image = value['base']
			if image.get('kind') == 'index': direct_uses(image['index'])
			return
		if kind == 'call':
			for arg in value['arguments']:
				if arg.get('inferred_type') in ('tile', 'sprite'):
					if arg.get('kind') == 'index': direct_uses(arg['index'])
					elif arg.get('kind') != 'name': direct_uses(arg)
				else: direct_uses(arg)
			return
		if (kind == 'assignment' and value.get('target', {}).get('kind') == 'name'
				and value['target'].get('inferred_type') == 'sprite'):
			if value['value'].get('kind') != 'name' or value['value'].get('symbol') != value['target'].get('symbol'):
				if declarations.get(value['target'].get('symbol'), {}).get('reference'):
					reference_sprite_writes.add(value['target']['symbol'])
				direct_uses(value['value'])
			return
		if kind in ('name', 'index') and value.get('inferred_type') in ('tile', 'sprite'):
			symbol = origin(value)
			if symbol is not None: uses.setdefault(symbol, set()).add('f015')
			if kind == 'index': direct_uses(value['index'])
			return
		for child in value.values(): direct_uses(child)
	direct_uses(tree)

	for call in calls:
		function = functions.get(call['callee'].get('symbol'))
		if not function:
			continue
		for index, (parameter, argument) in enumerate(zip(function['parameters'], call['arguments'])):
			symbol = origin(argument)
			if symbol is None:
				continue
			edges.append((parameter['symbol'], symbol))
			layout = consumers.get(function['symbol'], {}).get(index)
			if layout is not None:
				uses.setdefault(symbol, set()).add(layout)

	parameter_symbols = {param['symbol'] for function in functions.values() for param in function['parameters']}
	write_reaching = set(reference_sprite_writes)
	changed = True
	while changed:
		changed = False
		for parameter, argument in edges:
			if parameter in write_reaching and argument in parameter_symbols and argument not in write_reaching:
				write_reaching.add(argument)
				changed = True

	changed = True
	while changed:
		changed = False
		for parameter, argument in edges:
			if parameter in write_reaching and 'bank' in uses.get(argument, set()) and 'bank' not in uses.get(parameter, set()):
				uses.setdefault(parameter, set()).add('bank')
				changed = True
			layouts = uses.get(parameter, set())
			if layouts - uses.get(argument, set()):
				uses.setdefault(argument, set()).update(layouts)
				changed = True
	for symbol in reference_sprite_writes:
		uses.setdefault(symbol, set()).add('write_address' if 'bank' in uses.get(symbol, set()) else 'f015')
	changed = True
	while changed:
		changed = False
		for parameter, argument in edges:
			layouts = uses.get(parameter, set())
			if layouts - uses.get(argument, set()):
				uses.setdefault(argument, set()).update(layouts)
				changed = True
	return uses
