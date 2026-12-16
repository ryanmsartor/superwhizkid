# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, generate
from src.whizlang.parser import parse, parse_file
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class CodegenTests(unittest.TestCase):
	def test_synthetic_execution(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source, expected in [
				('display_text("Hello", 8, 3)', 'call x=8 y=3 length=5 data=215F6C6C6F\n'),
				("display_text('A', 16, 7)", 'call x=16 y=7 length=1 data=3A\n'),
				('display_text("", 0, 0)', ''),
				('display_text("Hello", 248, 0)', ''),
				('display_text("' + 'A' * 32 + '", 0, 0)',
					'call x=0 y=0 length=32 data=' + '3A' * 32 + '\n'),
				('display_text("' + 'A' * 33 + '", 0, 0)', ''),
			]:
				with self.subTest(source=source):
					path = root / 'main.wl'
					path.write_text('import "bios_calls.wl"\n' + source + '\n')
					tree, _ = analyze_tree(parse_file(path))
					assembly = root / 'program.s'
					assembly.write_text(generate(tree))
					obj, rom = root / 'program.o', root / 'program.bin'
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '1' if expected else '0'],
						capture_output=True, text=True, check=True)
					self.assertEqual(result.stdout, expected)

	def test_unsupported_construct_reports_error(self):
		tree, _ = analyze_tree(parse('while true:\nendwhile\n'))
		with self.assertRaisesRegex(CodegenError, 'while statements are not supported'):
			generate(tree)

	def test_generate_same_tree_twice(self):
		tree, _ = analyze_tree(parse_file(ROOT / 'src/whizlang/examples/hello.wl'))
		self.assertEqual(generate(tree), generate(tree))


if __name__ == '__main__': unittest.main()
