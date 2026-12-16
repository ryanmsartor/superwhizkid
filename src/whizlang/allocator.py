# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Allocate WhizLang variables in the initial BIOS-compatible RAM ranges."""

import argparse
import json
import sys
from pathlib import Path

try:
	from .semantic import SemanticError, canonical
	from .parser import parse_file
	from .typecheck import analyze, analyze_tree
except ImportError:
	from semantic import SemanticError, canonical
	from parser import parse_file
	from typecheck import analyze, analyze_tree

ZERO_PAGE = ((0x004, 0x005), (0x016, 0x017), (0x020, 0x020), (0x0A9, 0x0FF))
GENERAL = ((0x200, 0x2FF), (0x3C8, 0x3FF))
SIZES = {'u8': 1, 's8': 1, 'p8': 1, 'c8': 1, 'b8': 1, 'f8': 1,
	'u16': 2, 's16': 2, 'p16': 2, 'tile': 16}


class AllocationError(SemanticError):
	"""Storage cannot be sized or placed under the current allocation policy."""


class Allocator:
	def __init__(self):
		self.used = set()
		self.entries = []
		self.pending = []
		self.temps = {}

	def fail(self, node, message):
		loc = node.get('location', {'line': 1, 'column': 1})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise AllocationError(f"{prefix}{message} at line {loc['line']}, column {loc['column']}")

	def size(self, node):
		type_name = canonical(node['type'])
		if type_name in SIZES:
			return SIZES[type_name]
		value = node.get('value')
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
		if type_name == 'struct':
			if not value or value['kind'] != 'list' or not value['items']:
				self.fail(node, f"struct '{node['name']}' requires fields to determine its size")
			return sum(self.size(field) for field in value['items'])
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
					kind_name = canonical(param['type'])
					if kind_name in ('str', 'arr', 'struct'):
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
						'modifiers': [], 'location': node['location']}, 1, 'iterator'))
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
		if type_name == 'struct':
			offset = 0
			for field in value['items']:
				size = self.size(field)
				self.entries.append({'name': field['name'], 'symbol': field['symbol'], 'category': 'field',
					'address': address + offset, 'size': size, 'parent': parent, 'location': field['location']})
				self.add_fields(field, address + offset, field['symbol'])
				offset += size
		elif type_name == 'f8':
			if len(value['items']) > 8: self.fail(node, 'bitfield exceeds eight named bits')
			for bit, field in enumerate(value['items']):
				self.entries.append({'name': field['name'], 'symbol': field['symbol'], 'category': 'bit',
					'address': address, 'size': 1, 'field_index': bit, 'parent': parent, 'location': field['location']})

	def allocate(self, tree):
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
