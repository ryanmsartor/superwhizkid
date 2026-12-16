# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
from pathlib import Path

from src.whizlang.parser import ParseError, parse

ROOT = Path(__file__).resolve().parents[2]


class ParserTests(unittest.TestCase):
	def test_library(self):
		program = parse((ROOT / 'src/whizlang/lib/bios_calls.wl').read_text())
		array = program['body'][1]
		self.assertEqual((array['type'], array['element_type']), ('arr', 'u8'))
		functions = [node for node in program['body'] if node['kind'] == 'function']
		self.assertEqual([len(node['parameters']) for node in functions], [3, 3, 3])
		assembly = next(node for node in functions[0]['body'] if node['kind'] == 'asm')
		self.assertIn('jsr $F012', assembly['body'])
		conditional = next(node for node in functions[1]['body'] if node['kind'] == 'if')
		self.assertEqual(len(conditional['branches']), 3)
		self.assertEqual(conditional['branches'][0]['body'][0]['kind'], 'return')

	def test_example(self):
		program = parse((ROOT / 'src/whizlang/examples/example1.wl').read_text())
		self.assertEqual(program['body'][0]['type'], 'u8')
		self.assertEqual(program['body'][3]['body'][1]['kind'], 'while')

	def test_else_and_return_value(self):
		program = parse('func u8 check(u8 value):\nif value:\nreturn 1\nelse:\nreturn 0\nfi\nendfunc\n')
		branch = program['body'][0]['body'][0]
		self.assertEqual(branch['else'][0]['value']['value'], 0)

	def test_malformed_syntax(self):
		for source in ('arr x = [1]\n', 'func void check(u8):\nendfunc\n',
			'if 1:\nreturn\nendwhile\n', 'if 1:\nelse:\nelse:\nfi\n'):
			with self.subTest(source=source), self.assertRaises(ParseError):
				parse(source)


if __name__ == '__main__':
	unittest.main()
