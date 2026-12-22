# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import Generator, generate
from src.whizlang.parser import parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class CompoundArithmeticTests(unittest.TestCase):
	def test_typed_scalar_literals_disambiguate_overloads(self):
		source = (
			'func u8 choose(u8 value):\n return 1\nendfunc\n'
			'func u8 choose(u16 value):\n return 2\nendfunc\n'
			'u8 byte_choice = choose(25[u8])\n'
			'u8 word_choice = choose(25[u16])\n'
			's8 negative = -25[s8]\n'
			's16 negative_word = -1234[s16]\n'
			'asm(\n lda byte_choice\n lda word_choice\n lda negative\n lda negative_word\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		character = analyze_tree(parse("c8 letter = 'A'[c8]\n"))[0]
		generate(character)
		self.assertIn('lda #$19', assembly)
		self.assertIn('eor #$FF', assembly)
		fixed = analyze_tree(parse(
			'p8 value = 1.5[p8]\np16 wide = 2[p16]\n'
			'asm(\n lda value\n lda wide\n lda wide+1\n)\n'))[0]
		generate(fixed)
		bcd = analyze_tree(parse(
			'bcd24 value = 123[bcd24]\nasm(\n lda value\n lda value+1\n lda value+2\n)\n'))[0]
		generate(bcd)
		for invalid in ('u8 value = 256[u8]\n',
			's8 value = 128[s8]\n', 's16 value = -32769[s16]\n',
			'p8 value = 16.0[p8]\n', 'bcd24 value = 1000000[bcd24]\n',
			'u8 value = 1.5[u8]\n',
			'u8 value = 1[tile]\n'):
			with self.subTest(source=invalid), self.assertRaises(SemanticError):
				analyze_tree(parse(invalid))

	def test_signed_abs_accessor(self):
		tree, _ = analyze_tree(parse(
			'const s8 negative_byte = -128\n'
			'const s16 negative_word = -32768\n'
			'const u8 byte_magnitude = negative_byte[abs]\n'
			'const u16 word_magnitude = negative_word[abs]\n'
			's8 byte_value = -37\ns16 word_value = -12345\n'
			'u8 byte_result = byte_value[abs]\n'
			'u16 word_result = word_value[abs]\n'
			'asm(\n lda byte_result\n sta $00B\n jsr $F009\n'
			' lda word_result\n sta $00B\n jsr $F009\n'
			' lda word_result+1\n sta $00B\n jsr $F009\n'
			' lda #byte_magnitude\n sta $00B\n jsr $F009\n'
			' lda #word_magnitude[lo]\n sta $00B\n jsr $F009\n'
			' lda #word_magnitude[hi]\n sta $00B\n jsr $F009\n)\n'))
		self.assertEqual(tree['body'][2]['value']['inferred_type'], 'u8')
		self.assertEqual(tree['body'][3]['value']['inferred_type'], 'u16')
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'),
				'-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text(
				'MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\n'
				'SEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'),
				str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'],
				capture_output=True, text=True, check=True)
		self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
			[37, 12345 & 255, 12345 >> 8, 128, 0, 128])
		for source in ('u8 value = 1\nu8 magnitude = value[abs]\n',
			's8 value = -1\nvalue[abs] = 2\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source))

	def test_comparison_conditions_branch_directly(self):
		source = ('u8 value = 3\nu8 limit = 4\n'
			'if value < limit:\n value = 5\nendif\n'
			'asm(\n lda value\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('\tbcc wl_if_body_', assembly)
		self.assertNotIn('wl_compare_true_', assembly)
		self.assertIn('wl_compare_false_', assembly)
		self.assertNotIn('\tlda #$01\n\tsec\n\tjmp wl_if_body_', assembly)

	def test_byte_add_subtract_avoids_general_arithmetic_workspace(self):
		tree, _ = analyze_tree(parse(
			'u8 left = 10\nu8 right = 3\n'
			'u8 sum = left + right\nu8 difference = left - right\n'
			'asm(\n lda sum\n lda difference\n)\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\tadc $00', assembly)
		self.assertIn('\tsbc $00', assembly)
		self.assertNotIn('\tsta $0020', assembly)

		tree, _ = analyze_tree(parse(
			'u8 index = 3\nu8 next_index = index + 1\n'
			'u8 previous_index = index - 1\n'
			'asm(\n lda next_index\n lda previous_index\n)\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\tadc #$01', assembly)
		self.assertIn('\tsbc #$01', assembly)
		self.assertNotIn('\tsta $00\n\tpla\n\tclc\n\tadc $00', assembly)

	def test_constant_byte_shift_emits_direct_rotates(self):
		tree, _ = analyze_tree(parse(
			'u8 value = 3\nu8 left = value << 2\nu8 right = value >> 1\n'
			'asm(\n lda left\n lda right\n)\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('asl ', assembly)
		self.assertIn('lsr ', assembly)
		self.assertNotIn('wl_shift_loop_', assembly)

	def test_word_and_bcd_named_loads_are_direct(self):
		tree, _ = analyze_tree(parse(
			'u16 word_value = $1234\nbcd24 number = 123\n'
			'func u16 return_word():\n return word_value\nendfunc\n'
			'func bcd24 return_bcd():\n return number\nendfunc\n'
			'u16 copied = return_word()\nbcd24 copied_bcd = return_bcd()\n'
			'asm(\n lda copied\n lda copied_bcd\n)\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\tlda $0002\n\tldx $0003', assembly)
		self.assertIn('\tlda $0004\n\tldx $0005\n\tldy $0006', assembly)

	def test_bitwise_expressions_and_compound_assignments(self):
		source = '''u8 and_byte = $F3 & $AA
u8 or_byte = $0F | $A0
u8 left_byte = 1 << 7
u8 right_byte = $81 >> 7
u16 and_word = $0101 & $00F0
u16 or_word = $0101 | $0202
u16 left_word = 1 << 8
u16 right_word = $8000 >> 15
u8 dynamic = 3
u8 shifted = 1
shifted <<= dynamic
shifted |= $81
shifted &= $85
shifted >>= 1
asm(
 lda and_byte
 sta $00B
 jsr $F009
 lda or_byte
 sta $00B
 jsr $F009
 lda left_byte
 sta $00B
 jsr $F009
 lda right_byte
 sta $00B
 jsr $F009
 lda and_word
 sta $00B
 jsr $F009
 lda and_word+1
 sta $00B
 jsr $F009
 lda or_word
 sta $00B
 jsr $F009
 lda or_word+1
 sta $00B
 jsr $F009
 lda left_word
 sta $00B
 jsr $F009
 lda left_word+1
 sta $00B
 jsr $F009
 lda right_word
 sta $00B
 jsr $F009
 lda right_word+1
 sta $00B
 jsr $F009
 lda shifted
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'),
				'-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text(
				'MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\n'
				'SEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'),
				'-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'),
				str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'],
				capture_output=True, text=True, check=True)
		values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
		self.assertEqual(values, [0xA2, 0xAF, 0x80, 1, 0, 0, 3, 3, 0, 1, 1, 0, 0x40])

	def test_bitwise_diagnostics_and_precedence(self):
		for source, message in (
			('p8 value = 1.0\nvalue &= 1\n', 'bitwise assignment'),
			('u8 value = 1 << 256\n', 'shift count'),
			('u16 value = 1\nvalue <<= 256\n', 'shift count'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, message):
				analyze_tree(parse(source))
		tree, _ = analyze_tree(parse('u8 value = 1 | 2 << 3 & 7\n'))
		self.assertEqual(tree['body'][0]['value']['operator'], '|')
		self.assertEqual(tree['body'][0]['value']['right']['operator'], '&')
		self.assertEqual(tree['body'][0]['value']['right']['left']['operator'], '<<')

	def test_byte_bitwise_avoids_general_arithmetic_staging(self):
		tree, _ = analyze_tree(parse(
			'u8 left = 1\nu8 right = 2\nu8 result = left | right\n'
			'asm(\n lda result\n)\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\tora $', assembly)
		self.assertNotIn('\tsta $0024', assembly)

	def test_zero_extended_byte_multiplier_preserves_state(self):
		cases = ((0, 255, False), (1, 128, False), (255, 255, False),
			(0x8001, 128, False), (0xffff, 255, False), (0x1234, 0, False), (0x1234, 255, True))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for left, right, decimal in cases:
				for expression in (False, True):
					with self.subTest(left=left, right=right, expression=expression, decimal=decimal):
						operation = 'value = value * factor[u16]' if expression else 'value *= factor[u16]'
						prefix = f'u16 value = {left}\nu8 factor = {right}\n'
						if decimal: prefix += 'asm(\n sed\n)\n'
						prefix += operation + '\n'
						placeholder = prefix + 'asm(\n lda value\n)\n'
						tree, _ = analyze_tree(parse(placeholder))
						scratch = Generator(tree).arithmetic
						asm = 'asm(\n php\n sta $00B\n jsr $F009\n txa\n sta $00B\n jsr $F009\n tya\n sta $00B\n jsr $F009\n pla\n and #$CB\n sta $00B\n jsr $F009\n'
						asm += ''.join(f' lda ${scratch + i:04X}\n sta $00B\n jsr $F009\n' for i in range(13))
						asm += ' lda value\n sta $00B\n jsr $F009\n lda value+1\n sta $00B\n jsr $F009\n)\n'
						tree, _ = analyze_tree(parse(prefix + asm))
						outputs = []
						for enabled in (False, True):
							generator = Generator(tree)
							assembly = generator.generate(optimize_assembly_output=enabled)
							loop_count = '$08' if enabled else '$10'
							self.assertIn(f'\tldx #{loop_count}\nwl_mul_loop_', assembly)
							multiplier = generator.arithmetic + 4
							shift = '\tclc' if enabled else f'\tlsr ${multiplier + 1:04X}'
							self.assertIn(f'{shift}\n\tror ${multiplier:04X}', assembly)
							(root / 'program.s').write_text(assembly)
							subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
							subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
							result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
							outputs.append([int(line.split('=')[1]) for line in result.stdout.splitlines()])
						self.assertEqual(outputs[0], outputs[1])
						if not decimal:
							self.assertEqual(outputs[1][-2] | outputs[1][-1] << 8, left * right & 0xffff)

	def test_wide_and_signed_multipliers_keep_full_loop(self):
		for source in ('u16 value = 300\nu16 factor = 256\nvalue *= factor\n',
			's16 value = 300\ns8 factor = -1\nvalue *= factor[s16]\n'):
			with self.subTest(source=source):
				tree, _ = analyze_tree(parse(source))
				self.assertIn('\tldx #$10\nwl_mul_loop_', generate(tree))

	def test_cpu_results(self):
		cases = [
			('u8', 250, '+=', 10, 4), ('u16', 65535, '+=', 2, 1),
			('u8', 0, '-=', 1, 255), ('u16', 0, '-=', 1, 65535),
			('u8', 200, '*=', 3, 88), ('u16', 50000, '*=', 3, 18928),
			('u8', 254, '/=', 3, 84), ('u16', 65535, '/=', 255, 257),
			('u8', 254, '%=', 3, 2), ('u16', 65535, '%=', 256, 255),
			('u8', 7, '/=', 0, 0), ('u16', 7, '%=', 0, 0),
			('u8', 255, '*=', 8, 248), ('u16', 50000, '*=', 4, 3392),
			('u8', 255, '/=', 3, 85), ('u16', 65535, '/=', 3, 21845),
			('u8', 255, '%=', 3, 0), ('u16', 65534, '%=', 3, 2),
			('u8', 255, '/=', 8, 31), ('u16', 65535, '/=', 256, 255),
			('u8', 255, '%=', 8, 7), ('u16', 65535, '%=', 256, 255),
			('u16', 1234, '*=', 0, 0), ('u16', 1234, '/=', 1, 1234),
			('s16', -7, '/=', 2, 65532), ('s16', -7, '%=', 2, 65535),
			('s8', -7, '/=', 3, 253), ('s8', -7, '%=', 3, 255),
			('s8', -7, '/=', 2, 252), ('s8', 7, '/=', -3, 253),
			('s16', 7, '/=', -3, 65533), ('s16', -6, '/=', 3, 65534),
			('u8', 255, '/=', 5, 51), ('u16', 65535, '/=', 10, 6553),
			('u8', 254, '%=', 5, 4), ('u16', 65535, '%=', 10, 5),
			('u8', 200, '*=', 5, 232), ('u16', 50000, '*=', 10, 41248),
			('p8', 1.5, '*=', 1.0, 24), ('p16', 1.5, '/=', 1.0, 384),
			('p8', 1.5, '*=', 0.0, 0), ('p8', 1.5, '/=', 0.0, 0), ('p16', 1.5, '%=', 0.0, 0),
			('s16', -7, '/=', -3, 2), ('s16', -7, '%=', -3, 65535),
			('s16', -32768, '/=', -1, 32768),
			('p8', 1.5, '+=', 2.25, 60), ('p16', 1.5, '-=', 0.5, 256),
			('p8', 1.5, '*=', 2.5, 60), ('p16', 1.5, '*=', 2.5, 960),
			('p8', 1.5, '/=', 2.0, 12), ('p16', 1.5, '/=', 2.0, 192),
			('p8', 1.5, '%=', 1.0, 8), ('p16', 1.5, '%=', 1.0, 128),
			('p16', 1.5, '/=', 0.0, 0),
			('p8', 1.125, '*=', 1.125, 20), ('p16', 1.0, '/=', 3.0, 85),
			('u16', 7, '/=', 0, 0), ('u8', 7, '%=', 0, 0),
		]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for type_name, initial, operator, operand, expected in cases:
				with self.subTest(type=type_name, initial=initial, op=operator, operand=operand):
					source = f'{type_name} value = {initial}\nvalue {operator} {operand}\nasm(\n lda value\n sta $00B\n jsr $F009\n'
					if type_name in ('u16', 's16', 'p16'):
						source += ' lda value+1\n sta $00B\n jsr $F009\n'
					source += ')\n'
					tree, _ = analyze_tree(parse(source))
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
					actual = values[0] | (values[1] << 8 if len(values) > 1 else 0)
					self.assertEqual(actual, expected)
			additional = [
				('p16 input = 1.5\np16 value = 1.0 * input\n', 'value', 2, 384),
				('p8 input = 1.5\np8 value = 0.0 * input\n', 'value', 1, 0),
				('const s16 answer = -7 / 2\ns16 value = answer\n', 'value', 2, 65532),
				('const s16 answer = 7 / -3\ns16 value = answer\n', 'value', 2, 65533),
				('const u8 answer = 7 / 0\nu8 value = answer\n', 'value', 1, 0),
				('const p16 answer = 1.5 / 0.0\np16 value = answer\n', 'value', 2, 0),
				('const arr u8 answers = [1 / 0]\nu8 value = answers[0]\n', 'value', 1, 0),
				('u8 calls = 0\nfunc u16 next():\n calls++\n return 1234\nendfunc\nu16 value = next() * 0\n', 'calls', 1, 1),
				('u8 calls = 0\nfunc u16 next():\n calls++\n return 1234\nendfunc\nu16 value = next() / 0\n', 'calls', 1, 1),
				('const u8 divisor = 3\nu16 source = 65535\nu16 value = source / divisor\n', 'value', 2, 21845),
				('u16 value = 0\nfunc u16 next():\n value++\n return 12345\nendfunc\nu16 result = 4 * next()\n', 'value', 2, 1),
				('u16 source = 12345\nu16 value = 4 * source + source / 3\n', 'value', 2, 53495),
				('arr u16 values = [65534]\nvalues[0] %= 3\nu16 value = values[0]\n', 'value', 2, 2),
				('tile picture = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]\nfunc u16 address(tile image):\n return @image\nendfunc\nu8 value = address(picture) == @picture\n', 'value', 1, 1),
				('glyph picture = [........ ........ ........ ........ ........ ........ ........ ........]\nfunc u16 address(glyph image):\n return @image\nendfunc\nu8 value = address(picture) == @picture\n', 'value', 1, 1),
				('const glyph picture = [........ ........ ........ ........ ........ ........ ........ ........]\nfunc u16 address(const glyph image):\n return @image\nendfunc\nu8 value = address(picture) == @picture\n', 'value', 1, 1),
				('func u16 inner(u16 child):\n return child + 7\nendfunc\nfunc u16 outer(u16 parent):\n return inner(parent) + parent\nendfunc\nu16 value = outer(1000)\n', 'value', 2, 2007),
				('func u8 first(u8 left_arg):\n return left_arg + 1\nendfunc\nfunc u8 second(u8 right_arg):\n return right_arg + 2\nendfunc\nu8 value = first(2) + second(4)\n', 'value', 1, 9),
				('func u8 helper(u8 arg):\n return arg + 1\nendfunc\nfunc u8 outer(arr u8 data):\n return helper(3) + data[1]\nendfunc\narr u8 values = [1, 42]\nu8 value = outer(values)\n', 'value', 1, 46),
				('const arr u8 values = [10, 20, 30]\nu8 idx = 1\nu8 value = values[idx]\n', 'value', 1, 20),
				('const arr u16 values = [$1234, $BEEF]\nu8 idx = 1\nu16 value = values[idx]\n', 'value', 2, 48879),
				('const arr s16 values = [-300]\ns16 value = values[0]\n', 'value', 2, 65236),
				('const arr p8 values = [1.5 * 2.5]\np8 value = values[0]\n', 'value', 1, 60),
				('const arr p16 values = [1.5 * 2.5]\np16 value = values[0]\n', 'value', 2, 960),
				('const arr c8 values = [\'A\', \'B\']\nc8 value = values[1]\n', 'value', 1, 59),
				('const u8 base = 10\nconst arr u8 values = [base, base + 5]\nu8 value = values[1]\n', 'value', 1, 15),
				('const arr u8 values = [1, 2, 3]\nu8 value = values[len]\n', 'value', 1, 3),
				('const arr u8 values = []\nu8 value = values[len]\n', 'value', 1, 0),
				('const arr u8 values = [' + ','.join(['1'] * 254 + ['42']) + ']\nu8 idx = 254\nu8 value = values[idx]\n', 'value', 1, 42),
				('const arr u16 values = [' + ','.join(['1'] * 254 + ['$BEEF']) + ']\nu8 idx = 254\nu16 value = values[idx]\n', 'value', 2, 48879),
				('const arr u16 values = [42, 1234]\nfunc u16 read(arr u16 data):\n return data[1]\nendfunc\nu16 value = read(values)\n', 'value', 2, 1234),
				('const arr u8 values = [1, 2, 3]\nu8 value = 0\nfor item in values:\n value += item\nendfor\n', 'value', 1, 6),
				('const arr u8 values = [1, 2]\nu8 value = @values == @values\n', 'value', 1, 1),
				('f8 flags = [jump = 1, run = 0, shoot = 1]\nu8 value = flags\n', 'value', 1, 5),
				('f8 flags = [jump = 1, run = 0, shoot = 1]\nb8 value = flags[shoot]\n', 'value', 1, 1),
				('f8 flags = [jump = 1, run = 0, shoot = 1]\nflags[run] = 1\nflags[jump] = 0\nu8 value = flags\n', 'value', 1, 6),
				('f8 flags = [jump = 1, run = 0, shoot = 1]\nu8 idx = 2\nflags[idx] = 0\nu8 value = flags\n', 'value', 1, 1),
				('f8 flags = [jump = 1, run = 0, shoot = 1]\nu8 idx = 8\nflags[idx] = 1\nb8 value = flags[idx]\n', 'value', 1, 0),
				('u8 idx = 1\nf8 flags = [jump = 1, run = 0]\nfunc u8 next():\n idx = 0\n return 1\nendfunc\nflags[idx] = next()\nu8 value = flags\n', 'value', 1, 3),
				('u8 initial = 1\nf8 flags = [jump = initial, run = 0]\nu8 value = flags\n', 'value', 1, 1),
				('f8 flags = [jump = 1, run = 0]\nb8 value = flags[0]\n', 'value', 1, 1),
				('f8 flags = [jump = 1]\nflags[7] = 1\nu8 value = flags\n', 'value', 1, 129),
				('u8 calls = 0\nfunc u8 next():\n calls++\n return 1\nendfunc\nf8 flags = [jump = 1, run = 0]\nflags[next()] = 1\n', 'calls', 1, 1),
				('u8 calls = 0\nfunc u8 next():\n calls++\n return 1\nendfunc\nf8 flags = [jump = 1, run = 1]\nb8 value = flags[next()]\n', 'calls', 1, 1),
				('func u16 get():\n return 4660\nendfunc\nu16 value = get()\n', 'value', 2, 4660),
				('func s16 get():\n return -300\nendfunc\ns16 value = get()\n', 'value', 2, 65236),
				('func p16 get():\n return 1.5\nendfunc\np16 value = get()\n', 'value', 2, 384),
				('func u16 get():\n return 300\nendfunc\nfunc u16 outer():\n return get() + 50\nendfunc\nu16 value = outer()\n', 'value', 2, 350),
				('func u16 get():\n return 300\nendfunc\nfunc u16 twice(u16 number):\n return number * 2\nendfunc\nu16 value = twice(get())\n', 'value', 2, 600),
				('u8 calls = 0\nfunc u16 get():\n calls++\n return 4660\nendfunc\nu16 value = get()\n', 'calls', 1, 1),
				('u8 calls = 0\nfunc u16 get():\n calls++\n return 300\nendfunc\nu16 value = get() + get()\n', 'value', 2, 600),
				('u8 calls = 0\nfunc u16 get():\n calls++\n return 300\nendfunc\nu16 value = get() + get()\n', 'calls', 1, 2),
				('func u16 get():\n return 1234\nendfunc\narr u16 values = [0, 0]\nu8 idx = 1\nvalues[idx] = get()\nu16 value = values[idx]\n', 'value', 2, 1234),
				('func u16 get():\n return 300\nendfunc\nu8 value = get() > 255\n', 'value', 1, 1),
				('u8 calls = 0\nfunc u16 get():\n calls++\n return 4660\nendfunc\nu8 value = get()[hi]\n', 'calls', 1, 1),
				('func u16 get():\n return 4660\nendfunc\nu8 value = get()[hi]\n', 'value', 1, 18),
				('func u16 get():\n return 4660\nendfunc\nu8 value = get()[lo]\n', 'value', 1, 52),
				('u8 storage = 0\nfunc u16 address():\n return @storage\nendfunc\nu8 value = address() == @storage\n', 'value', 1, 1),
				('func u16 get():\n return 256\nendfunc\nu8 value = 0\nif get():\n value = 1\nfi\n', 'value', 1, 1),
				('func u8 get():\n return 255\nendfunc\nfunc u16 wide():\n return get()\nendfunc\nu16 value = wide()\n', 'value', 2, 255),
				('u8 value = 0\nfor idx in 0..5:\n value += idx\nendfor\n', 'value', 1, 10),
				('u8 value = 0\nfor idx in 5..2:\n value++\nendfor\n', 'value', 1, 0),
				('u8 value = 0\nfor idx in 254..256:\n value++\nendfor\n', 'value', 1, 2),
				('u16 value = 0\nfor idx in 0..256:\n value++\nendfor\n', 'value', 2, 256),
				('u8 value = 0\nfor outer in 0..2:\n for inner in 0..3:\n  value++\n endfor\nendfor\n', 'value', 1, 6),
				('u8 value = 0\narr u8 numbers = [2, 3, 4]\nfor item in numbers:\n value += item\nendfor\n', 'value', 1, 9),
				('u8 value = 0\nfor item in [2, 3, 4]:\n value += item\nendfor\n', 'value', 1, 9),
				('u8 value = 0\nfor item in "AB":\n value += item\nendfor\n', 'value', 1, 117),
				('u8 value = 0\nstr text = "ABC"\nfor item in text:\n text = ""\n value++\nendfor\n', 'value', 1, 3),
				('u8 limit = 3\nu8 value = 0\nfor idx in 0..limit:\n limit = 0\n value++\nendfor\n', 'value', 1, 3),
				('u8 calls = 0\nfunc u8 limit():\n calls++\n return 3\nendfunc\nu8 value = 0\nfor idx in 0..limit():\n value++\nendfor\n', 'calls', 1, 1),
				('u8 idx = 12\nu8 value = 0\nfor idx in 1..2:\n asm(\n lda idx\n sta value\n )\nendfor\n', 'value', 1, 1),
				('arr u8 numbers = []\nu8 value = 0\nfor item in numbers:\n value++\nendfor\n', 'value', 1, 0),
				('arr u8 numbers = [1, 2, 3]\nu8 value = 0\nfunc void sum(arr u8 data):\n for item in data:\n  value += item\n endfor\nendfunc\nsum(numbers)\n', 'value', 1, 6),
				('u16 value = 255\nvalue++\n', 'value', 2, 256),
				('p8 value = 1.0\nvalue++\n', 'value', 1, 17),
				('arr u8 values = [10, 20, 30]\nu8 idx = 1\nu8 value = values[idx]\n', 'value', 1, 20),
				('const u8 maximum = 255\narr u8 values = [9]\nu8 value = values[maximum + 1]\n', 'value', 1, 9),
				('arr u8 values = [10, 20, 30]\nu8 idx = 1\nvalues[idx] = 77\nu8 value = values[1]\n', 'value', 1, 77),
				('arr u16 values = [1000, 2000]\nu8 idx = 1\nu16 value = values[idx]\n', 'value', 2, 2000),
				('arr u16 values = [1000, 2000]\nu8 idx = 1\nvalues[idx] = 1234\nu16 value = values[1]\n', 'value', 2, 1234),
				('arr u16 values = [1000, 2000]\nu8 idx = 1\nvalues[idx] += 40\nu16 value = values[1]\n', 'value', 2, 2040),
				('arr u8 values = [1, 2]\nu8 value = values[len]\n', 'value', 1, 2),
				('str text = "AB"\nu8 idx = 1\ntext[idx] = \'C\'\nc8 value = text[idx]\n', 'value', 1, 60),
				('const str text = "AB"\nu8 idx = 1\nc8 value = text[idx]\n', 'value', 1, 59),
				('const str text = "AB"\nu8 value = text[len]\n', 'value', 1, 2),
				('arr u8 values = [1, 2]\nfunc void change(arr u8 data):\n data[1] = 42\nendfunc\nchange(values)\nu8 value = values[1]\n', 'value', 1, 42),
				('arr u16 values = [1, 2]\nfunc void change(arr u16 data):\n data[1] = 1234\nendfunc\nchange(values)\nu16 value = values[1]\n', 'value', 2, 1234),
				('const str text = "' + 'A' * 254 + 'B"\nu8 idx = 254\nc8 value = text[idx]\n', 'value', 1, 59),
				('str text = "AB"\nfunc void change(str data):\n data[1] = \'C\'\nendfunc\nchange(text)\nc8 value = text[1]\n', 'value', 1, 60),
				('arr u8 values = [1, 2]\nu8 idx = 0\nfunc u8 next():\n idx = 1\n return 9\nendfunc\nvalues[idx] = next()\nu8 value = values[0]\n', 'value', 1, 9),
				('arr u8 values = [1, 2]\nu8 idx = 0\nfunc u8 next():\n idx = 1\n return 9\nendfunc\nvalues[idx] += next()\nu8 value = values[0]\n', 'value', 1, 10),
				('u8 count = 0\nfunc u8 next():\n count += 1\n return 1\nendfunc\narr u16 values = [1000, 2000]\nu16 value = values[next()]\n', 'count', 1, 1),
				('u8 value = 3 && 5\n', 'value', 1, 1),
				('u8 value = 0 || 9\n', 'value', 1, 1),
				('u8 value = 0 && 9\n', 'value', 1, 0),
				('u16 wide = 256\nu8 value = wide && 1\n', 'value', 1, 1),
				('u8 value = (256 + 0) && 1\n', 'value', 1, 1),
				('u8 value = (256 + 0) > (255 + 0)\n', 'value', 1, 1),
				('u16 wide = 256\nu8 value = 0\nif wide:\n value = 1\nfi\n', 'value', 1, 1),
				('u8 counter = 0\nfunc u8 next():\n counter += 1\n return 1\nendfunc\nu8 value = 0 && next()\n', 'counter', 1, 0),
				('u8 counter = 0\nfunc u8 next():\n counter += 1\n return 1\nendfunc\nu8 value = 1 || next()\n', 'counter', 1, 0),
				('u8 counter = 0\nfunc u8 next():\n counter += 1\n return 1\nendfunc\nu8 value = 1 && next()\n', 'counter', 1, 1),
				('s8 left = -1\nu8 right = 255\nu8 value = left < right\n', 'value', 1, 1),
				('s8 left = -1\nu8 right = 255\nu8 value = left == right\n', 'value', 1, 0),
				('s8 left = -1\nu8 right = 255\nu8 value = right > left\n', 'value', 1, 1),
				('s16 left = -1\nu16 right = 65535\nu8 value = left < right\n', 'value', 1, 1),
				('s16 left = -1\nu16 right = 65535\nu8 value = right == left\n', 'value', 1, 0),
				('s8 left = -1\nu16 right = 255\nu8 value = left == right\n', 'value', 1, 1),
				('u8 left = 200\nu8 value = left * 3\n', 'value', 1, 88),
				('u16 left = 50000\nu16 value = left * 3\n', 'value', 2, 18928),
				('u8 left = 254\nu8 value = left / 3\n', 'value', 1, 84),
				('u16 left = 65535\nu16 value = left / 255\n', 'value', 2, 257),
				('u16 left = 65535\nu16 value = left % 256\n', 'value', 2, 255),
				('s8 left = -7\ns8 value = left / 3\n', 'value', 1, 253),
				('s8 left = -17\ns8 value = left / 8\n', 'value', 1, 253),
				('s16 left = -7\ns16 value = left % -3\n', 'value', 2, 65535),
				('u16 left = 7\nu16 value = left / 0\n', 'value', 2, 0),
				('u8 left = 7\nu8 value = left % 0\n', 'value', 1, 0),
				('p8 left = 1.5\np8 value = left * 2.5\n', 'value', 1, 60),
				('p16 left = 1.5\np16 value = left / 2.0\n', 'value', 2, 192),
				('p16 left = 1.0\np16 value = left / 3.0\n', 'value', 2, 85),
				('p8 left = 1.5\np8 value = left + 2.25\n', 'value', 1, 60),
				('u16 left = 20\nu16 value = (left + 10) * (left - 5)\n', 'value', 2, 450),
				('u16 left = 256\nu8 value = left > 255\n', 'value', 1, 1),
				('u16 left = 256\nu8 value = left < 257\n', 'value', 1, 1),
				('u16 left = 256\nu8 value = left == 256\n', 'value', 1, 1),
				('u16 left = 255\nu8 value = left >= 256\n', 'value', 1, 0),
				('s8 left = -7\nu8 value = left < 3\n', 'value', 1, 1),
				('s16 left = -7\nu8 value = left > -8\n', 'value', 1, 1),
				('p16 left = 1.5\nu8 value = left >= 1.5\n', 'value', 1, 1),
				('u8 counter = 0\nfunc u8 next():\n counter += 1\n return counter\nendfunc\nu16 left = 1000\nu16 value = left * next()\n', 'counter', 1, 1),
				('p8 value = 0.0\nfunc p8 twice(p8 number):\n return number * 2.0\nendfunc\nvalue = twice(1.5)\n', 'value', 1, 48),
				('u16 value = 65535\nvalue = value + 2\n', 'value', 2, 1),
				('u16 value = 256\nvalue = value - 257\n', 'value', 2, 65535),
				('u16 first = 1000\nu16 second = 300\nu16 value = first + (second - 45)\n', 'value', 2, 1255),
				('s8 small = -1\nu16 value = 1\nvalue = value + small\n', 'value', 2, 256),
				('u16 value = 4\nvalue = value + value\n', 'value', 2, 8),
				('u16 value = 7\nvalue += value + 2\n', 'value', 2, 16),
				('u16 value = 0\nfunc void set(u16 number):\n value = number\nendfunc\nset(300 + 1000)\n', 'value', 2, 1300),
				('arr u16 values = [500]\nvalues[0] = 1234\n', 'values+1', 2, 1234),
				('s8 other = -1\nu16 value = 1\nvalue += other\n', 'value', 2, 256),
				('arr u16 values = [500]\nvalues[0] /= 4\n', 'values+1', 2, 125),
				('const p8 factor = 2.5\np8 value = 1.5\nvalue *= factor\n', 'value', 1, 60),
				('const s8 divisor = -3\ns8 value = -7\nvalue %= divisor\n', 'value', 1, 255),
			]
			for source, address, width, expected in additional:
				with self.subTest(source=source):
					source += f'asm(\n lda {address}\n sta $00B\n jsr $F009\n'
					if width == 2: source += f' lda {address}+1\n sta $00B\n jsr $F009\n'
					source += ')\n'
					tree, _ = analyze_tree(parse(source))
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
					self.assertEqual(values[0] | (values[1] << 8 if width == 2 else 0), expected)


if __name__ == '__main__': unittest.main()
