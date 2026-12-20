# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Propagate graphics layout requirements from consumers to their callers."""

import re

try:
	from .semantic import canonical
except ImportError:
	from semantic import canonical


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

	changed = True
	while changed:
		changed = False
		for parameter, argument in edges:
			layouts = uses.get(parameter, set())
			if layouts - uses.get(argument, set()):
				uses.setdefault(argument, set()).update(layouts)
				changed = True
	return uses
