# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.allocator import allocate
from src.whizlang.codegen import CodegenError, Generator, generate
from src.whizlang.parser import parse, parse_file
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class ByteAccessorTests(unittest.TestCase):
	def test_types_names_and_const_writes(self):
		for type_name in ('u16', 's16', 'p16', 'word'):
			tree, _ = analyze_tree(parse(f'{type_name} number = 1\nu8 result = number[lo] + number[hi]\n'))
			value = tree['body'][1]['value']
			self.assertEqual((value['left']['inferred_type'], value['right']['inferred_type']), ('u8', 'u8'))
		for source in ('u8 number = 1\nu8 value = number[hi]\n',
			'const u16 number = 1\nnumber[lo] = 2\n',
			'func u16 get():\n return 1\nendfunc\nget()[hi] = 2\n',
			'const arr u16 data = [1]\ndata[0][hi] = 2\n',
			'u8 value = low_byte(1)\n', 'u8 value = high_byte(1)\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze_tree(parse(source))
		analyze_tree(parse('u8 lo = 0\narr u8 data = [1]\nu8 value = data[lo]\n'))
		analyze_tree(parse('func u8 low_byte(u8 value):\n return value\nendfunc\nu8 value = low_byte(1)\n'))

	def test_constant_byte_views_and_constant_initializers(self):
		source = ('const u16 original = $ABCD\nconst u8 upper = original[hi]\n'
			'const p16 fixed_value = 1.5\nconst u8 fraction = fixed_value[lo]\n'
			'const p16 encoded = original[hi]\nconst arr u16 words = [$BEEF]\n'
			'const u8 array_high = words[0][hi]\n'
			'asm(\n lda #upper\n lda #fraction\n lda #<encoded\n lda #array_high\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('lda #$AB', assembly)
		self.assertIn('lda #$80', assembly)
		self.assertIn('lda #$BE', assembly)

	def test_addressed_parameter_byte_does_not_share_its_slot(self):
		source = ('func u16 address(u16 input):\n return @input[hi]\nendfunc\n'
			'func u16 other(u16 argument):\n return argument\nendfunc\n'
			'u16 first = address(1)\nu16 second = other(2)\nasm(\n lda first\n lda second\n)\n')
		entries, _ = allocate(source)
		params = {entry['name']: entry for entry in entries if entry['category'] == 'parameter'}
		self.assertTrue(set(range(params['input']['address'], params['input']['address'] + 2)).isdisjoint(
			range(params['argument']['address'], params['argument']['address'] + 2)))

	def test_inline_asm_byte_access_and_safety(self):
		source = ('const u16 ADDRESS = $1234\nu16 pointer = $ABCD\nasm(\n lda pointer[lo]\n lda pointer[hi]\n'
			' lda #ADDRESS[lo]\n lda #ADDRESS[hi]\n .byte "pointer[hi]"\n)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		assembly = generator.generate()
		entries = generator.allocator.entries
		addr = next(e['address'] for e in entries if e['name'] == 'pointer')
		self.assertIn(f'lda ${addr:04X}', assembly)
		self.assertIn(f'lda ${addr + 1:04X}', assembly)
		self.assertIn('lda #$34', assembly)
		self.assertIn('lda #$12', assembly)
		self.assertIn('.byte "pointer[hi]"', assembly)
		for source in ('u8 value = 1\nasm(\n lda value[hi]\n)\n', 'asm(\n lda missing[lo]\n)\n'):
			with self.subTest(source=source), self.assertRaises(CodegenError):
				tree, _ = analyze_tree(parse(source))
				generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_reads_writes_array_expressions_and_inline_asm(self):
		source = '''const u16 limit = $1234
u16 number = $ABCD
arr u16 words = [$1234, $BEEF]
u8 calls = 0
func u8 next():
 calls++
 return 1
endfunc
func u16 get():
 calls++
 return $5678
endfunc
func void report(u8 value):
 asm(
 lda value
 sta $00B
 jsr $F009
 )
endfunc
report(number[lo])
report(number[hi])
report(limit[hi])
report(get()[hi])
number[hi] = $12
number[lo] += 1
words[next()][hi] = $44
words[next()][lo] += 1
report(number[lo])
report(number[hi])
report(words[1][lo])
report(words[1][hi])
report(calls)
u16 array_address = @words[next()][hi]
u8 array_equal = array_address == @words[1] + 1
report(array_equal)
report(calls)
u16 address = @number[hi]
u8 equal = address == @number + 1
report(equal)
asm(
 lda number[lo]
 sta $00B
 jsr $F009
 lda #limit[hi]
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			actual = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(actual, [0xCD, 0xAB, 0x12, 0x56, 0xCE, 0x12, 0xF0, 0x44, 3, 1, 4, 1, 0xCE, 0x12])


	def test_bcd24_accessor_validation_and_constants(self):
		source = ("const bcd24 original = [$12, $34, $FF]\n"
			"const u8 upper = original[hi]\nconst u8 middle = original[mid]\nconst u8 lower = original[lo]\n"
			"asm(\n lda #upper\n lda #middle\n lda #lower\n lda #original[hi]\n lda #original[mid]\n lda #original[lo]\n)\n")
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		for byte in ('$12', '$34', '$FF'):
			self.assertGreaterEqual(assembly.count('lda #' + byte), 2)
		for source in ('u16 value = 1\nu8 byteval = value[mid]\n',
			'const bcd24 value = 123456\nvalue[mid] = 1\n',
			'u16 value = 1\nasm(\n lda value[mid]\n)\n'):
			with self.subTest(source=source), self.assertRaises((SemanticError, CodegenError)):
				tree, _ = analyze_tree(parse(source))
				generate(tree)
		analyze_tree(parse('u8 mid = 0\narr u8 data = [1]\nu8 value = data[mid]\n'))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_accessors_and_f033_wrapper_on_cpu(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('''import text
const bcd24 fixed_score = [$12, $34, $FF]
bcd24 score = fixed_score
func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
report(score[lo])
report(score[mid])
report(score[hi])
report(fixed_score[hi])
score[hi] = $56
score[mid] += 1
u16 base = @score
u16 high = @score[hi]
u16 mid = @score[mid]
report(high == base + 2)
report(mid == base + 1)
_format_score_for_display(score[hi], score[mid], score[lo])
asm(
 lda #fixed_score[hi]
 sta $00B
 jsr $F009
 lda score[mid]
 sta $00B
 jsr $F009
)
''')
			tree, _ = analyze_tree(parse_file(source))
			runner = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner = runner.replace('bios[0x12] = 0x60;', 'bios[0x33] = 0x60;\n\tbios[0x12] = 0x60;')
			runner = runner.replace('if (machine.cpu.pc == 0xF009) {',
				'if (machine.cpu.pc == 0xF033) printf("score=%u,%u,%u\\n", machine.cpu.a, machine.cpu.x, machine.cpu.y);\n\t\tif (machine.cpu.pc == 0xF009) {')
			(root / 'runner.c').write_text(runner)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout.splitlines(), ['wait counter=255', 'wait counter=52', 'wait counter=18',
				'wait counter=18', 'wait counter=1', 'wait counter=1', 'score=86,53,255', 'wait counter=18', 'wait counter=53'])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bios_bitmap_wrapper_passes_pointer_bytes(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'main.wl').write_text('import "graphics.wl"\n_two_plane_bitmap_copy(8, 20, 16, 8, $1234, $ABCD)\n')
			tree, _ = analyze_tree(parse_file(root / 'main.wl'))
			runner = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner = runner.replace('bios[0x12] = 0x60;', 'bios[0x15] = 0x60;\n\tbios[0x12] = 0x60;')
			runner = runner.replace('if (machine.cpu.pc == 0xF009) {',
				'if (machine.cpu.pc == 0xF015) printf("copy x=%u y=%u width=%u height=%u ptr=%u,%u,%u,%u\\n", machine.cpu.x, machine.cpu.y, machine.ram[0x1C], machine.ram[0x1D], machine.ram[0], machine.ram[1], machine.ram[2], machine.ram[3]);\n\t\tif (machine.cpu.pc == 0xF009) {')
			(root / 'runner.c').write_text(runner)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout, 'copy x=8 y=20 width=16 height=8 ptr=52,18,205,171\n')


if __name__ == '__main__': unittest.main()
