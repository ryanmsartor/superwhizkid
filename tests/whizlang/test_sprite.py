# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fixed 16×16 planar graphics and sprite value operations."""
import unittest

from src.whizlang.codegen import Generator, generate
from src.whizlang.parser import ParseError, parse
from src.whizlang.typecheck import analyze


class SpriteTests(unittest.TestCase):
	def test_visual_and_packed_planar_layout(self):
		rows = ['1.......2.......', '...............3'] + ['................'] * 14
		data = [0x80, 0] + [0] * 14 + [0, 1] + [0] * 14 + [0, 0] + [0] * 14 + [0x80, 1] + [0] * 14
		for literal in ('[' + ' '.join(rows) + ']', '[' + ' '.join(f'${x:02X}' for x in data) + ']'):
			with self.subTest(literal=literal):
				tree, _ = analyze('const sprite icon = ' + literal + '\nu16 address = @icon\nasm(\n lda address\n)\n')
				generator = Generator(tree)
				decl = next(n for n in generator.tree['body'] if n.get('name') == 'icon')
				self.assertEqual(generator.graphic_bytes(decl['value'], decl, 'sprite'), data)

	def test_arrays_parameters_and_returns(self):
		literal = '[' + ' '.join(['................'] * 16) + ']'
		for source in (
			f'const sprite icon = {literal}\nconst arr sprite pictures = [{literal} icon]\n'
			'func void show(sprite image):\n u16 addr = @image\n asm(\n lda addr\n)\nendfunc\nshow(pictures[0])\n',
			f'const sprite icon = {literal}\nfunc sprite choose(sprite image):\n return image\nendfunc\n'
			'sprite result = choose(icon)\nasm(\n lda result\n)\n',
		):
			with self.subTest(source=source):
				tree, _ = analyze(source)
				self.assertIn('wl_fn_', generate(tree, optimize_assembly_output=False))
				self.assertIn('wl_entry:', generate(tree))

	def test_rejects_bad_sprite_literals(self):
		for literal in ('[0 1]', '[' + ' '.join(['................'] * 15) + ']',
			'[' + ' '.join(['256'] * 64) + ']'):
			with self.subTest(literal=literal), self.assertRaises(ParseError):
				parse('sprite image = ' + literal + '\n')
