# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.whizlang.assembly_optimizer import optimize_assembly
from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class AssemblyOptimizerTests(unittest.TestCase):
	def test_removes_only_when_flags_are_safe(self):
		for previous, following, removed in (
			('lda #$00', ['beq somewhere'], True),
			('cmp #$00', ['sta $10', 'lda $11', 'beq somewhere'], True),
			('cmp #$00', ['sta $10', 'beq somewhere'], False),
			('adc #$01', ['beq somewhere'], False),
			('sbc #$01', ['bmi somewhere'], False),
			('cmp #$00', ['sta $10', 'bmi somewhere'], False),
			('cmp #$00', ['php', 'lda $11'], False),
			('cmp #$00', ['jsr $f009', 'lda $11'], False),
			('cmp #$00', ['label:', 'lda $11'], False),
			('cmp #$00', ['bcc somewhere', 'lda $11'], False),
		):
			with self.subTest(previous=previous, following=following):
				lines = [previous, 'pha', 'pla'] + following
				self.assertEqual(len(optimize_assembly(lines)), len(lines) - (2 if removed else 0))

	def test_inline_assembly_is_opaque_and_stack_inspection_disables_pass(self):
		lines = ['lda #$01', 'pha', 'pla', 'sta $04', 'lda $4400']
		self.assertEqual(optimize_assembly(lines, {1, 2}), lines)
		self.assertEqual(optimize_assembly(lines, {4}), [lines[0], *lines[3:]])
		for probe in ('tsx', 'pla', 'lda $01fe', 'lda ($10),y', 'lda unknown', 'jsr unknown', '.byte $00'):
			with self.subTest(probe=probe):
				candidate = lines[:4] + [probe]
				self.assertEqual(optimize_assembly(candidate, {4}), candidate)

	def test_default_codegen_and_opt_out_preserve_inline_assembly(self):
		source = ('func void helper(u8 value):\n asm(\n lda value\n pha\n pla\n )\nendfunc\nhelper(7)\n')
		tree, _ = analyze_tree(parse(source))
		# A stack-manipulating inline block disables the pass for the whole program.
		self.assertEqual(generate(tree), generate(tree, optimize_assembly_output=False))
		source = source.replace(' pha\n pla\n', '')
		tree, _ = analyze_tree(parse(source))
		plain = generate(tree, optimize_assembly_output=False)
		optimized = generate(tree)
		self.assertIn('\tpha\n\tpla\n', plain)
		self.assertNotIn('\tpha\n\tpla\n', optimized)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_optimized_and_unoptimized_execute_equivalently(self):
		source = ('func void report(u8 value):\n asm(\n lda value\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'for index in 0..8:\n report(index)\nendfor\n')
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs[0], outputs[1])
			self.assertEqual(outputs[0], ''.join(f'wait counter={i}\n' for i in range(8)))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65')), 'cc65 required')
	def test_cli_build_opt_out_changes_generated_cartridge(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('func void helper(u8 value):\n asm(\n lda value\n sta $00B\n )\nendfunc\nhelper(7)\n')
			plain, optimized = root / 'plain.bin', root / 'optimized.bin'
			for output, options in ((plain, ['--no-assembly-optimization']), (optimized, [])):
				subprocess.run([sys.executable, str(ROOT / 'src/whizlang/build.py'), str(source), '-o', str(output), *options], check=True, capture_output=True, text=True)
			self.assertNotEqual(plain.read_bytes(), optimized.read_bytes())
			for options, present in (([], False), (['--no-assembly-optimization'], True)):
				result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/codegen.py'), str(source), *options], check=True, capture_output=True, text=True)
				self.assertEqual('\tpha\n\tpla\n' in result.stdout, present)


if __name__ == '__main__': unittest.main()
