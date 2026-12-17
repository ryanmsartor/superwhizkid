# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""F012 character encoding and explicitly placed cartridge glyphs."""

try:
	from .semantic import SemanticError, canonical
except ImportError:
	from semantic import SemanticError, canonical

CHARS = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz@?:,.!'
SELECTORS = [0x20, *range(0x30, 0x41), *range(0x21, 0x2f), *range(0x56, 0x61), *range(0x67, 0x81)]
ENCODING = dict(zip(CHARS, SELECTORS))
FONT_START = 0x6029
FONT_END = 0x6250


def positioned_glyphs(tree):
	"""Validate placements and return (address, declaration) pairs in ROM order."""
	result, occupied = [], {}
	def fail(node, message):
		loc = node.get('location', {})
		prefix = f"{loc['source']}: " if loc.get('source') else ''
		raise SemanticError(f"{prefix}{message} at line {loc.get('line', 1)}, column {loc.get('column', 1)}")
	def visit(value, top_level=False):
		if isinstance(value, dict):
			if value.get('kind') == 'declaration' and 'placement' in value:
				if not top_level: fail(value, 'placed glyphs must be declared at top level')
				if canonical(value['type']) != 'glyph' or not value.get('constant'):
					fail(value, 'placement requires a const glyph declaration')
				placement = value['placement']
				if placement['kind'] != 'literal': fail(placement, 'glyph placement must be a character or address literal')
				if placement['type'] == 'character':
					char = placement['value']
					if char not in CHARS or len(char) != 1: fail(placement, 'character has no WhizLang F012 glyph slot')
					address = FONT_START + CHARS.index(char) * 8
				elif isinstance(placement.get('value'), int) and placement['type'] in ('integer', 'hex_integer', 'binary_integer'):
					address = placement['value']
				else: fail(placement, 'glyph placement must be a character or address literal')
				if not FONT_START <= address <= FONT_END - 7 or (address - FONT_START) % 8:
					fail(placement, 'glyph placement must be an F012 slot start from $6029 to $6249')
				if address in occupied: fail(placement, f'duplicate glyph placement at ${address:04X}')
				occupied[address] = value
				result.append((address, value))
			for child in value.values(): visit(child)
		elif isinstance(value, list):
			for child in value: visit(child)
	for node in tree['body']:
		visit(node, True)
	return sorted(result, key=lambda item: item[0])
