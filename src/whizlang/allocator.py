# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Allocate WhizLang variables in the initial BIOS-compatible RAM ranges."""

import argparse
import json
import re
import sys
from pathlib import Path

try:
	from .semantic import SemanticError, canonical
	from .parser import parse_file
	from .typecheck import analyze, analyze_tree
	from .optimizer import optimize, unknown_assembly
except ImportError:
	from semantic import SemanticError, canonical
	from parser import parse_file
	from typecheck import analyze, analyze_tree
	from optimizer import optimize, unknown_assembly

ZERO_PAGE = (
	(0x004, 0x005), (0x016, 0x017), (0x020, 0x020),
	(0x024, 0x025), (0x02C, 0x02D), (0x034, 0x035), (0x03C, 0x03D),
	(0x044, 0x045), (0x04C, 0x04D), (0x054, 0x055), (0x05C, 0x05D),
	(0x064, 0x065), (0x06C, 0x06D), (0x074, 0x075), (0x07C, 0x07D),
	(0x084, 0x085), (0x08C, 0x08D), (0x094, 0x095), (0x09C, 0x09D),
	(0x0A9, 0x0FF),
)
GENERAL = ((0x200, 0x2FF), (0x3C8, 0x3FF))
SIZES = {'u8': 1, 's8': 1, 'p8': 1, 'c8': 1, 'b8': 1, 'f8': 1,
	'u16': 2, 's16': 2, 'p16': 2, 'bcd24': 3, 'tile': 16, 'glyph': 8, 'sprite': 64}


def plan_multi_sprite_bank(tree, layout_uses):
	"""Mark named mutable sprites that share a bank and describe its reservation."""
	declarations, parameters = [], set()
	def visit(value):
		if isinstance(value, dict):
			if value.get('kind') == 'function':
				parameters.update(param['symbol'] for param in value['parameters'])
			if value.get('kind') == 'declaration' and value.get('symbol'):
				declarations.append(value)
			for child in value.values(): visit(child)
		elif isinstance(value, list):
			for child in value: visit(child)
	visit(tree)
	sprites = [d for d in declarations if d['symbol'] not in parameters
		and canonical(d.get('type')) == 'sprite' and not d.get('constant')
		and 'bank' in layout_uses.get(d['symbol'], set())]
	if len(sprites) <= 1: return {}, None
	indices = {}
	for index, decl in enumerate(sprites):
		decl['bank_storage'] = True
		indices[decl['symbol']] = index
	node = {'name': 'writable graphics bank', 'symbol': 'writable_graphics_bank',
		'modifiers': ['zeropage'] if any('zeropage' in d['modifiers'] for d in sprites) else [],
		'location': sprites[0]['location']}
	return indices, (node, len(sprites) * 4)


def collection_limit(tree):
	"""Conservatively bound collection lengths in analyzed source code."""
	parameters = set()
	def find_parameters(value):
		if isinstance(value, dict):
			if value.get('kind') == 'function':
				parameters.update(p['symbol'] for p in value['parameters'] if canonical(p['type']) in ('arr', 'str'))
			for child in value.values(): find_parameters(child)
		elif isinstance(value, list):
			for child in value: find_parameters(child)
	find_parameters(tree)
	maximum = 0
	unknown = False
	def visit(value):
		nonlocal maximum, unknown
		if isinstance(value, dict):
			kind = value.get('kind')
			if kind == 'literal' and value.get('type') == 'string':
				maximum = max(maximum, len(value['value']))
			elif kind == 'declaration' and canonical(value['type']) == 'arr':
				initial = value.get('value') or {}
				if initial.get('kind') == 'list': maximum = max(maximum, len(initial['items']))
			elif kind == 'asm':
				if unknown_assembly(value['body']): unknown = True
				parameter_names = [name for name, symbol in value.get('bindings', {}).items() if symbol in parameters]
				for line in value['body'].splitlines():
					code = line.split(';', 1)[0]
					code = re.sub(r'^\s*(?:[.@A-Za-z_][\w.@]*)?\s*:\s*', '', code)
					for name in parameter_names:
						if re.search(r'^\s*(?:sta|stx|sty|inc|dec|asl|lsr|rol|ror)\s+' + re.escape(name) + r'\b', code, re.IGNORECASE):
							unknown = True
			for child in value.values(): visit(child)
		elif isinstance(value, list):
			for child in value: visit(child)
	visit(tree)
	return 255 if unknown else min(maximum, 255)


class AllocationError(SemanticError):
	"""Storage cannot be sized or placed under the current allocation policy."""


class Allocator:
	def __init__(self, max_collection_length=None):
		self.max_collection_length = max_collection_length
		self.used = set()
		self.entries = []
		self.pending = []
		self.slot_owners = {}
		self.conflicts = {}
		self.exclusive_slots = set()
		self.parameter_functions = {}
		self.slot_functions = {}
		self.declarations = {}

	def analyze_calls(self, tree):
		"""Find functions that may have live parameter and temporary slots at once."""
		functions = {}
		def collect(value):
			if isinstance(value, dict):
				if value.get('kind') == 'function': functions[value['symbol']] = value
				for child in value.values(): collect(child)
			elif isinstance(value, list):
				for child in value: collect(child)
		collect(tree)
		for symbol, function in functions.items():
			for param in function['parameters']:
				self.parameter_functions[param['symbol']] = symbol
				self.slot_functions[param['symbol']] = symbol
		def collect_temps(value, owner=None):
			if isinstance(value, dict):
				if value.get('kind') == 'function': owner = value['symbol']
				if value.get('kind') == 'declaration' and 'temp' in value.get('modifiers', []):
					self.slot_functions[value['symbol']] = owner
				for child in value.values(): collect_temps(child, owner)
			elif isinstance(value, list):
				for child in value: collect_temps(child, owner)
		collect_temps(tree)
		edges = {symbol: set() for symbol in functions}
		unknown = set()
		top_level_unknown = False
		def scan(value, owner=None):
			nonlocal top_level_unknown
			if isinstance(value, dict):
				kind = value.get('kind')
				if kind == 'function': owner = value['symbol']
				elif kind == 'call':
					target = value['callee'].get('symbol')
					if target in functions:
						if owner is not None: edges[owner].add(target)
						for argument, parameter in zip(value['arguments'], functions[target]['parameters']):
							if canonical(parameter['type']) not in ('str', 'arr', 'tile', 'glyph', 'sprite', 'bitmap'): continue
							while argument.get('kind') == 'index': argument = argument['base']
							symbol = argument.get('symbol')
							if symbol in self.slot_functions: self.exclusive_slots.add(symbol)
				elif kind == 'unary' and value.get('operator') == '@':
					operand = value['operand']
					while operand.get('kind') == 'index': operand = operand['base']
					symbol = operand.get('symbol')
					if symbol in self.slot_functions: self.exclusive_slots.add(symbol)
				elif kind == 'index' and value.get('access') in ('plane_zero', 'plane_one'):
					operand = value['base']
					while operand.get('kind') == 'index': operand = operand['base']
					symbol = operand.get('symbol')
					if symbol in self.slot_functions: self.exclusive_slots.add(symbol)
				elif kind == 'asm':
					if unknown_assembly(value['body']):
						if owner is None: top_level_unknown = True
						else: unknown.add(owner)
					for line in value['body'].splitlines():
						code = line.split(';', 1)[0]
						for name, symbol in value.get('bindings', {}).items():
							if symbol not in self.slot_functions: continue
							word = re.escape(name)
							if (re.search(r'#[^;]*\b' + word + r'\b', code, re.IGNORECASE) or
								(re.search(r'\.(?:byte|word|addr|dword)\b', code, re.IGNORECASE) and
								 re.search(r'\b' + word + r'\b', code, re.IGNORECASE))):
								self.exclusive_slots.add(symbol)
				for child in value.values(): scan(child, owner)
			elif isinstance(value, list):
				for child in value: scan(child, owner)
		scan(tree)
		for symbol in unknown: edges[symbol].update(functions)
		for symbol in functions:
			seen, pending = set(), list(edges[symbol])
			while pending:
				other = pending.pop()
				if other in seen: continue
				seen.add(other)
				pending.extend(edges[other] - seen)
			self.conflicts[symbol] = set(functions) if top_level_unknown else seen

	def place_reusable(self, node, size, category):
		owner = self.slot_functions[node['symbol']]
		ranges = ZERO_PAGE if 'zeropage' in node['modifiers'] else ZERO_PAGE + GENERAL
		for start, end in ranges:
			for address in range(start, end - size + 2):
				overlaps = set()
				for byte in range(address, address + size):
					owners = self.slot_owners.get(byte, set())
					if byte in self.used and not owners: break
					if any(other == owner or other in self.conflicts[owner] or owner in self.conflicts[other]
						or node['symbol'] in self.exclusive_slots or symbol in self.exclusive_slots
						for other, symbol in owners): break
					overlaps.update(symbol for _, symbol in owners)
				else:
					self.used.update(range(address, address + size))
					for byte in range(address, address + size):
						self.slot_owners.setdefault(byte, set()).add((owner, node['symbol']))
					entry = {'name': node['name'], 'symbol': node['symbol'], 'category': category,
						'address': address, 'size': size, 'location': node['location'], 'function': owner}
					if overlaps: entry['shared_with'] = sorted(overlaps)[0]
					self.entries.append(entry)
					return entry
		self.fail(node, f"no contiguous RAM block of {size} bytes for '{node['name']}'")

	def fail(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise AllocationError(f"{prefix}{message} at line {loc['line']}, column {loc['column']}")

	def size(self, node, active=None):
		type_name = canonical(node['type'])
		if type_name in SIZES:
			return SIZES[type_name]
		value = node.get('value')
		if type_name == 'bitmap':
			if value and value['kind'] == 'bitmap':
				return 2 + 2 * (value['width'] // 8) * value['height']
			if value and value['kind'] == 'name':
				active = set() if active is None else active
				if node['symbol'] in active: self.fail(node, 'circular bitmap initializer')
				if value['symbol'] in self.parameter_functions: self.fail(value, 'bitmap initializer requires known dimensions')
				active.add(node['symbol'])
				try: return self.size(self.declarations[value['symbol']], active)
				finally: active.remove(node['symbol'])
			self.fail(node, 'bitmap requires known dimensions')
		if type_name in ('str', 'arr') and value and value['kind'] == 'conversion' and value.get('collection_conversion'):
			value = value['value']
			if value.get('symbol') in self.parameter_functions: return self.max_collection_length + 1
		if type_name in ('str', 'arr') and value and value['kind'] == 'name':
			active = set() if active is None else active
			symbol = node['symbol']
			if symbol in active: self.fail(node, f"circular collection initializer for '{node['name']}'")
			active.add(symbol)
			try:
				other = self.declarations[value['symbol']]
				if value['symbol'] in self.parameter_functions:
					self.fail(value, 'collection initializer requires a known capacity; parameter capacity is unknown')
				return self.size(other, active)
			finally: active.remove(symbol)
		if type_name == 'str':
			if not value or value['kind'] != 'literal' or value['type'] != 'string':
				self.fail(node, f"string '{node['name']}' requires a string literal to determine capacity")
			length = len(value['value'])
			if length > 255: self.fail(node, 'string exceeds 255 characters')
			return length + 1
		if type_name == 'arr':
			element = canonical(node['element_type'])
			if element not in SIZES:
				self.fail(node, f"array element type '{element}' has no supported fixed size")
			if not value or value['kind'] != 'list':
				self.fail(node, f"array '{node['name']}' requires an initializer to determine its size")
			if len(value['items']) > 255: self.fail(node, 'array exceeds 255 elements')
			return 1 + len(value['items']) * SIZES[element]
		self.fail(node, f"unsupported storage type '{type_name}'")

	def collect(self, body):
		for node in body:
			kind = node['kind']
			if kind == 'declaration' and node['constant'] and ('zeropage' in node['modifiers'] or 'temp' in node['modifiers']):
				self.fail(node, 'constant cannot use RAM allocation modifiers')
			if kind == 'declaration' and not node['constant'] and not node.get('bank_storage'):
				self.pending.append((node, self.size(node), 'variable'))
			elif kind == 'function':
				for param in node['parameters']:
					if param.get('unused') or param.get('bank_selector_only'): continue
					kind_name = canonical(param['type'])
					if param.get('reference') or kind_name in ('str', 'arr'):
						size = 2
					else:
						size = self.size(param)
					self.pending.append((param, size, 'parameter'))
				self.collect(node['body'])
			elif kind == 'if':
				for branch in node['branches']: self.collect(branch['body'])
				if node['else'] is not None: self.collect(node['else'])
			elif kind in ('while', 'for'):
				if kind == 'for':
					self.pending.append(({'name': node['iterator'], 'symbol': node['iterator_symbol'],
						'modifiers': [], 'location': node['location']}, SIZES.get(node.get('iterator_type', 'u8'), 1), 'iterator'))
				self.collect(node['body'])

	def place(self, node, size, category):
		zp = 'zeropage' in node['modifiers']
		ranges = ZERO_PAGE if zp else ZERO_PAGE + GENERAL
		for start, end in ranges:
			for address in range(start, end - size + 2):
				if all(i not in self.used for i in range(address, address + size)):
					self.used.update(range(address, address + size))
					entry = {'name': node['name'], 'symbol': node['symbol'], 'category': category,
						'address': address, 'size': size, 'location': node['location']}
					self.entries.append(entry)
					return entry
		self.fail(node, f"no contiguous {'zero-page ' if zp else ''}RAM block of {size} bytes for '{node['name']}'")

	def place_planar_bank(self, node, slots):
		"""Reserve two non-overlapping, contiguous eight-byte-per-slot planes."""
		if not isinstance(slots, int) or not 1 <= slots <= 256:
			self.fail(node, 'graphics bank must contain between 1 and 256 selector slots')
		previous_used = set(self.used)
		previous_count = len(self.entries)
		try:
			planes = []
			for plane in range(2):
				entry = dict(node, name=f"{node['name']} plane {plane}",
					symbol=f"{node['symbol']}_plane_{plane}")
				planes.append(self.place(entry, slots * 8, 'graphics_bank'))
			return tuple(planes)
		except AllocationError:
			self.used = previous_used
			del self.entries[previous_count:]
			raise

	def add_fields(self, node, address, parent):
		value = node.get('value')
		if not value or value['kind'] != 'list': return
		type_name = canonical(node['type'])
		if type_name == 'f8':
			if len(value['items']) > 8: self.fail(node, 'bitfield exceeds eight named bits')
			for bit, field in enumerate(value['items']):
				self.entries.append({'name': field['name'], 'symbol': field['symbol'], 'category': 'bit',
					'address': address, 'size': 1, 'field_index': bit, 'parent': parent, 'location': field['location']})

	def allocate(self, tree, planar_bank=None):
		if self.max_collection_length is None: self.max_collection_length = collection_limit(tree)
		tree = optimize(tree)
		if planar_bank is None:
			try:
				from .graphics_usage import graphics_layout_uses
			except ImportError:
				from graphics_usage import graphics_layout_uses
			_, planar_bank = plan_multi_sprite_bank(tree, graphics_layout_uses(tree, {}))
		def collect_declarations(value):
			if isinstance(value, dict):
				if value.get('kind') == 'declaration' and value.get('symbol'):
					self.declarations[value['symbol']] = value
				for child in value.values(): collect_declarations(child)
			elif isinstance(value, list):
				for child in value: collect_declarations(child)
		collect_declarations(tree)
		self.analyze_calls(tree)
		self.collect(tree['body'])
		# Allocate constrained declarations first, then any graphics bank, then the rest.
		ordered = sorted(self.pending, key=lambda item: 'zeropage' not in item[0]['modifiers'])
		bank_placed = False
		for node, size, category in ordered:
			if planar_bank and not bank_placed and 'zeropage' not in node['modifiers']:
				self.place_planar_bank(*planar_bank)
				bank_placed = True
			is_temp = category == 'variable' and 'temp' in node['modifiers']
			if category == 'parameter' or (is_temp and self.slot_functions.get(node['symbol']) is not None):
				entry = self.place_reusable(node, size, category)
			else:
				entry = self.place(node, size, category)
			if category == 'variable': self.add_fields(node, entry['address'], node['symbol'])
		if planar_bank and not bank_placed: self.place_planar_bank(*planar_bank)
		banked = [decl for decl in self.declarations.values() if decl.get('bank_storage')]
		if banked:
			bases = {entry['symbol']: entry['address'] for entry in self.entries if entry['category'] == 'graphics_bank'}
			for index, decl in enumerate(banked):
				self.entries.append({'name': decl['name'], 'symbol': decl['symbol'], 'category': 'graphics_asset',
					'address': bases['writable_graphics_bank_plane_0'] + index * 32,
					'plane_one_address': bases['writable_graphics_bank_plane_1'] + index * 32,
					'size': 64, 'selector': index * 4, 'location': decl['location']})
		return self.entries


def allocate(source):
	tree, warnings = analyze(source)
	return Allocator().allocate(tree), warnings


def main():
	cli = argparse.ArgumentParser(description='Allocate initial WhizLang RAM and print a JSON map.')
	cli.add_argument('source', type=Path)
	args = cli.parse_args()
	try:
		tree, warnings = analyze_tree(parse_file(args.source))
		allocations = Allocator().allocate(tree)
		for warning in warnings: print(f'warning: {warning}', file=sys.stderr)
		formatted = [{**entry, 'address': f"${entry['address']:04X}",
			**({'plane_one_address': f"${entry['plane_one_address']:04X}"} if 'plane_one_address' in entry else {})}
			for entry in allocations]
		print(json.dumps({'allocations': formatted}, indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
