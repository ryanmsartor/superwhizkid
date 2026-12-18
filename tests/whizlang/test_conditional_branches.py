# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Execution checks for direct conditional comparison branches."""
import operator
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class ConditionalBranchTests(unittest.TestCase):
	def test_immediate_comparison_and_conservative_fallbacks(self):
		for kind, initial, bound, encoded in (('u8', '1', '42', '2A'), ('s8', '-2', '-1', '7F'),
			('u16', '1', '$1234', '12'), ('s16', '-2', '-1', '7F')):
			with self.subTest(kind=kind):
				tree, _ = analyze(f'{kind} value = {initial}\nif value < {bound}:\n asm(\n  lda value\n )\nfi\n')
				self.assertIn(f'cmp #${encoded}', generate(tree))
				self.assertNotIn(f'cmp #${encoded}', generate(tree, optimize_assembly_output=False))
		for source in ('s8 value = -1\nu8 bound = 1\n', 'p8 value = 1.0\np8 bound = 2.0\n'):
			tree, _ = analyze(source + 'if value < bound:\n asm(\n  lda value\n )\nfi\n')
			self.assertNotIn('cmp #$02', generate(tree))

	def test_comparisons_preserve_results_and_flags(self):
		pairs = [('u8', 2, 'u8', 3), ('u8', 3, 'u8', 3), ('u8', 4, 'u8', 3),
			('s8', -1, 's8', 2), ('s8', -1, 'u8', 255),
			('u16', 256, 'u16', 255), ('s16', -1, 'u16', 65535)]
		ops = [('==', operator.eq), ('!=', operator.ne), ('<>', operator.ne), ('<', operator.lt),
			('<=', operator.le), ('>', operator.gt), ('>=', operator.ge)]
		source = []
		expected = []
		report = ' asm(\n  sta $00B\n  jsr $F009\n  php\n  pla\n  and #$83\n  sta $00B\n  jsr $F009\n )\n'
		report_word = ' asm(\n  sta $00B\n  jsr $F009\n  stx $00B\n  jsr $F009\n  php\n  pla\n  and #$83\n  sta $00B\n  jsr $F009\n )\n'
		for index, (lt, left, rt, right) in enumerate(pairs):
			name = chr(ord('a') + index)
			source.extend((f'{lt} lhs_{name} = {left}', f'{rt} rhs_{name} = {right}'))
			for spelling, operation in ops:
				truth = int(operation(left, right))
				source.append(f'if lhs_{name} {spelling} rhs_{name}:\n{report}else:\n{report}fi')
				expected.extend((truth, 1 if truth else 3))
		constant_pairs = [('u8', 0, 0), ('u8', 255, 128), ('s8', -128, -1), ('s8', 127, -128),
			('u16', 256, 255), ('u16', 65535, 65535), ('s16', -32768, -1), ('s16', 32767, -32768)]
		for index, (kind, left, right) in enumerate(constant_pairs):
			name = chr(ord('a') + index)
			source.extend((f'{kind} val_{name} = {left}', f'const {kind} bound_{name} = {right}'))
			for spelling, operation in ops:
				truth = int(operation(left, right))
				for operand in (str(right), 'bound_' + name):
					show = report_word if kind in ('u16', 's16') else report
					source.append(f'if val_{name} {spelling} {operand}:\n{show}else:\n{show}fi')
					expected.append(truth)
					if kind in ('u16', 's16'): expected.append((right & 0xffff) >> 8)
					expected.append(1 if truth else 3)
		# Comparisons also produce values outside a branch condition.
		source.append('s8 negative = -128\nu8 answer = negative < -1\n'
			'asm(\n lda answer\n sta $00B\n jsr $F009\n)\n'
			'u16 large = 65535\nanswer = large == 65535\n'
			'asm(\n lda answer\n sta $00B\n jsr $F009\n)')
		expected.extend((1, 1))
		# Each operand is evaluated exactly once; both loop outcomes are exercised.
		source.append('u8 calls = 0\nfunc u8 next():\n calls += 1\n return calls\nendfunc\n'
			'while next() < 3:\nendwhile\nasm(\n lda calls\n sta $00B\n jsr $F009\n)')
		expected.append(3)
		tree, _ = analyze('\n'.join(source) + '\n')
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				self.assertEqual('wl_compare_true_' in assembly, enabled)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected)
