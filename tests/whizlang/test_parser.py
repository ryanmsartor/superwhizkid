# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
from pathlib import Path

from src.whizlang.parser import ParseError, parse

ROOT = Path(__file__).resolve().parents[2]


class ParserTests(unittest.TestCase):
	def test_missing_endfunc_identifies_function_and_next_declaration(self):
		with self.assertRaisesRegex(ParseError, "expected endfunc for function 'first' declared at line 1 before the next function at line 4"):
			parse('func first():\nif true:\nendif\nfunc second():\nendfunc\n')
		with self.assertRaisesRegex(ParseError, "expected endfunc for function 'first' declared at line 1"):
			parse('func first():\nreturn\n')

	def test_library(self):
		program = parse((ROOT / 'src/whizlang/lib/text.wl').read_text())
		array = next(node for node in program['body'] if node.get('name') == '_glyph_descriptor')
		self.assertEqual((array['type'], array['element_type']), ('arr', 'c8'))
		functions = [node for node in program['body'] if node['kind'] == 'function']
		draw = next(node for node in functions if node['name'] == '_draw_glyph_run')
		self.assertEqual(len(draw['parameters']), 3)
		assembly = next(node for node in draw['body'] if node['kind'] == 'asm')
		self.assertIn('jsr $F012', assembly['body'])
		string_wrapper = next(node for node in functions if node['name'] == 'display_text' and node['parameters'][0]['type'] == 'str')
		conditional = next(node for node in string_wrapper['body'] if node['kind'] == 'if')
		self.assertEqual(len(conditional['branches']), 3)
		self.assertEqual(conditional['branches'][0]['body'][0]['kind'], 'return')

	def test_example(self):
		program = parse((ROOT / 'src/whizlang/examples/example1.wl').read_text())
		self.assertEqual(program['body'][0]['type'], 'u8')
		main = next(node for node in program['body'] if node.get('kind') == 'function' and node['name'] == 'main')
		self.assertEqual(main['body'][1]['kind'], 'while')

	def test_else_and_return_value(self):
		program = parse('func u8 check(u8 value):\nif value:\nreturn 1\nelse:\nreturn 0\nfi\nendfunc\n')
		branch = program['body'][0]['body'][0]
		self.assertEqual(branch['else'][0]['value']['value'], 0)

	def test_malformed_syntax(self):
		for source in ('arr x = [1]\n', 'func void check(u8):\nendfunc\n',
			'if 1:\nreturn\nendwhile\n', 'if 1:\nelse:\nelse:\nfi\n'):
			with self.subTest(source=source), self.assertRaises(ParseError):
				parse(source)

	def test_removed_type_aliases_are_not_keywords(self):
		from src.whizlang.lexer import Lexer, TokenType
		for word in ('uint', 'sint', 'fp8', 'fixed8', 'fp', 'fixed', 'char8', 'long', 'slong', 'a', 's'):
			with self.subTest(word=word):
				self.assertNotEqual(Lexer(word).lex()[0].kind, TokenType.KEYWORD)
				with self.assertRaises(ParseError): parse(f'{word} value = 1\n')
		for name in ('uint', 'sint', 'fp', 'fixed', 'long', 'slong', 'a', 's'):
			with self.subTest(name=name):
				self.assertEqual(parse(f'u8 {name} = 1\n')['body'][0]['name'], name)

	def test_removed_struct_spellings_are_identifiers(self):
		for word in ('struct', 'dict', 'd'):
			with self.subTest(word=word):
				program = parse(f'u8 {word} = 1\n{word} += 1\n')
				self.assertEqual(program['body'][0]['name'], word)
				with self.assertRaises(ParseError): parse(f'{word} player = [u8 score = 1]\n')

	def test_for_ranges_and_collection(self):
		program = parse('for idx in 0..5:\nfor item in numbers:\nitem++\ndone\nendfor\n')
		loop = program['body'][0]
		self.assertEqual(loop['iterable']['kind'], 'range')
		self.assertEqual(loop['iterable']['end']['value'], 5)
		self.assertEqual(loop['body'][0]['iterable']['name'], 'numbers')
		self.assertEqual(loop['body'][0]['body'][0]['operator'], '++')

	def test_bitfield_tile_and_multiline(self):
		program = parse('f8 flags = [jump = 1, run = 0]\n'
			't128 picture = [30200203 01233210 01122110 01111100 01323100 12312000 01323100 01213123]\n'
			'if (flags[jump]\n && flags[run])\n ||\n 1:\nflags[jump]--\nfi\n'
			'u8 result = calc(\n 1,\n 2\n)\n')
		self.assertEqual(program['body'][0]['value']['items'][0]['name'], 'jump')
		self.assertEqual(program['body'][1]['value']['rows'][1], '01233210')
		self.assertEqual(program['body'][2]['branches'][0]['body'][0]['operator'], '--')
		self.assertEqual(len(program['body'][3]['value']['arguments']), 2)

	def test_bad_tile_and_mismatched_terminator(self):
		for source in ('tile picture = [00000000]\n', 'for idx in 0..5:\nendwhile\n',
			'tile picture = [99999999]\n', '(1 + 2)++\n'):
			with self.subTest(source=source), self.assertRaises(ParseError):
				parse(source)


if __name__ == '__main__':
	unittest.main()
