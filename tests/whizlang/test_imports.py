# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.whizlang.parser import ParseError, parse, parse_file
from src.whizlang.semantic import SemanticError, resolve
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class ImportTests(unittest.TestCase):
	def test_standard_library_precedence_and_pipeline(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'bios_calls.wl').write_text('u8 shadow = 1\n')
			main = root / 'main.wl'
			main.write_text('import "bios_calls.wl"\ndisplay_text(\'A\', 0, 0)\n')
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
