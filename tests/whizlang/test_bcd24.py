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
			'bcd24 n = 1\nn *= 1000000',
			'bcd24 n = $123A45', 'bcd24 n = $12FF34', 'bcd24 n = $1234FA',
			'u16 n = 1234FF', 'bcd24 n = 0\nn += $123A45'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source + '\n'))

	def test_bcd24_parameter_is_accepted_and_allocated(self):
		tree, _ = analyze_tree(parse('func void inspect(bcd24 score):\nendfunc\nbcd24 value = 1234FF\ninspect(value)\n'))
		assembly = generate(tree)
		self.assertIn('sta $', assembly)
		analyze_tree(parse('func bcd24 get():\n return 1\nendfunc\n'))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_optimized_bcd_small_updates_wrap_both_widths(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
bcd24 six_up = 999999
bcd24 four_up = 9999FF
bcd24 six_down = 0
bcd24 four_down = 0000FF
bcd24 six_ten_up = 123490
bcd24 four_ten_up = 9990FF
bcd24 six_ten_down = 120000
bcd24 four_ten_down = 0010FF
bcd24 six_hundred_up = 129900
bcd24 four_hundred_up = 9900FF
bcd24 six_hundred_down = 120000
bcd24 four_hundred_down = 0100FF
bcd24 six_thousand_up = 129000
bcd24 four_thousand_up = 9000FF
bcd24 six_thousand_down = 120000
bcd24 four_thousand_down = 1000FF
bcd24 six_ten_thousand_up = 990000
bcd24 four_ten_thousand_up = 1234FF
bcd24 six_ten_thousand_down = 120000
bcd24 four_ten_thousand_down = 1234FF
bcd24 six_hundred_thousand_up = 900000
bcd24 four_hundred_thousand_up = 1234FF
bcd24 six_hundred_thousand_down = 120000
bcd24 four_hundred_thousand_down = 1234FF
six_up += 1
four_up += 1
six_down -= 1
four_down -= 1
six_ten_up += 10
four_ten_up += 10
six_ten_down -= 10
four_ten_down -= 10
six_hundred_up += 100
four_hundred_up += 100
six_hundred_down -= 100
four_hundred_down -= 100
six_thousand_up += 1000
four_thousand_up += 1000
six_thousand_down -= 1000
four_thousand_down -= 1000
six_ten_thousand_up += 10000
four_ten_thousand_up += 10000
six_ten_thousand_down -= 10000
four_ten_thousand_down -= 10000
six_hundred_thousand_up += 100000
four_hundred_thousand_up += 100000
six_hundred_thousand_down -= 100000
four_hundred_thousand_down -= 100000
report(six_up[lo])
report(six_up[mid])
report(six_up[hi])
report(four_up[lo])
report(four_up[mid])
report(four_up[hi])
report(six_down[lo])
report(six_down[mid])
report(six_down[hi])
report(four_down[lo])
report(four_down[mid])
report(four_down[hi])
report(six_ten_up[lo])
report(six_ten_up[mid])
report(six_ten_up[hi])
report(four_ten_up[lo])
report(four_ten_up[mid])
report(four_ten_up[hi])
report(six_ten_down[lo])
report(six_ten_down[mid])
report(six_ten_down[hi])
report(four_ten_down[lo])
report(four_ten_down[mid])
report(four_ten_down[hi])
report(six_hundred_up[lo])
report(six_hundred_up[mid])
report(six_hundred_up[hi])
report(four_hundred_up[lo])
report(four_hundred_up[mid])
report(four_hundred_up[hi])
report(six_hundred_down[lo])
report(six_hundred_down[mid])
report(six_hundred_down[hi])
report(four_hundred_down[lo])
report(four_hundred_down[mid])
report(four_hundred_down[hi])
report(six_thousand_up[lo])
report(six_thousand_up[mid])
report(six_thousand_up[hi])
report(four_thousand_up[lo])
report(four_thousand_up[mid])
report(four_thousand_up[hi])
report(six_thousand_down[lo])
report(six_thousand_down[mid])
report(six_thousand_down[hi])
report(four_thousand_down[lo])
report(four_thousand_down[mid])
report(four_thousand_down[hi])
report(six_ten_thousand_up[lo])
report(six_ten_thousand_up[mid])
report(six_ten_thousand_up[hi])
report(four_ten_thousand_up[lo])
report(four_ten_thousand_up[mid])
report(four_ten_thousand_up[hi])
report(six_ten_thousand_down[lo])
report(six_ten_thousand_down[mid])
report(six_ten_thousand_down[hi])
report(four_ten_thousand_down[lo])
report(four_ten_thousand_down[mid])
report(four_ten_thousand_down[hi])
report(six_hundred_thousand_up[lo])
report(six_hundred_thousand_up[mid])
report(six_hundred_thousand_up[hi])
report(four_hundred_thousand_up[lo])
report(four_hundred_thousand_up[mid])
report(four_hundred_thousand_up[hi])
report(six_hundred_thousand_down[lo])
report(six_hundred_thousand_down[mid])
report(six_hundred_thousand_down[hi])
report(four_hundred_thousand_down[lo])
report(four_hundred_thousand_down[mid])
report(four_hundred_thousand_down[hi])
''', encoding='ascii')
			tree, _ = analyze_tree(parse_file(source))
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n', encoding='ascii')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize), encoding='ascii')
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True)
				self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[0, 0, 0, 0xFF, 0, 0, 0x99, 0x99, 0x99, 0xFF, 0x99, 0x99,
						0, 0x35, 0x12, 0xFF, 0, 0, 0x90, 0x99, 0x11, 0xFF, 0, 0,
						0, 0, 0x13, 0xFF, 0, 0, 0, 0x99, 0x11, 0xFF, 0, 0,
						0, 0, 0x13, 0xFF, 0, 0, 0, 0x90, 0x11, 0xFF, 0, 0,
						0, 0, 0, 0xFF, 0x34, 0x12, 0, 0, 0x11, 0xFF, 0x34, 0x12,
						0, 0, 0, 0xFF, 0x34, 0x12, 0, 0, 0x02, 0xFF, 0x34, 0x12])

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

	def test_bcd24_addends_are_bcd_values_or_valid_integer_literals(self):
		for source in (
			'bcd24 value = 1\nbcd24 result = value + (1 + 2)',
			'bcd24 value = 1\nbcd24 result = value + 1000000',
			'bcd24 value = 1\nbcd24 result = value - -1',
			'bcd24 value = 1\nbcd24 result = -value + 2',
			'const bcd24 value = 999999\nconst bcd24 result = +value + 1',
		):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source + '\n'))

		tree, _ = analyze_tree(parse('''
const bcd24 seed = 42
const bcd24 alias = +seed
bcd24 value = +seed
bcd24 result = +alias
asm(
 lda result[lo]
 sta $00B
)
'''))
		generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_parameter_copy_and_overloads_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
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
inspect(1234FF)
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
				[0x12, 0x34, 0xff, 0x35, 0x98, 0x76, 0x54, 0x77, 0x12, 0x34, 0xff, 0x35, 42, 0x76])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_return_values_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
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
first = regular_score()
report_bcd(first)
first = relay_score()
report_bcd(first)
arr bcd24 scores = [987654]
first = scores[0]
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
					[0xff, 0x34, 0x12, 0x21, 0x43, 0x65, 0xff, 0x34, 0x12, 0x54, 0x76, 0x98,
					 0xff, 0x34, 0x12, 0xff, 0x21, 0x43, 0x65, 0x21, 0x43, 0x65, 1, 1, 0, 7])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_nested_arithmetic_preserves_left_operand_on_cpu(self):
		source = """func void report(bcd24 value):
 asm(
  lda value
  sta $00B
  jsr $F009
  lda value+1
  sta $00B
  jsr $F009
  lda value+2
  sta $00B
  jsr $F009
 )
endfunc
u8 calls = 0
func bcd24 get():
 calls++
 bcd24 inner = 12
 return inner * 10
endfunc
func bcd24 change_a():
 calls++
 a = 1
 return 2
endfunc
bcd24 a = 1000
bcd24 b = 20
bcd24 c = 3
bcd24 four = 1234FF
report(a + (b + c))
report(a - (b + c))
report(four + (b + c))
report(a + get())
report((a + b) + (c * 10))
a += get()
report(a)
a -= (b + c)
report(a)
arr bcd24 extra = [5, 1234FF]
four += extra[1]
report(four)
four -= get()
report(four)
a += change_a()
report(a)
a += a
report(a)
four = 0000FF
four -= 1
report(four)
a *= get()
report(a)
a /= get()
report(a)
asm(
 lda calls
 sta $00B
 jsr $F009
)
"""
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[0x23, 0x10, 0, 0x77, 0x09, 0, 0xff, 0x57, 0x12, 0x20, 0x11, 0, 0x50, 0x10, 0, 0x20, 0x11, 0, 0x97, 0x10, 0, 0xff, 0x68, 0x24, 0xff, 0x48, 0x23, 0x99, 0x10, 0, 0x98, 0x21, 0, 0xff, 0x99, 0x99, 0x60, 0x37, 0x26, 0x98, 0x21, 0, 6])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_add_subtract_expressions_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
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
report_bcd(four * 11)
report_bcd(four / 11)
report_bcd(four * 13)
report_bcd(four / 13)
report_bcd(ordinary * 11)
report_bcd(ordinary / 11)
report_bcd(ordinary * 13)
report_bcd(ordinary / 13)
four *= 11
report_bcd(four)
four /= 11
report_bcd(four)
four = 1234FF
four *= 13
report_bcd(four)
four /= 13
report_bcd(four)
four = 1234FF
report_bcd(four * 3)
report_bcd(four / 3)
report_bcd(four * 7)
report_bcd(four / 7)
report_bcd(ordinary * 3)
report_bcd(ordinary / 3)
report_bcd(ordinary * 7)
report_bcd(ordinary / 7)
four *= 3
report_bcd(four)
four /= 3
report_bcd(four)
four *= 7
report_bcd(four)
four /= 7
report_bcd(four)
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
					[0xff, 0x74, 0x35, 0xff, 0x12, 0x1, 0xff, 0x42, 0x60, 0xff, 0x94, 0x0, 0x89, 0x99, 0x99, 0x9, 0x9, 0x9, 0x87, 0x99, 0x99, 0x23, 0x69, 0x7, 0xff, 0x74, 0x35, 0xff, 0x24, 0x3, 0xff, 0x42, 0x60, 0xff, 0x64, 0x4, 0xff, 0x2, 0x37, 0xff, 0x11, 0x4, 0xff, 0x38, 0x86, 0xff, 0x76, 0x1, 0x97, 0x99, 0x99, 0x33, 0x33, 0x33, 0x93, 0x99, 0x99, 0x57, 0x28, 0x14, 0xff, 0x2, 0x37, 0xff, 0x34, 0x12, 0xff, 0x38, 0x86, 0xff, 0x34, 0x12, 0xff, 0x68, 0x24, 0xff, 0x34, 0x12, 0xff, 0x70, 0x61, 0xff, 0x34, 0x12,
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
			'const bcd24 seed = 0\nconst bcd24 underflow = seed - 1\nbcd24 value = underflow\nasm(lda value)\n',
			'const bcd24 seed = 999999\nconst bcd24 unused = seed + 1\n',
			'const bcd24 seed = 9999FF\nconst bcd24 unused = seed + 1\n',
			'const bcd24 seed = 0\nbcd24 unused = seed - 1\n',
			'const u16 seed = 65535\nconst bcd24 converted = seed[bcd24]\nconst bcd24 unused = converted * 20\n',
			'const p16 seed = 255.5\nconst bcd24 converted = seed[bcd24]\nconst bcd24 unused = converted * 4000\n',
			'const p16 seed = 200.0 + 55.5\nconst bcd24 converted = seed[bcd24]\nconst bcd24 unused = converted * 4000\n',
			'const p16 seed = 128.0 * 2.0 - 1.0\nconst bcd24 converted = seed[bcd24]\nconst bcd24 unused = converted * 4000\n',
			'const u16 base = 65535\nconst u16 alias = base[u16]\nconst bcd24 value = alias[bcd24]\nconst bcd24 overflow = value * 20\n',
			'const p16 base = 255.0\nconst p16 alias = base[p16]\nconst bcd24 value = alias[bcd24]\nconst bcd24 overflow = value * 4000\n',
			'const bcd24 base = 9999FF\nconst bcd24 alias = base[bcd24]\nconst bcd24 overflow = alias + 1\n',
			'const arr bcd24 values = [0, 999999]\nconst arr bcd24 alias = values\nconst u8 idx = 1\nconst bcd24 unused = alias[idx] + 1\n',
			'const arr bcd24 values = [9999FF]\nconst bcd24 unused = values[0] + 1\n',
			'const arr u16 values = [65535]\nconst bcd24 converted = values[0][bcd24]\nconst bcd24 unused = converted * 20\n',
			'const arr p16 values = [255.5]\nconst bcd24 converted = values[0][bcd24]\nconst bcd24 unused = converted * 4000\n',
			'const str text = "A"\nconst c8 letter = text[0]\nconst u8 number = letter[u8]\nconst bcd24 value = number[bcd24]\nconst bcd24 unused = value * 20000\n',
			'const f8 flags = [ready=1]\nconst bcd24 digit = flags[ready][bcd24]\nconst bcd24 top = 999999\nconst bcd24 unused = top + digit\n',
			'const f8 flags = [ready=1]\nconst bcd24 digit = flags[0][bcd24]\nconst bcd24 top = 999999\nconst bcd24 unused = top + digit\n',
			'const f8 flags = [first=0, ready=1]\nconst bcd24 digit = flags[1][bcd24]\nconst bcd24 top = 999999\nconst bcd24 unused = top + digit\n',
			'const str text = "A"\nconst arr u8 values = text[arr u8]\nconst bcd24 value = values[0][bcd24]\nconst bcd24 unused = value * 20000\n',
			'const arr p8 values = [15.5]\nconst str text = values[str]\nconst arr u8 bytes = text[arr u8]\nconst bcd24 value = bytes[0][bcd24]\nconst bcd24 unused = value * 5000\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				tree, _ = analyze_tree(parse(source))
				generate(tree)

	def test_constant_fixed_arithmetic_conversion_respects_rounding_and_wrap(self):
		for expression in ('15.0 + 1.0', '15.5 + 0.5', '0.5 * 2.0', '2.0 / 2.0'):
			source = f'const p8 seed = {expression}\nconst bcd24 converted = seed[bcd24]\nconst bcd24 result = converted * 100000\n'
			with self.subTest(expression=expression): analyze_tree(parse(source))
		for source in (
			'const u16 base = 65535\nconst u8 alias = base[u8]\nconst bcd24 value = alias[bcd24]\nconst bcd24 valid = value * 100\n',
			'const p16 base = 255.0\nconst p8 alias = base[p8]\nconst bcd24 value = alias[bcd24]\nconst bcd24 valid = value * 100\n',
			'const s16 base = -32768\nconst u16 alias = base[u16]\nconst bcd24 value = alias[bcd24]\nconst bcd24 valid = value * 2\n',
			'const arr bcd24 values = [9999FF]\nconst bcd24 valid = values[0] - 1\n',
			'const arr u16 values = [100]\nconst bcd24 converted = values[0][bcd24]\nconst bcd24 valid = converted * 20\n',
			'arr bcd24 values = [999999]\nbcd24 valid = values[0] + 1\n',
			'const f8 flags = [ready=0]\nconst bcd24 digit = flags[ready][bcd24]\nconst bcd24 top = 999999\nconst bcd24 valid = top + digit\n',
			'const str text = "A"\nconst arr b8 values = text[arr b8]\nconst bcd24 value = values[0][bcd24]\nconst bcd24 valid = value * 999999\n',
			'const str text = "A"\nconst arr b8 flags = text[arr b8]\nconst str copy = flags[str]\nconst arr p8 values = copy[arr p8]\nconst bcd24 value = values[0][bcd24]\nconst bcd24 valid = value * 999999\n'):
			with self.subTest(source=source): analyze_tree(parse(source))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_large_constant_scaling_on_cpu(self):
		def encoded(value, suffix):
			value %= 10000 if suffix else 1000000
			return ([255] if suffix else []) + [((value // 100**i // 10) % 10 << 4) | ((value // 100**i) % 10) for i in range(2 if suffix else 3)]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for factor, spelling in ((0, '0'), (1, '1'), (17, '17'), (19, '19'), (23, '23'), (29, '29'), (31, '31'), (99, '99'), (101, '101'), (256, '256'), (1001, '1001'), (12345, '12345'), (999999, '999999'), (49, '$31'), (31, '$000031'), (31, '%11111')):
				source = """func void report(bcd24 value):
 asm(
  lda value
  sta $00B
  jsr $F009
  lda value+1
  sta $00B
  jsr $F009
  lda value+2
  sta $00B
  jsr $F009
 )
endfunc
bcd24 four = 1234FF
bcd24 six = 999999
"""
				expected = []
				for name, number, suffix in (('four', 1234, True), ('six', 999999, False)):
					for op in ('*', '/'):
						source += f'report({name} {op} {spelling})\n{name} {op}= {spelling}\nreport({name})\n{name} = ' + ('1234FF' if suffix else '999999') + '\n'
						result = number * factor if op == '*' else number // factor if factor else 0
						expected += encoded(result, suffix) * 2
				tree, _ = analyze_tree(parse(source))
				for optimize in (True, False):
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree, optimize_assembly_output=optimize))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_remainder_on_cpu(self):
		def encoded(value, suffix):
			return ([255] if suffix else []) + [((value // 100**i // 10) % 10 << 4) | ((value // 100**i) % 10) for i in range(2 if suffix else 3)]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			runner_source = root / 'runner.c'
			runner_source.write_text((ROOT / 'tests/whizlang/codegen_runner.c').read_text().replace('steps < 10000', 'steps < 200000'))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner_source), str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for factor in (0, 1, 2, 7, 31, 999, 10000, 123456, 999999):
				source = """func void report(bcd24 value):
 asm(
  lda value
  sta $00B
  jsr $F009
  lda value+1
  sta $00B
  jsr $F009
  lda value+2
  sta $00B
  jsr $F009
 )
endfunc
bcd24 four = 1234FF
bcd24 six = 999999
""" + ('bcd24 divisor = 0007FF\n' if factor == 7 else f'bcd24 divisor = {factor}\n')
				expected = []
				for name, number, suffix in (('four', 1234, True), ('six', 999999, False)):
					for rhs in (str(factor), 'divisor'):
						source += f'report({name} % {rhs})\n{name} %= {rhs}\nreport({name})\n{name} = ' + ('1234FF' if suffix else '999999') + '\n'
						expected += encoded(number % factor if factor else 0, suffix) * 2
				tree, _ = analyze_tree(parse(source))
				for optimize in (True, False):
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree, optimize_assembly_output=optimize))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected, (factor, optimize))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_variable_multiply_divide_on_cpu(self):
		def encoded(value, suffix):
			return ([255] if suffix else []) + [((value // 100**i // 10) % 10 << 4) | ((value // 100**i) % 10) for i in range(2 if suffix else 3)]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			runner_source = root / 'runner.c'
			runner_source.write_text((ROOT / 'tests/whizlang/codegen_runner.c').read_text().replace('steps < 10000', 'steps < 200000'))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner_source), str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for factor in (0, 1, 2, 7, 31, 999, 10000, 123456, 999999):
				source = """func void report(bcd24 value):
 asm(
  lda value
  sta $00B
  jsr $F009
  lda value+1
  sta $00B
  jsr $F009
  lda value+2
  sta $00B
  jsr $F009
 )
endfunc
bcd24 four = 1234FF
bcd24 six = 999999
""" + ('bcd24 divisor = 0007FF\n' if factor == 7 else f'bcd24 divisor = {factor}\n') + f'const bcd24 fixed = {factor}\narr bcd24 factors = [{factor}]\n'
				expected = []
				for name, number, suffix in (('four', 1234, True), ('six', 999999, False)):
					for rhs in ('divisor', 'fixed', 'factors[0]'):
						for op in ('*', '/'):
							source += f'report({name} {op} {rhs})\n{name} {op}= {rhs}\nreport({name})\n{name} = ' + ('1234FF' if suffix else '999999') + '\n'
							value = number * factor if op == '*' else number // factor if factor else 0
							expected += encoded(value % (10000 if suffix else 1000000), suffix) * 2
				tree, _ = analyze_tree(parse(source))
				for optimize in (True, False):
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree, optimize_assembly_output=optimize))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected, (factor, optimize))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_indexed_values_and_updates_on_cpu(self):
		source = """func void report(bcd24 value):
 asm(
  lda value
  sta $00B
  jsr $F009
  lda value+1
  sta $00B
  jsr $F009
  lda value+2
  sta $00B
  jsr $F009
 )
endfunc
u8 calls = 0
func u8 next_index():
 calls++
 return 1
endfunc
func bcd24 next_value():
 calls++
 return 12
endfunc
func void change(arr bcd24 data):
 data[next_index()] += next_value()
endfunc
const arr bcd24 long_values = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 654321]
arr bcd24 values = [123456, 1234FF, 999999]
bcd24 copy = values[next_index()]
report(copy)
values[next_index()] = next_value()
report(values[1])
values[1] = 1234FF
change(values)
report(values[1])
values[2]++
report(values[2])
values[0] -= values[1]
report(values[0])
bcd24 factor = 2
values[1] *= factor
report(values[1])
values[1] %= 7
report(values[1])
report(values[2] + values[1])
report(long_values[85])
asm(
 lda calls
 sta $00B
 jsr $F009
)
"""
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			runner_source = root / 'runner.c'
			runner_source.write_text((ROOT / 'tests/whizlang/codegen_runner.c').read_text().replace('steps < 10000', 'steps < 200000'))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(runner_source), str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for optimize in (True, False):
				assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
				assembly.write_text(generate(tree, optimize_assembly_output=optimize))
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
					[0xff, 0x34, 0x12, 0x12, 0, 0, 0xff, 0x46, 0x12, 0, 0, 0, 0x10, 0x22, 0x12, 0xff, 0x92, 0x24, 0xff, 0x00, 0x00, 0, 0, 0, 0x21, 0x43, 0x65, 5])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_comparisons_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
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
