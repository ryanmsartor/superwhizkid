# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, generate
from src.whizlang.parser import parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class CollectionAssignmentTests(unittest.TestCase):
	def test_rejects_unproven_or_oversized_copies(self):
		cases = [
			('str text = "A"\ntext = "AB"\n', 'exceeds destination capacity'),
			('arr u16 small = [0]\narr u16 large = [1, 2]\nsmall = large\n', 'exceeds destination capacity'),
			('func void change(str text):\n text = "A"\nendfunc\nstr data = "A"\nchange(data)\n', 'parameter capacity is unknown'),
			('func void change(str text):\n str data = "A"\n data = text\nendfunc\nchange("A")\n', 'parameter capacity is unknown'),
		]
		for source, message in cases:
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source))
				generate(tree)
		with self.assertRaises(SemanticError):
			analyze_tree(parse('arr u8 bytes = [1]\narr u16 words = [2]\nbytes = words\n'))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_copy_strings_words_and_graphics(self):
		source = '''str text = "XXXX"
str other = "AB"
text = other
other[0] = 'C'
text = text
arr u16 words = [0, 0, 0]
const arr u16 source = [$1234, $BEEF]
words = source
arr glyph icons = [[........ ........ ........ ........ ........ ........ ........ ........]]
const arr glyph pictures = [[#....... ........ ........ ........ ........ ........ ........ ........]]
icons = pictures
arr tile tiles = [[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]]
const arr tile originals = [[01230123 00000000 00000000 00000000 00000000 00000000 00000000 00000000]]
tiles = originals
func void report(u8 value):
 asm(
 lda value
 sta $00B
 jsr $F009
 )
endfunc
func void show(glyph image):
 asm(
 lda image
 sta $000
 lda image+1
 sta $001
 ldy #0
 lda ($000),y
 sta $00B
 jsr $F009
 )
endfunc
report(text[len])
report(text[0])
report(text[1])
report(words[len])
report(low_byte(words[0]))
report(high_byte(words[0]))
report(low_byte(words[1]))
report(high_byte(words[1]))
show(icons[0])
u16 tile_ptr = @tiles[0]
asm(
 lda tile_ptr
 sta $000
 lda tile_ptr+1
 sta $001
 ldy #0
 lda ($000),y
 sta $00B
 jsr $F009
)
text = "CD"
report(text[0])
other[len] = 0
text = other
report(text[len])
'''
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(values, [2, 58, 59, 2, 0x34, 0x12, 0xEF, 0xBE, 128, 0x55, 60, 0])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_largest_byte_collection_copy(self):
		items = ', '.join(['0'] * 254 + ['42'])
		source = ('arr u8 destination = [' + ', '.join(['0'] * 255) + ']\n'
			'const arr u8 original = [' + items + ']\ndestination = original\n'
			'asm(\n lda destination+255\n sta $00B\n jsr $F009\n)\n')
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout, 'wait counter=42\n')


if __name__ == '__main__': unittest.main()
