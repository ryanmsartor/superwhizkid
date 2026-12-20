# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.allocator import AllocationError, allocate
from src.whizlang.codegen import CodegenError, generate
from src.whizlang.parser import parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class CollectionInitializationTests(unittest.TestCase):
	def test_capacities_follow_named_initializers(self):
		source = ('str original = "ABC"\nstr first = original\nstr second = first\n'
			'const arr u16 initial = [$1234, $BEEF]\narr u16 words = initial\n'
			'asm(\n lda second\n lda words\n)\n')
		entries, _ = allocate(source)
		by_name = {entry['name']: entry['size'] for entry in entries}
		self.assertEqual([by_name[n] for n in ('original', 'first', 'second', 'words')], [4, 4, 4, 5])

	def test_literal_index_uses_inherited_capacity(self):
		source = 'arr u8 original = [1]\narr u8 clone = original\nu8 value = clone[1]\nasm(\n lda value\n)\n'
		with self.assertRaisesRegex(SemanticError, 'out of bounds'):
			tree, _ = analyze_tree(parse(source))
			generate(tree)

	def test_unknown_capacity_and_cycles_are_rejected(self):
		cases = (
			('func void helper(str text):\n str clone = text\n asm(\n lda clone\n )\nendfunc\nhelper("Hi")\n', 'parameter capacity is unknown'),
			('func void helper(arr u8 items):\n arr u8 clone = items\n asm(\n lda clone\n )\nendfunc\narr u8 data = [1]\nhelper(data)\n', 'parameter capacity is unknown'),
			('str first = second\nstr second = first\nasm(\n lda first\n)\n', 'circular collection initializer'),
		)
		for source, message in cases:
			with self.subTest(source=source), self.assertRaisesRegex(AllocationError, message):
				tree, _ = analyze_tree(parse(source))
				generate(tree)
		for source in ('str mutable = "A"\nconst str frozen = mutable\nstr clone = frozen\n',
			'arr u8 mutable = [1]\nconst arr u8 frozen = mutable\narr u8 clone = frozen\n'):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, 'constant collection requires a constant initializer'):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda clone\n)\n'))
				generate(tree)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_initialization_copies_live_values_and_is_independent(self):
		source = '''const str phrase = "AB"
const str alias = phrase
str original = alias
original = "A"
str clone = original
original[0] = 'C'
clone = "AB"
const arr u16 frozen = [$1234, $BEEF]
const arr u16 alias_words = frozen
arr u16 words = alias_words
const arr u16 short_words = [$1234]
words = short_words
arr u16 clone_words = words
words[0] = 9
const arr glyph icons = [[#....... ........ ........ ........ ........ ........ ........ ........]]
arr glyph images = icons
arr glyph clone_images = images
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
report(original[len])
report(original[0])
report(clone[len])
report(clone[0])
report(clone[1])
report(clone_words[len])
report(clone_words[0][lo])
report(clone_words[0][hi])
show(clone_images[0])
'''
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
			values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(values, [1, 60, 2, 58, 59, 1, 0x34, 0x12, 128])


if __name__ == '__main__': unittest.main()
