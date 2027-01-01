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

PERMANENT_BIOS_RAM = set(range(0x00A, 0x016))
BIOS_RAM = {
	0xF000: set(range(0x015, 0x016)),
	0xF003: {0x00B},
	0xF006: {0x00B},
	0xF009: {0x00B},
	0xF00C: {0x015, 0x01E},
	0xF00F: set(range(0x015, 0x016)) | set(range(0x018, 0x01E)) | {0x0A8},
	0xF012: {0x000, 0x001, 0x015} | set(range(0x018, 0x01C)),
	0xF015: set(range(0x000, 0x004)) | {0x015} | set(range(0x018, 0x020)),
	0xF018: set(range(0x000, 0x004)) | set(range(0x006, 0x00A)) | set(range(0x018, 0x01C)),
	0xF01B: {0x000, 0x001, 0x015} | set(range(0x018, 0x01B)),
	0xF01E: (set(range(0x000, 0x004)) | set(range(0x006, 0x00A)) |
		{0x015} | set(range(0x018, 0x01C))),
	0xF021: {0x000, 0x001, 0x015},
	0xF024: {0x023 + 8 * record for record in range(16)} |
		{0x028 + 8 * record for record in range(16)},
	0xF027: (set(range(0x006, 0x00A)) | {0x015} |
		set(range(0x021, 0x0A1)) -
		{0x024 + 8 * record for record in range(16)} -
		{0x025 + 8 * record for record in range(16)} |
		set(range(0x300, 0x3C8))),
	0xF02A: set(range(0x018, 0x01B)) | set(range(0x01C, 0x01E)) | {0x0A8},
	0xF02D: {0x015, 0x0A8} | set(range(0x018, 0x01B)) | set(range(0x01C, 0x01E)),
	0xF030: {0x012, 0x013, 0x014},
	0xF033: set(range(0x0A1, 0x0A8)),
}
BIOS_CALLS = re.compile(r'\bjsr\s+\$f0(?:(?:00)|(?:03)|(?:06)|(?:09)|(?:0c)|(?:0f)|'
	r'(?:12)|(?:15)|(?:18)|(?:1b)|(?:1e)|(?:21)|(?:24)|(?:27)|(?:2a)|(?:2d)|(?:30)|'
	r'(?:33))\b', re.IGNORECASE)
ASSEMBLY_ADDRESS = re.compile(r'(?<![#\w])\$([0-9a-f]+)\b', re.IGNORECASE)

COMPOSITOR_SMALL_CALLS = {
	'init_small_object', 'move_small_object', 'enable_small_object_bg_composition',
	'disable_small_object_composition', 'disable_small_object_bg_composition',
}
COMPOSITOR_LARGE_CALLS = {
	'init_large_object', 'move_large_object', 'enable_large_object_bg_composition',
	'disable_large_object_composition', 'disable_large_object_bg_composition',
}


def contiguous_ranges(addresses):
	"""Convert inclusive allocation candidates into contiguous inclusive ranges."""
	if not addresses: return ()
	addresses = sorted(addresses)
	ranges = []
	start = previous = addresses[0]
	for address in addresses[1:]:
		if address != previous + 1:
			ranges.append((start, previous))
			start = address
		previous = address
	ranges.append((start, previous))
	return tuple(ranges)


def _walk_nodes(value, visit):
	if isinstance(value, dict):
		visit(value)
		for child in value.values(): _walk_nodes(child, visit)
	elif isinstance(value, list):
		for child in value: _walk_nodes(child, visit)


def reachable_functions(tree):
	"""Find functions reachable from top-level code or interrupt handlers."""
	functions = {}
	_walk_nodes(tree, lambda node: functions.__setitem__(node['symbol'], node)
		if node.get('kind') == 'function' and node.get('symbol') else None)
	reachable = {symbol for symbol, function in functions.items()
		if function.get('interrupt') in ('irq', 'nmi')}
	pending = list(reachable)

	def scan_calls(value):
		if isinstance(value, dict):
			if value.get('kind') == 'function':
				return
			if value.get('kind') == 'call':
				target = value.get('callee', {}).get('symbol')
				if target in functions:
					pending.append(target)
			for child in value.values(): scan_calls(child)
		elif isinstance(value, list):
			for child in value: scan_calls(child)

	for node in tree['body']:
		if node.get('kind') != 'function':
			scan_calls(node)

	while pending:
		symbol = pending.pop()
		if symbol in reachable: continue
		reachable.add(symbol)
		scan_calls(functions[symbol].get('body', []))
	return reachable


def bios_allocation_ranges(tree):
	"""Return RAM candidates after reserving only reachable BIOS service workspace."""
	reserved = set(PERMANENT_BIOS_RAM)
	unknown = False
	reachable = reachable_functions(tree)

	constants = {}
	def collect_constants(value):
		if isinstance(value, dict):
			if value.get('kind') == 'declaration' and value.get('constant') and value.get('symbol'):
				constants[value['symbol']] = value
			for child in value.values(): collect_constants(child)
		elif isinstance(value, list):
			for child in value: collect_constants(child)
	collect_constants(tree)

	small_slots = set()
	large_slots = set()
	unknown_small_slots = False
	unknown_large_slots = False
	f027_reachable = False

	def constant_index(argument):
		if argument is None: return None
		if argument.get('kind') == 'literal':
			value = argument.get('value')
			return value if isinstance(value, int) and 0 <= value <= 7 else None
		symbol = argument.get('symbol')
		if symbol in constants:
			value = constants[symbol].get('value')
			if value and value.get('kind') == 'literal':
				number = value.get('value')
				return number if isinstance(number, int) and 0 <= number <= 7 else None
		return None

	def record_compositor_calls(value):
		nonlocal unknown_small_slots, unknown_large_slots
		if isinstance(value, dict):
			kind = value.get('kind')
			if kind == 'function':
				symbol = value.get('symbol')
				if symbol not in reachable:
					return
				for child in value.get('body', []): record_compositor_calls(child)
				return
			if kind == 'call':
				name = value.get('callee', {}).get('name', '').lower()
				if name in COMPOSITOR_SMALL_CALLS or name in COMPOSITOR_LARGE_CALLS:
					index = constant_index(value.get('arguments', [None])[0])
					if name in COMPOSITOR_SMALL_CALLS:
						if index is None: unknown_small_slots = True
						else: small_slots.add(index)
					else:
						if index is None: unknown_large_slots = True
						else: large_slots.add(index)
			for child in value.values(): record_compositor_calls(child)
		elif isinstance(value, list):
			for child in value: record_compositor_calls(child)

	record_compositor_calls(tree)

	def scan(value):
		nonlocal unknown, f027_reachable, unknown_small_slots, unknown_large_slots
		if isinstance(value, dict):
			kind = value.get('kind')
			if kind == 'function':
				if value.get('symbol') not in reachable:
					return
				for child in value.get('body', []): scan(child)
				return
			if kind == 'asm':
				body = value.get('body', '')
				unknown = unknown or unknown_assembly(body)
				for line in body.splitlines():
					code = line.split(';', 1)[0]
					operand = code.partition(' ')[2]
					indirect = re.search(r'\(\s*\$([0-9a-f]+)\s*[,)]', operand, re.IGNORECASE)
					indexed = re.search(r',\s*[xy]\b', operand, re.IGNORECASE)
					if not re.match(r'^\s*(?:jsr|jmp|b(?:cc|cs|eq|mi|ne|pl|vc|vs|ra))\b', code,
							re.IGNORECASE):
						for match in ASSEMBLY_ADDRESS.finditer(operand):
							prefix = operand[:match.start()].rstrip()
							if prefix.endswith(('#', '#<', '#>')): continue
							address = int(match.group(1), 16)
							if address >= 0x2000: continue
							physical = address & 0x3FF
							if indexed and not indirect:
								small_record = any(
									base <= address < base + 8
									for base in (0x061 + 8 * record for record in range(8)))
								large_record = any(
									base <= address < base + 8
									for base in (0x021 + 8 * record for record in range(8)))
								if small_record:
									if unknown_small_slots or not small_slots:
										reserved.update((address + offset) & 0x3FF
											for offset in range(256))
									else:
										for record in small_slots:
											base = 0x061 + 8 * record
											reserved.update(address for address in range(base, base + 8)
												if address - base not in (3, 4))
								elif large_record:
									if unknown_large_slots or not large_slots:
										reserved.update((address + offset) & 0x3FF
											for offset in range(256))
									else:
										for record in large_slots:
											base = 0x021 + 8 * record
											reserved.update(address for address in range(base, base + 8)
												if address - base not in (3, 4))
								else:
									reserved.update((address + offset) & 0x3FF
										for offset in range(256))
							else:
								reserved.add(physical)
								if indirect and int(indirect.group(1), 16) == address:
									reserved.add((physical + 1) & 0xFF if physical < 0x100
										else (physical + 1) & 0x3FF)
					for match in BIOS_CALLS.finditer(code):
						service = int(match.group().split('$', 1)[1], 16)
						if service == 0xF027:
							f027_reachable = True
							reserved.update(set(range(0x006, 0x00A)) | {0x015})
							reserved.update(range(0x300, 0x3C8))
						else:
							reserved.update(BIOS_RAM[service])
			for child in value.values(): scan(child)
		elif isinstance(value, list):
			for child in value: scan(child)

	scan(tree)

	if f027_reachable:
		prove_small = not unknown_small_slots
		prove_large = not unknown_large_slots
		if not small_slots and not large_slots:
			prove_small = prove_large = False
		if not prove_small:
			small_slots = set(range(8))
		if not prove_large:
			large_slots = set(range(8))
		for record in small_slots:
			base = 0x061 + 8 * record
			reserved.update(address for address in range(base, base + 8)
				if address - base not in (3, 4))
		for record in large_slots:
			base = 0x021 + 8 * record
			reserved.update(address for address in range(base, base + 8)
				if address - base not in (3, 4))
	if unknown:
		for addresses in BIOS_RAM.values(): reserved.update(addresses)
	zero_page = contiguous_ranges(set(range(0x000, 0x100)) - reserved)
	general = contiguous_ranges(
		set(range(0x200, 0x400)) - reserved)
	return zero_page, general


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
	def __init__(self, max_collection_length=None, reserve_compiler_scratch=False):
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
		self.zero_page = ZERO_PAGE
		self.general = GENERAL
		self.reserve_compiler_scratch = reserve_compiler_scratch
		self.compiler_scratch = None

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
		ranges = self.zero_page if 'zeropage' in node['modifiers'] else self.zero_page + self.general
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
		ranges = self.zero_page if zp else self.zero_page + self.general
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
		self.zero_page, self.general = bios_allocation_ranges(tree)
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
		scratch_placed = not self.reserve_compiler_scratch
		for node, size, category in ordered:
			if not scratch_placed and 'zeropage' not in node['modifiers']:
				scratch = {'name': 'compiler scratch', 'symbol': 'internal',
					'modifiers': ['zeropage'], 'location': {'line': 1, 'column': 1}}
				self.compiler_scratch = self.place(scratch, 2, 'internal')['address']
				scratch_placed = True
			if planar_bank and not bank_placed and 'zeropage' not in node['modifiers']:
				self.place_planar_bank(*planar_bank)
				bank_placed = True
			is_temp = category == 'variable' and 'temp' in node['modifiers']
			if category == 'parameter' or (is_temp and self.slot_functions.get(node['symbol']) is not None):
				entry = self.place_reusable(node, size, category)
			else:
				entry = self.place(node, size, category)
			if category == 'variable': self.add_fields(node, entry['address'], node['symbol'])
		if not scratch_placed:
			scratch = {'name': 'compiler scratch', 'symbol': 'internal',
				'modifiers': ['zeropage'], 'location': {'line': 1, 'column': 1}}
			self.compiler_scratch = self.place(scratch, 2, 'internal')['address']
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
