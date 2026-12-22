# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, generate
from src.whizlang.lexer import Lexer, TokenType
from src.whizlang.parser import ParseError, parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]
PATTERN = '[10000001 01000010 00100100 00011000 11111111 00000000 %10101010 %01010101]'
VISUAL = '[#......# .#....#. ..#..#.. ...##... ######## ........ #0#0#0#0 .1.1.1.1]'
EXPECTED = [0x81, 0x42, 0x24, 0x18, 0xFF, 0, 0xAA, 0x55]


class GlyphTests(unittest.TestCase):
	def test_whitespace_separates_graphic_bytes_and_array_elements(self):
		source = ('const glyph icon = [$81 66 %00100100 24 255 0 170 85]\n'
			'arr u8 numbers = [1 2, 3]\n'
			'arr glyph icons = [[$81 66 36 24 255 0 170 85] '
			'[$81 66 36 24 255 0 170 85]]\n'
			'u16 ptr = @icon\nasm(\n lda ptr\n lda numbers\n lda icons\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('$81, $42, $24, $18, $FF, $00, $AA, $55', assembly)
		self.assertEqual(len(tree['body'][1]['value']['items']), 3)
		self.assertEqual(len(tree['body'][2]['value']['items']), 2)

	def test_packed_glyph_bytes(self):
		source = 'const glyph icon = [$81, 66, %00100100, 24, 255, 0, 170, 85]\nu16 ptr = @icon\nasm(\n lda ptr\n)\n'
		tree, _ = analyze_tree(parse(source))
		self.assertIn('$81, $42, $24, $18, $FF, $00, $AA, $55', generate(tree))
		with self.assertRaises(ParseError): parse('glyph x = [256, 0, 0, 0, 0, 0, 0, 0]\n')

	def test_glyph_bytes_are_indexed_u8_values(self):
		tree, _ = analyze_tree(parse(
			f'glyph mutable = {PATTERN}\n'
			'u8 first = mutable[0]\nu8 index = 7\n'
			'mutable[index] = 0xAB\nmutable[1] += 1\nu16 last = @mutable[7]\n'))
		body = {node.get('name'): node for node in tree['body'] if node.get('name')}
		self.assertEqual(body['first']['value']['inferred_type'], 'u8')
		self.assertEqual(body['last']['value']['inferred_type'], 'u16')
		assembly = generate(tree)
		self.assertIn('lda #$07', assembly)
		for source in (f'glyph image = {PATTERN}\nconst u8 bad = image[8]\n',
			f'const glyph image = {PATTERN}\nimage[0] = 1\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze_tree(parse(source))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_glyph_and_tile_byte_indexing_executes_through_references(self):
		source = (f'glyph icon = {PATTERN}\n'
			'tile image = [01230123 10000000 20000000 30000000 '
			'00000001 00000002 00000003 33333333]\n'
			'u8 glyph_index = 2\n'
			'func void edit(glyph letter, tile graphic):\n'
			' letter[1] = 10\n graphic[15] = 11\nendfunc\n'
			'icon[glyph_index] = 9\nicon[7] += 1\nedit(icon, image)\n'
			'u8 glyph_a = icon[2]\nu8 glyph_b = icon[1]\n'
			'u8 glyph_c = icon[7]\nu8 tile_byte = image[15]\n'
			'asm(\n lda glyph_a\n sta $00B\n jsr $F009\n'
			' lda glyph_b\n sta $00B\n jsr $F009\n'
			' lda glyph_c\n sta $00B\n jsr $F009\n'
			' lda tile_byte\n sta $00B\n jsr $F009\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'),
				'-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text(
				'MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\n'
				'SEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'),
				'-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'),
				str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(runner), str(root / 'program.bin'), '0'],
				capture_output=True, text=True, check=True)
		self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
			[9, 10, 86, 11])

	def test_lexing_and_binary_rows(self):
		self.assertEqual(Lexer('glyph').lex()[0].kind, TokenType.KEYWORD)
		tree, _ = analyze_tree(parse(f'glyph shape = {PATTERN}\n'))
		self.assertEqual(tree['body'][0]['value']['rows'], [
			'10000001', '01000010', '00100100', '00011000',
			'11111111', '00000000', '10101010', '01010101'])
		for bad in ('[00000000]', '[22222222 ' + '00000000 ' * 7 + ']',
			'[' + '00000000 ' * 7 + '000000000]', '[' + '00000000 ' * 9 + ']'):
			with self.subTest(bad=bad), self.assertRaises(ParseError): parse(f'glyph shape = {bad}\n')

	def test_g64_alias_across_glyph_features(self):
		self.assertEqual(Lexer('g64').lex()[0].kind, TokenType.KEYWORD)
		source = (f"const g64 letter @ 'A' = {VISUAL}\n"
			f'g64 picture = {PATTERN}\n'
			f'arr g64 icons = [{VISUAL}]\n'
			'func g64 copy(g64 image):\n return image\nendfunc\n'
			'g64 result = copy(picture)\n'
			'asm(\n lda picture\n lda icons\n lda result\n)\n')
		tree, warnings = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('.segment "FONT"', assembly)
		self.assertIn('$81, $42, $24, $18, $FF, $00, $AA, $55', assembly)
		self.assertFalse(warnings)

	def test_visual_rows_and_mixed_symbols(self):
		source = ('glyph shape = [\n#......#\n.#....#.\n..#..#..\n...##...\n'
			'########\n........\n#0#0#0#0\n.1.1.1.1\n]\n')
		tokens = Lexer(source, raise_errors=True).lex()
		rows = [token for token in tokens if token.kind == TokenType.GLYPH_ROW]
		self.assertEqual(len(rows), 8)
		self.assertEqual((rows[0].line, rows[0].column), (2, 1))
		tree, _ = analyze_tree(parse(source))
		self.assertEqual(tree['body'][0]['value']['rows'], [
			'10000001', '01000010', '00100100', '00011000',
			'11111111', '00000000', '10101010', '01010101'])
		for bad in ('[....... ' + '........ ' * 7 + ']',
			'[......... ' + '........ ' * 7 + ']',
			'[...#2... ' + '........ ' * 7 + ']'):
			with self.subTest(bad=bad), self.assertRaises((ParseError, ValueError)):
				parse('glyph shape = ' + bad + '\n')
		self.assertEqual([token.text for token in Lexer('for idx in 1..10000:\nendfor\n').lex() if token.text == '..'], ['..'])
		self.assertEqual(Lexer('#').lex()[0].kind, TokenType.INVALID)

	def test_glyph_types_and_invalid_constants(self):
		for source in (f'glyph shape = {PATTERN}\ntile wrong = shape\n',
			f'tile shape = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]\nglyph wrong = shape\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze_tree(parse(source))
		for source, message in (
			(f'glyph mutable = {PATTERN}\nconst glyph solid = mutable\nu16 ptr = @solid\n', 'requires a constant glyph'),
			('const glyph first = second\nconst glyph second = first\nu16 ptr = @first\n', 'circular constant'),
			('const glyph solid\nu16 ptr = @solid\n', 'requires an initializer'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda ptr\n)\n'))
				generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_ram_rom_copy_and_reference_parameter(self):
		read_bytes = ''.join(f' ldy #${i:02X}\n lda ($000),y\n sta $00B\n jsr $F009\n' for i in range(8))
		source = (f'const glyph frozen = {VISUAL}\nconst glyph alias = frozen\n'
			'const glyph blank = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]\n'
			f'glyph picture = {PATTERN}\nglyph duplicate = frozen\nglyph target = {PATTERN}\n'
			f'glyph art = {PATTERN}\nglyph snapshot = art\n'
			'func void report(u16 ptr):\n asm(\n lda ptr\n sta $000\n lda ptr+1\n sta $001\n'
			+ read_bytes + ')\nendfunc\n'
			'func void clear(glyph image):\n image = blank\nendfunc\n'
			'func void inspect(glyph image):\n report(@image)\nendfunc\n'
			'func void show(u8 before, glyph image, u8 after):\n report(@image)\n clear(image)\n'
			' asm(\n lda before\n sta $00B\n jsr $F009\n lda after\n sta $00B\n jsr $F009\n)\nendfunc\n'
			'target = picture\nreport(@picture)\nreport(@frozen)\nreport(@duplicate)\n'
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
			self.assertEqual(actual, EXPECTED * 7 + [4, 9] + [0] * 8 + EXPECTED + [0] * 8)


if __name__ == '__main__': unittest.main()
