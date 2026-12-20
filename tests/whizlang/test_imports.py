# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.whizlang.lexer import Lexer, TokenType
from src.whizlang.parser import ParseError, parse, parse_file
from src.whizlang.semantic import SemanticError, resolve
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class ImportTests(unittest.TestCase):
	def test_text_library_is_independent_of_bios_calls(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			main.write_text('import text\ndraw_bios_logo()\ndisplay_text("Hi", 0, 0)\n'
				"display_text('A', 0, 0)\nbcd24 score = 123456\ndisplay_score(score, 0, 0)\n", encoding='ascii')
			tree, _ = analyze_tree(parse_file(main))
			names = [node.get('name') for node in tree['body']]
			self.assertIn('draw_bios_logo', names)
			self.assertEqual(names.count('display_text'), 2)
			self.assertIn('display_score', names)
			self.assertNotIn('set_compositor_bases', names)
			main.write_text('import bios_calls\ndisplay_text("Hi", 0, 0)\n', encoding='ascii')
			with self.assertRaisesRegex(SemanticError, "unknown function 'display_text'"):
				analyze_tree(parse_file(main))

	def test_time_and_random_imports_are_independent(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			main.write_text('import random\nseed_pseudorandom_state()\n', encoding='ascii')
			random_tree, _ = analyze_tree(parse_file(main))
			random_names = [node.get('name') for node in random_tree['body']]
			self.assertIn('IRQ_COUNTER_LO', random_names)
			self.assertIn('IRQ_COUNTER_LO_MID', random_names)
			self.assertNotIn('wait_n_irqs', random_names)
			main.write_text('import time\nwait_n_irqs(1)\n', encoding='ascii')
			time_tree, _ = analyze_tree(parse_file(main))
			self.assertNotIn('seed_pseudorandom_state', [node.get('name') for node in time_tree['body']])
			main.write_text('import random\nimport time\n'
				'seed_pseudorandom_state()\nseed_pseudorandom_state($1234)\n'
				'u8 byte_value = get_pseudorandom_byte()\nu16 word_value = get_pseudorandom_word()\n'
				'wait_n_irqs(300)\n', encoding='ascii')
			tree, _ = analyze_tree(parse_file(main))
			names = [node.get('name') for node in tree['body']]
			self.assertEqual(names.count('IRQ_WAIT_ADDR'), 1)
			self.assertEqual(names.count('wait_n_irqs'), 2)
			self.assertNotIn('display_text', names)
			main.write_text('import bios_calls\nwait_n_irqs(1)\n', encoding='ascii')
			with self.assertRaisesRegex(SemanticError, "unknown function 'wait_n_irqs'"):
				analyze_tree(parse_file(main))

	def test_standard_library_precedence_and_pipeline(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'text.wl').write_text('u8 shadow = 1\n')
			main = root / 'main.wl'
			main.write_text('import "text.wl"\ndisplay_text(\'A\', 0, 0)\n')
			tree, _ = analyze_tree(parse_file(main))
			self.assertNotIn('shadow', [n.get('name') for n in tree['body']])
			self.assertEqual(tree['body'][-1]['expression']['callee']['symbol'],
				next(n['symbol'] for n in tree['body'] if n.get('name') == 'display_text' and n['parameters'][0]['type'] == 'c8'))
			self.assertEqual(tree['body'][-1]['location']['source'], str(main))
			for program in ('parser.py', 'semantic.py', 'typecheck.py', 'allocator.py'):
				with self.subTest(program=program):
					result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang' / program), str(main)],
						capture_output=True, text=True, env={'PYTHONDONTWRITEBYTECODE': '1'})
					self.assertEqual(result.returncode, 0, result.stderr)

	def test_local_imports_hoist_deduplicate_and_keep_locations(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'dep.wl').write_text('const u8 base = 1\n')
			(root / 'lib.wl').write_text('import "./dep.wl"\nu8 library_value = base\n')
			main = root / 'main.wl'
			main.write_text('u8 score = base\nimport "./lib.wl"\nimport "./dep.wl"\n')
			tree = resolve(parse_file(main))
			self.assertEqual([n['name'] for n in tree['body']], ['base', 'library_value', 'score'])
			self.assertEqual(tree['body'][0]['location']['source'], str(root / 'dep.wl'))

	def test_quoted_unquoted_and_optional_extension(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'sub-dir').mkdir()
			(root / 'sub-dir' / 'helpers.wl').write_text('const u8 imported = 7\n')
			main = root / 'main.wl'
			for path in ('"./sub-dir/helpers.wl"', '"./sub-dir/helpers"',
					'./sub-dir/helpers.wl', './sub-dir/helpers'):
				with self.subTest(path=path):
					main.write_text('import ' + path + ' ; comment\nu8 value = imported\n')
					tree, _ = analyze_tree(parse_file(main))
					self.assertEqual([node['name'] for node in tree['body']], ['imported', 'value'])
			main.write_text('import ./sub-dir/helpers\nimport "./sub-dir/helpers.wl"\n')
			self.assertEqual(len(parse_file(main)['body']), 1)
			(root / 'file with spaces.wl').write_text('u8 spaced = 1\n')
			main.write_text('import "./file with spaces"\n')
			self.assertEqual(parse_file(main)['body'][0]['name'], 'spaced')
			(root / 'bare').write_text('u8 exact = 1\n')
			(root / 'bare.wl').write_text('u8 suffixed = 1\n')
			main.write_text('import ./bare\n')
			self.assertEqual(parse_file(main)['body'][0]['name'], 'exact')
			(root / 'bios_calls').write_text('u8 shadow = 1\n')
			main.write_text('import bios_calls\n')
			self.assertNotIn('shadow', [n.get('name') for n in parse_file(main)['body']])

	def test_import_path_tokens(self):
		tokens = Lexer('import ./sub-dir/file123.wl\nimport "audio"\n').lex()
		self.assertEqual(tokens[1].kind, TokenType.IMPORT_PATH)
		self.assertEqual(tokens[1].value, './sub-dir/file123.wl')
		self.assertEqual(tokens[4].kind, TokenType.STRING)

	def test_unquoted_import_diagnostics(self):
		for source in ('import\n', 'import name extra\n', 'import ./bad@name\n'):
			with self.subTest(source=source), self.assertRaises(ParseError): parse(source)
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			main.write_text('import /absolute/path\n')
			with self.assertRaisesRegex(ParseError, 'must be relative'): parse_file(main)

	def test_missing_cycle_and_inline_import(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			main = root / 'main.wl'
			main.write_text('import "./missing.wl"\n')
			with self.assertRaisesRegex(ParseError, 'import not found'): parse_file(main)
			main.write_text('import "./other.wl"\n')
			(root / 'other.wl').write_text('import "./main.wl"\n')
			with self.assertRaisesRegex(ParseError, 'circular import'): parse_file(main)
		with self.assertRaisesRegex(SemanticError, 'file-based parsing'):
			resolve(parse('import "bios_calls.wl"\n'))
		with self.assertRaises(ParseError): parse('func void x():\nimport "x.wl"\nendfunc\n')


if __name__ == '__main__': unittest.main()
