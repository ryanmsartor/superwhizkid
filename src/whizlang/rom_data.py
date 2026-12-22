# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Identify and place a conservative class of bank-local constant data."""

import re

try:
	from .rom_inventory import region_references
except ImportError:
	from rom_inventory import region_references


def constant_array_owners(generator, assembly, unsplit_functions):
	"""Map eligible array labels to their emitted function owners and sizes.

	Only constant scalar arrays whose every source use has a proven in-range
	index are eligible. Addresses, reference arguments, unbounded indexes, and
	owners outside the supplied movable set are excluded.
	"""
	scalar = {'u8', 's8', 'c8', 'b8', 'f8', 'p8', 'u16', 's16', 'p16'}
	eligible = {symbol: label for symbol, label in generator.constant_labels.items()
		if (decl := generator.symbols.get(symbol, {})).get('constant') and decl.get('type', '').lower() == 'arr'
		and (decl.get('element_type') or '').lower() in scalar}
	invalid = set()
	decimal_assembly = any(re.search(r'\bsed\b', line.split(';', 1)[0], re.I) for line in assembly.splitlines())
	def in_range(symbol, value):
		if value.get('kind') == 'literal': return True  # Type checking already rejects out-of-range literals.
		if not decimal_assembly and value.get('kind') == 'name':
			index_decl = generator.symbols.get(value.get('symbol'), {})
			if index_decl.get('constant') and index_decl.get('type', '').lower() in ('u8', 'u16'):
				try: index = generator.scalar_constant(index_decl, value)
				except ValueError: return False
				decl = generator.symbols[symbol]
				return 0 <= index < generator.constant_collection_bytes(decl, decl)[0]
		if decimal_assembly or value.get('kind') != 'binary' or value.get('operator') != '%': return False
		right = value.get('right', {})
		if (value.get('inferred_type') != 'u8' or value.get('left', {}).get('inferred_type') != 'u8'
			or right.get('kind') != 'literal' or right.get('type') not in ('integer', 'hex_integer', 'binary_integer')): return False
		divisor = right.get('value')
		if not isinstance(divisor, int) or divisor < 1: return False
		decl = generator.symbols[symbol]
		return divisor <= generator.constant_collection_bytes(decl, decl)[0]
	def safe_call_argument(call, index):
		function = generator.symbols.get(call.get('callee', {}).get('symbol'), {})
		arguments = call.get('arguments', ())
		parameters = function.get('parameters', ())
		for argument, parameter in zip(arguments, parameters):
			if argument is index:
				return not parameter.get('reference') and parameter.get('type', '').lower() in scalar
		return False
	def visit(node, parent=None, ancestors=()):
		if isinstance(node, dict):
			if node.get('kind') == 'name' and node.get('symbol') in eligible:
				index = parent if isinstance(parent, dict) and parent.get('kind') == 'index' and parent.get('base') is node else None
				if (index is None or index.get('access') is not None or not in_range(node['symbol'], index.get('index', {}))
					or any(a.get('kind') == 'call' and not safe_call_argument(a, index)
						or a.get('kind') == 'unary' and a.get('operator') == '@' for a in ancestors)):
					invalid.add(node['symbol'])
			for key, value in node.items():
				if key != 'bindings': visit(value, node, ancestors + (node,))
		elif isinstance(node, list):
			for value in node: visit(value, parent, ancestors)
	visit(generator.tree)
	refs = region_references(assembly)
	owners = {}
	for owner, references in refs.items():
		for label in references.data: owners.setdefault(label, set()).add(owner)
	lines = assembly.splitlines()
	sizes = {}
	for i, line in enumerate(lines):
		match = re.fullmatch(r'(wl_constant_\d+):', line.strip(), re.I)
		if not match: continue
		label = match.group(1).lower()
		size = 0
		for following in lines[i + 1:]:
			code = following.split(';', 1)[0].strip()
			if not code: continue
			byte = re.fullmatch(r'\.byte\s+(\$[0-9a-fA-F]{2}(?:\s*,\s*\$[0-9a-fA-F]{2})*)', code, re.I)
			if not byte: break
			size += len(byte.group(1).split(','))
		if size: sizes[label] = size
	result = {}
	for symbol, label in eligible.items():
		label = label.lower()
		uses = owners.get(label, set())
		if symbol not in invalid and uses and uses <= unsplit_functions and label in sizes:
			result[label] = (tuple(sorted(uses)), sizes[label])
	return result


def local_constant_arrays(generator, assembly, unsplit_functions):
	"""Return eligible arrays that have exactly one emitted function owner."""
	result = {}
	for label, (owners, size) in constant_array_owners(generator, assembly, unsplit_functions).items():
		if len(owners) == 1: result.setdefault(owners[0], []).append((label, size))
	return {name: tuple(sorted(items)) for name, items in result.items()}


def group_constant_arrays(array_owners, movable_functions):
	"""Build co-location options for overlapping array owner sets."""
	arrays = {label: (frozenset(owners), size) for label, (owners, size) in array_owners.items()
		if owners and set(owners) <= movable_functions}
	groups = {owners for owners, _ in arrays.values()}
	pending = list(groups)
	while pending:
		current = pending.pop()
		for other in tuple(groups):
			if not current & other: continue
			combined = current | other
			if combined not in groups:
				groups.add(combined)
				pending.append(combined)
	return {tuple(sorted(owners)): tuple(sorted((label, size) for label, (uses, size) in arrays.items() if uses <= owners))
		for owners in groups}


def fit_constant_arrays(data, capacity):
	"""Select the greatest total array size that fits beside a code group."""
	if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 0:
		raise ValueError('invalid constant-array capacity')
	items = list(data)
	if len({name for name, _ in items}) != len(items): raise ValueError('duplicate constant-array label')
	if any(not isinstance(name, str) or not name or not isinstance(size, int) or isinstance(size, bool) or size < 1
		for name, size in items): raise ValueError('invalid constant-array size')
	choices = {0: ()}
	for name, size in sorted(items):
		for total, selected in tuple(choices.items()):
			new_total = total + size
			if new_total <= capacity and new_total not in choices:
				choices[new_total] = selected + ((name, size),)
	return choices[max(choices)]


def segment_local_data(assembly, data_by_function):
	"""Append selected constant arrays to their owning function segments."""
	lookup = {label: function for function, items in data_by_function.items() for label, _ in items}
	seen = set()
	lines = assembly.splitlines()
	result = []
	i = 0
	while i < len(lines):
		label = lines[i].strip().lower().removesuffix(':')
		if label not in lookup or lines[i].strip()[-1:] != ':':
			result.append(lines[i]); i += 1; continue
		result.extend((f'.segment "{lookup[label].upper()}"', lines[i]))
		seen.add(label)
		i += 1
		while i < len(lines) and re.fullmatch(r'\s*\.byte\s+\$[0-9a-fA-F]{2}(?:\s*,\s*\$[0-9a-fA-F]{2})*\s*', lines[i], re.I):
			result.append(lines[i]); i += 1
		result.append('.segment "CODE"')
	if seen != lookup.keys(): raise ValueError('bank-local data label missing from assembly')
	return '\n'.join(result) + '\n'
