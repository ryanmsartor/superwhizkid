# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, generate
from src.whizlang.parser import parse, parse_file
from src.whizlang.semantic import SemanticError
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
				('wait_n_irqs(0)', 'wait counter=255\n'),
				('wait_n_irqs(1)', 'wait counter=23\n'),
				('wait_n_irqs(23)', 'wait counter=1\n'),
				('wait_n_irqs(24)', 'wait counter=0\n'),
				('wait_n_irqs(25)', 'wait counter=0\nwait counter=23\n'),
				('wait_n_irqs(48)', 'wait counter=0\nwait counter=0\n'),
				('wait_n_irqs(255)', 'wait counter=0\n' * 10 + 'wait counter=9\n'),
				('const u8 WAIT_VALUE = 5 + 6\nasm(\n lda #WAIT_VALUE\n sta IRQ_COUNTER_ADDRESS\n jsr $F009\n)',
					'wait counter=11\n'),
				('u8 remaining = 3\nwhile remaining > 0:\n remaining -= 1\ndone\n'
					'asm(\n lda remaining\n sta IRQ_COUNTER_ADDRESS\n jsr $F009\n)', 'wait counter=0\n'),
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
					result = subprocess.run([str(runner), str(rom), '1' if expected.startswith('call ') else '0'],
						capture_output=True, text=True, check=True)
					self.assertEqual(result.stdout, expected)

	def test_unsupported_construct_reports_error(self):
		for source, message in (
			('for idx in 0..257:\nendfor\n', 'range bound is outside'),
			('for idx in -1..2:\nendfor\n', 'range bound is outside'),
			('arr u16 values = [1000]\nfor item in values:\nendfor\n', 'array elements must be one byte'),
			('struct group = [arr u16 data = [1000]]\nfor item in group[data]:\nendfor\n', 'array elements must be one byte'),
			('f8 flags = [jump = 1]\nu8 value = flags[8]\n', 'bit index must be between 0 and 7'),
			('f8 flags = [jump = 1]\nu16 idx = 1\nu8 value = flags[idx]\n', 'dynamic bit index must be an 8-bit value'),
			('struct group = [const u8 value = 1]\n', 'constant struct fields are not supported yet'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source))
				generate(tree)

	def test_constant_collection_cannot_be_written(self):
		with self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
			analyze_tree(parse('const str text = "AB"\ntext[0] = \'C\'\n'))

	def test_generate_same_tree_twice(self):
		tree, _ = analyze_tree(parse_file(ROOT / 'src/whizlang/examples/hello.wl'))
		self.assertEqual(generate(tree), generate(tree))

	def test_inline_constants_and_byte_array_subtraction(self):
		source = ('const u8 BASE = $0B\nconst u16 PORT = $5000 + 1\n'
			'arr u8 values = [30]\nvalues[0] -= 24\n'
			'asm(\n lda #BASE\n sta BASE\n sta PORT\n ; BASE remains a comment\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('lda #$0B', assembly)
		self.assertIn('sta $0B', assembly)
		self.assertIn('sta $5001', assembly)
		self.assertIn('; BASE remains a comment', assembly)
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory)
			(path / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(path / 'program.s'), '-o', str(path / 'program.o')], check=True)


if __name__ == '__main__': unittest.main()
