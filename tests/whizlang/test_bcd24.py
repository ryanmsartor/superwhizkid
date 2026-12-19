# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Packed-decimal representation and arithmetic on the emulated CPU."""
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


class Bcd24Tests(unittest.TestCase):
	def test_invalid_initializers_and_unsupported_features(self):
		for source in ('bcd24 n = 1000000', 'bcd24 n = [$FA, $00, $FF]',
			'bcd24 n = [$00, $FF, $00]', 'bcd24 n = [$00, $00]',
			'bcd24 n = 1\nn *= 3',
			'bcd24 n = $123A45', 'bcd24 n = $12FF34', 'bcd24 n = $1234FA',
			'u16 n = 1234FF', 'bcd24 n = 0\nn += $123A45'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source + '\n'))

	def test_bcd24_parameter_is_accepted_and_allocated(self):
		tree, _ = analyze_tree(parse('func void inspect(bcd24 score):\nendfunc\nbcd24 value = 1234FF\ninspect(value)\n'))
		assembly = generate(tree)
		self.assertIn('sta $', assembly)
		analyze_tree(parse('func bcd24 get():\n return 1\nendfunc\n'))

	def test_bcd24_comparisons_require_matching_bcd24_operands(self):
		tree, _ = analyze_tree(parse('''
bcd24 a = 1234FF
bcd24 b = 1234
u8 same = a == b
'''))
		self.assertIsNotNone(tree)
		for source in ('bcd24 a = 1\nu8 x = 1\nu8 result = a == x', 'bcd24 a = 1\nu8 x = a + a'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source + '\n'))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_parameter_copy_and_overloads_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''import bios_calls
func void inspect(bcd24 score):
 report(score[hi])
 report(score[mid])
 report(score[lo])
 score[mid] += 1
 report(score[mid])
endfunc
func void inspect(u8 value):
 report(value)
endfunc
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
const bcd24 fixed_score = 1234FF
bcd24 score = 987654
inspect(fixed_score)
inspect(score)
inspect(42)
report(score[mid])
''')
			tree, _ = analyze_tree(parse_file(source))
			runner = ROOT / 'tests/whizlang/codegen_runner.c'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
				[0x12, 0x34, 0xff, 0x35, 0x98, 0x76, 0x54, 0x77, 42, 0x76])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_return_values_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''import bios_calls
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
u8 calls = 0
func bcd24 suffix_score():
 calls++
 return 1234FF
endfunc
func bcd24 relay_score():
 return suffix_score()
endfunc
func bcd24 regular_score():
 return 654321
endfunc
func bcd24 local_score():
 bcd24 value = 654321
 return value
endfunc
func bcd24 zero_score():
 return 0
endfunc
func void report_bcd(bcd24 value):
 report(value[lo])
 report(value[mid])
 report(value[hi])
endfunc
bcd24 first = relay_score()
report_bcd(first)
report_bcd(suffix_score())
report(suffix_score()[lo])
report_bcd(regular_score())
report_bcd(local_score())
report(suffix_score() == suffix_score())
if suffix_score():
 report(1)
else:
 report(0)
endif
if zero_score():
 report(1)
else:
 report(0)
endif
report(calls)
''')
			tree, _ = analyze_tree(parse_file(source))
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[0xff, 0x34, 0x12, 0xff, 0x34, 0x12, 0xff, 0x21, 0x43, 0x65,
					 0x21, 0x43, 0x65, 1, 1, 0, 6])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_add_subtract_expressions_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''import bios_calls
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
func void report_bcd(bcd24 value):
 report(value[lo])
 report(value[mid])
 report(value[hi])
endfunc
bcd24 four = 1234FF
bcd24 ordinary = 999999
bcd24 small = 10
bcd24 zero = 0
const bcd24 const_seed = 100
const bcd24 const_sum = const_seed + 23
four *= 2
report_bcd(four)
four /= 2
report_bcd(four)
four *= 5
report_bcd(four)
four /= 5
report_bcd(four)
four = 1234FF
report_bcd(four * 2)
report_bcd(four / 2)
report_bcd(four * 5)
report_bcd(four / 5)
report_bcd(ordinary * 2)
report_bcd(ordinary / 2)
report_bcd(ordinary * 5)
report_bcd(ordinary / 5)
report_bcd(four * 10)
report_bcd(four / 100)
four *= 10
report_bcd(four)
four /= 10
report_bcd(four)
four = 1234FF
report_bcd(four + 1)
report_bcd(four - 1)
report_bcd(1234FF + 1)
report_bcd(ordinary + 1)
report_bcd(zero - 1)
report_bcd(four + ordinary)
report_bcd(small + four)
report_bcd(const_sum)
bcd24 assigned = four + 1
report_bcd(assigned)
''')
			tree, _ = analyze_tree(parse_file(source))
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[0xff, 0x68, 0x24, 0xff, 0x34, 0x12, 0xff, 0x70, 0x61, 0xff, 0x34, 0x12,
					 0xff, 0x68, 0x24, 0xff, 0x17, 0x06, 0xff, 0x70, 0x61, 0xff, 0x46, 0x02,
					 0x98, 0x99, 0x99, 0x99, 0x99, 0x49, 0x95, 0x99, 0x99, 0x99, 0x99, 0x19,
					 0xff, 0x40, 0x23, 0xff, 0x12, 0, 0xff, 0x40, 0x23, 0xff, 0x34, 0x02,
					 0xff, 0x35, 0x12, 0xff, 0x33, 0x12, 0xff, 0x35, 0x12,
					 0, 0, 0, 0x99, 0x99, 0x99, 0xff, 0x33, 0x12, 0x44, 0x12, 0,
					 0x23, 0x01, 0,
					 0xff, 0x35, 0x12])

	def test_constant_arithmetic_overflow_is_rejected(self):
		for source in (
			'const bcd24 seed = 999999\nconst bcd24 overflow = seed + 1\nbcd24 value = overflow\nasm(lda value)\n',
			'const bcd24 seed = 0\nconst bcd24 underflow = seed - 1\nbcd24 value = underflow\nasm(lda value)\n'):
			with self.subTest(source=source), self.assertRaises(CodegenError):
				tree, _ = analyze_tree(parse(source))
				generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_comparisons_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''import bios_calls
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
bcd24 four = 1234FF
bcd24 same = 1234
bcd24 lower = 1233
bcd24 higher = 1235
bcd24 nonzero_high_byte = 120000
bcd24 zero = 0
report(four == same)
report(four != same)
report(lower < four)
report(lower <= four)
report(higher > four)
report(higher >= four)
report(four < higher)
report(four > lower)
if four == same:
 report(1)
else:
 report(0)
endif
if four > higher:
 report(1)
else:
 report(0)
endif
if nonzero_high_byte:
 report(1)
else:
 report(0)
endif
if zero:
 report(1)
else:
 report(0)
endif
''')
			tree, _ = analyze_tree(parse_file(source))
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[1, 0, 1, 1, 1, 1, 1, 1, 1, 0, 1, 0])
