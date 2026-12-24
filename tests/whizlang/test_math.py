import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.parser import parse_file
from src.whizlang.typecheck import analyze_tree


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class MathLibraryTests(unittest.TestCase):
	def test_distance_signed_unsigned_and_wide_overloads(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''
import math

func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc

func void reportword(u16 value):
 report(value[lo])
 report(value[hi])
endfunc

func void reportbcd(bcd24 value):
 report(value[lo])
 report(value[mid])
 report(value[hi])
endfunc

s8 signedbyte_neg = -128
s8 signedbyte_low = -100
s8 signedbyte_high = 127
s8 signedbyte_midnegative = -50
s8 signedbyte_midpositive = 50
u8 unsignedbyte_max = 255
s16 signedword_min = -32768
s16 signedword_max = 32767
u16 unsignedword_max = 65535

report(distance(signedbyte_neg, signedbyte_high))
report(distance(signedbyte_low, signedbyte_midnegative))
report(distance(signedbyte_low, signedbyte_midpositive))
reportword(distance(signedbyte_neg, signedbyte_high))
reportword(distance(signedword_min, signedword_max))
reportword(distance(signedbyte_neg, unsignedbyte_max))
reportword(distance(unsignedbyte_max, signedbyte_neg))
reportword(distance(signedbyte_neg, signedword_max))
reportword(distance(signedword_max, signedbyte_neg))
reportword(distance(unsignedbyte_max, signedword_min))
reportword(distance(signedword_min, unsignedbyte_max))
reportbcd(distance(unsignedword_max, signedbyte_neg))
reportbcd(distance(signedbyte_neg, unsignedword_max))
reportbcd(distance(unsignedword_max, signedword_min))
reportbcd(distance(signedword_min, unsignedword_max))
p8 sqrt_sample = sqrt_fixed_point[144]
p8 sqrt_max = sqrt_fixed_point_max
report(sqrt_sample)
report(sqrt_max)
u8 integer_sqrt_sample = sqrt_integer[144]
u8 integer_sqrt_max = sqrt_integer_max
report(integer_sqrt_sample)
report(integer_sqrt_max)
u16 double_sqrt_sample = sqrt_two_times_int[144]
u16 double_sqrt_max = sqrt_two_times_int_max
reportword(double_sqrt_sample)
reportword(double_sqrt_max)
p16 fixed_sqrt_sample = sqrt_two_times_fixed[144]
p16 fixed_sqrt_max = sqrt_two_times_fixed_max
report(fixed_sqrt_sample[lo])
report(fixed_sqrt_sample[hi])
report(fixed_sqrt_max[lo])
report(fixed_sqrt_max[hi])
''', encoding='ascii')
			tree, _ = analyze_tree(parse_file(source))
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n', encoding='ascii')

			expected = [
				255,
				50,
				150,
				255, 0,
				255, 255,
				127, 1,
				127, 1,
				127, 128,
				127, 128,
				255, 128,
				255, 128,
				99, 86, 6,
				99, 86, 6,
				3, 131, 9,
				3, 131, 9,
				192, 255,
				12, 15,
				204, 0,
				105, 1,
				166, 203,
				249, 255,
			]

			for optimize in (True, False):
				assembly = root / ('optimized.s' if optimize else 'unoptimized.s')
				obj = root / ('optimized.o' if optimize else 'unoptimized.o')
				rom = root / ('optimized.bin' if optimize else 'unoptimized.bin')
				assembly.write_text(generate(tree, optimize_assembly_output=optimize), encoding='ascii')
				subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
				subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
				result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True)
				self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
				actual = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
				self.assertEqual(actual, expected)
