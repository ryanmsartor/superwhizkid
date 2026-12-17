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

ZERO_PAGE = ((0x004, 0x005), (0x016, 0x017), (0x020, 0x020), (0x0A9, 0x0FF))
GENERAL = ((0x200, 0x2FF), (0x3C8, 0x3FF))
SIZES = {'u8': 1, 's8': 1, 'p8': 1, 'c8': 1, 'b8': 1, 'f8': 1,
	'u16': 2, 's16': 2, 'p16': 2, 'tile': 16, 'glyph': 8}


class AllocationError(SemanticError):
	"""Storage cannot be sized or placed under the current allocation policy."""


class Allocator:
	def __init__(self):
		self.used = set()
		self.entries = []
		self.pending = []
		self.temps = {}
		self.parameter_owners = {}
		self.conflicts = {}
		self.exclusive_parameters = set()
		self.parameter_functions = {}
		self.declarations = {}

	def analyze_calls(self, tree):
		"""Find functions that may have live parameters at the same time."""
		functions = {}
		def collect(value):
			if isinstance(value, dict):
				if value.get('kind') == 'function': functions[value['symbol']] = value
				for child in value.values(): collect(child)
			elif isinstance(value, list):
				for child in value: collect(child)
		collect(tree)
		for symbol, function in functions.items():
			for param in function['parameters']: self.parameter_functions[param['symbol']] = symbol
		edges = {symbol: set() for symbol in functions}
		unknown = set()
		top_level_unknown = False
		def scan(value, owner=None):
			nonlocal top_level_unknown
			if isinstance(value, dict):
				kind = value.get('kind')
				if kind == 'function': owner = value['symbol']
				elif kind == 'call' and owner is not None:
					target = value['callee'].get('symbol')
					if target in functions: edges[owner].add(target)
				elif kind == 'unary' and value.get('operator') == '@':
					operand = value['operand']
					if operand.get('access') in ('lo', 'hi') and operand['base']['kind'] == 'name': operand = operand['base']
					symbol = operand.get('symbol')
					if symbol in self.parameter_functions: self.exclusive_parameters.add(symbol)
				elif kind == 'asm':
					if unknown_assembly(value['body']):
						if owner is None: top_level_unknown = True
						else: unknown.add(owner)
					if owner is not None:
						for line in value['body'].splitlines():
							code = line.split(';', 1)[0]
							for param in functions[owner]['parameters']:
								name = re.escape(param['name'])
								if (re.search(r'#[^;]*\b' + name + r'\b', code, re.IGNORECASE) or
									(re.search(r'\.(?:byte|word|addr|dword)\b', code, re.IGNORECASE) and
									 re.search(r'\b' + name + r'\b', code, re.IGNORECASE))):
									self.exclusive_parameters.add(param['symbol'])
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

	def place_parameter(self, node, size):
		owner = self.parameter_functions[node['symbol']]
		ranges = ZERO_PAGE if 'zeropage' in node['modifiers'] else ZERO_PAGE + GENERAL
		for start, end in ranges:
			for address in range(start, end - size + 2):
				overlaps = set()
				for byte in range(address, address + size):
					owners = self.parameter_owners.get(byte, set())
					if byte in self.used and not owners: break
					if any(other == owner or other in self.conflicts[owner] or owner in self.conflicts[other]
						or node['symbol'] in self.exclusive_parameters or symbol in self.exclusive_parameters
						for other, symbol in owners): break
					overlaps.update(symbol for _, symbol in owners)
				else:
					self.used.update(range(address, address + size))
					for byte in range(address, address + size):
						self.parameter_owners.setdefault(byte, set()).add((owner, node['symbol']))
					entry = {'name': node['name'], 'symbol': node['symbol'], 'category': 'parameter',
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
		if type_name in ('str', 'arr') and value and value['kind'] == 'conversion' and value.get('collection_conversion'):
			value = value['value']
			if value.get('symbol') in self.parameter_functions: return 256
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
			if kind == 'declaration' and not node['constant']:
				self.pending.append((node, self.size(node), 'variable'))
			elif kind == 'function':
				for param in node['parameters']:
					if param.get('unused'): continue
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

	def add_fields(self, node, address, parent):
		value = node.get('value')
		if not value or value['kind'] != 'list': return
		type_name = canonical(node['type'])
		if type_name == 'f8':
			if len(value['items']) > 8: self.fail(node, 'bitfield exceeds eight named bits')
			for bit, field in enumerate(value['items']):
				self.entries.append({'name': field['name'], 'symbol': field['symbol'], 'category': 'bit',
					'address': address, 'size': 1, 'field_index': bit, 'parent': parent, 'location': field['location']})

	def allocate(self, tree):
		tree = optimize(tree)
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
		# Allocate constrained declarations first, independently of source order.
		for node, size, category in sorted(self.pending, key=lambda item: 'zeropage' not in item[0]['modifiers']):
			is_temp = category == 'variable' and 'temp' in node['modifiers']
			key = node['name'].lower()
			if is_temp and key in self.temps:
				entry = self.temps[key]
				if entry['size'] != size:
					self.fail(node, f"same-named temporary '{node['name']}' has incompatible storage size")
				if 'zeropage' in node['modifiers'] and entry['address'] > 0xFF:
					self.fail(node, f"same-named temporary '{node['name']}' requires zero page")
				self.entries.append({'name': node['name'], 'symbol': node['symbol'], 'category': category,
					'address': entry['address'], 'size': size, 'location': node['location'], 'shared_with': entry['symbol']})
			elif category == 'parameter':
				entry = self.place_parameter(node, size)
			else:
				entry = self.place(node, size, category)
				if is_temp: self.temps[key] = entry
			if category == 'variable': self.add_fields(node, entry['address'], node['symbol'])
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
		formatted = [{**entry, 'address': f"${entry['address']:04X}"} for entry in allocations]
		print(json.dumps({'allocations': formatted}, indent=2))
	except (OSError, UnicodeError, ValueError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__':
	main()
