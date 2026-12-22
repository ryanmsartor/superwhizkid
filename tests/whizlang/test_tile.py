# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, generate
from src.whizlang.parser import ParseError, parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]
PATTERN = '[01230123 10000000 20000000 30000000 00000001 00000002 00000003 33333333]'
VISUAL = '[.1230123 1....... 2....... 3....... .......1 .......2 .......3 33333333]'
EXPECTED = [0x55, 0x80, 0x00, 0x80, 0x01, 0x00, 0x01, 0xFF,
	0x33, 0x00, 0x80, 0x80, 0x00, 0x01, 0x01, 0xFF]


class TileTests(unittest.TestCase):
	def test_glyph_plane_accessors_copy_tile_halves(self):
		source = (f'tile image = {PATTERN}\n'
			'glyph first = image[g0]\nglyph second = image[g1]\n'
			'u8 first_byte = image[g0][0]\nu8 second_byte = image[g1][0]\n'
			'asm(\n lda first_byte\n lda second_byte\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('adc #$08', assembly)
		self.assertEqual(tree['body'][1]['value']['inferred_type'], 'glyph')
		self.assertEqual(tree['body'][2]['value']['inferred_type'], 'glyph')
		with self.assertRaisesRegex(SemanticError, 'cannot be assigned'):
			analyze_tree(parse(f'tile image = {PATTERN}\nimage[g0] = 0[glyph]\n'))
		with self.assertRaisesRegex(SemanticError, 'g0 and g1 require a tile'):
			analyze_tree(parse('glyph image = [........ ........ ........ ........ ........ ........ ........ ........]\nglyph first = image[g0]\n'))

	def test_packed_tile_accepts_whitespace(self):
		source = ('const tile icon = [$55 128 0 128 1 0 1 255 '
			'$33 0 128 128 0 1 1 %11111111]\nu16 ptr = @icon\nasm(\n lda ptr\n)\n')
		tree, _ = analyze_tree(parse(source))
		self.assertIn(', '.join(f'${value:02X}' for value in EXPECTED), generate(tree))

	def test_packed_tile_bytes(self):
		source = ('const tile icon = [$55, 128, 0, 128, 1, 0, 1, 255, '
			'$33, 0, 128, 128, 0, 1, 1, %11111111]\nu16 ptr = @icon\nasm(\n lda ptr\n)\n')
		tree, _ = analyze_tree(parse(source))
		self.assertIn(', '.join(f'${value:02X}' for value in EXPECTED), generate(tree))
		with self.assertRaises(ParseError): parse('tile x = [0, 1]\n')

	def test_tile_bytes_are_indexed_u8_values(self):
		tree, _ = analyze_tree(parse(
			f'tile mutable = {PATTERN}\nu8 index = 15\n'
			'u8 last = mutable[index]\nmutable[8] = 0xA5\nmutable[9]--\n'
			'u16 address = @mutable[9]\n'))
		nodes = {node.get('name'): node for node in tree['body'] if node.get('name')}
		self.assertEqual(nodes['last']['value']['inferred_type'], 'u8')
		self.assertEqual(nodes['address']['value']['inferred_type'], 'u16')
		generate(tree)
		with self.assertRaisesRegex(SemanticError, 'out of bounds'):
			analyze_tree(parse(f'tile image = {PATTERN}\nu8 bad = image[16]\n'))

	def test_dots_match_zero_in_tiles_and_arrays(self):
		source = (f't128 picture = {VISUAL}\nconst arr tile icons = [{VISUAL}]\n'
			'arr t128 copies = [icons[0], ' + VISUAL + ']\n')
		tree, _ = analyze_tree(parse(source))
		numeric, _ = analyze_tree(parse(f'tile picture = {PATTERN}\n'))
		rows = numeric['body'][0]['value']['rows']
		self.assertEqual(tree['body'][0]['value']['rows'], rows)
		self.assertEqual(tree['body'][1]['value']['items'][0]['rows'], rows)
		self.assertEqual(tree['body'][2]['value']['items'][1]['rows'], rows)
		for bad in ('[....... ' + '........ ' * 7 + ']', '[...4.... ' + '........ ' * 7 + ']',
			'[#....... ' + '........ ' * 7 + ']'):
			with self.subTest(bad=bad), self.assertRaises((ParseError, ValueError)):
				parse('tile picture = ' + bad + '\n')

	def test_constant_tile_requires_a_constant_initializer(self):
		for source, message in (
			(f'tile mutable = {PATTERN}\nconst tile solid = mutable\nu16 ptr = @solid\n', 'requires a constant tile'),
			('const tile first = second\nconst tile second = first\nu16 ptr = @first\n', 'circular constant'),
			('const tile solid\nu16 ptr = @solid\n', 'requires an initializer'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda ptr\n)\n'))
				generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_ram_rom_copy_and_reference_parameter(self):
		read_bytes = ''.join(f' ldy #${i:02X}\n lda ($000),y\n sta $00B\n jsr $F009\n' for i in range(16))
		source = (f'const tile frozen = {PATTERN}\nconst tile alias = frozen\n'
			'const tile blank = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]\n'
			f'tile picture = {VISUAL}\ntile duplicate = frozen\ntile target = {PATTERN}\n'
			f'tile art = {PATTERN}\ntile snapshot = art\n'
			'func void report(u16 ptr):\n asm(\n lda ptr\n sta $000\n lda ptr+1\n sta $001\n'
			+ read_bytes + ')\nendfunc\n'
			'func void clear(tile image):\n image = blank\nendfunc\n'
			'func void copy(tile destination, tile source):\n destination = source\nendfunc\n'
			'func void inspect(tile image):\n report(@image)\nendfunc\n'
			'func void show(u8 before, tile image, u8 after):\n report(@image)\n clear(image)\n'
			' asm(\n lda before\n sta $00B\n jsr $F009\n lda after\n sta $00B\n jsr $F009\n)\nendfunc\n'
			'target = picture\ncopy(picture, picture)\nreport(@picture)\nreport(@frozen)\nreport(@duplicate)\n'
			'report(@target)\nreport(@alias)\ninspect(frozen)\nshow(4, picture, 9)\nreport(@picture)\n'
			'report(@snapshot)\nart = blank\nsnapshot = art\nreport(@snapshot)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertEqual(assembly, generate(tree))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(config), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			actual = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(actual, EXPECTED * 7 + [4, 9] + [0] * 16 + EXPECTED + [0] * 16)


if __name__ == '__main__': unittest.main()
