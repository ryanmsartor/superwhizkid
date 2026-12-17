# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.allocator import allocate
from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class CollectionLoopTests(unittest.TestCase):
	def test_iterator_types_and_sizes(self):
		source = ('arr u16 words = [1]\narr glyph pictures = [[........ ........ ........ ........ ........ ........ ........ ........]]\n'
			'for word_value in words:\n u16 copy = word_value\nendfor\n'
			'for image in pictures:\n glyph clone = image\nendfor\n')
		tree, _ = analyze_tree(parse(source))
		loops = [node for node in tree['body'] if node['kind'] == 'for']
		self.assertEqual([loop['iterator_type'] for loop in loops], ['u16', 'glyph'])
		entries, _ = allocate(source)
		self.assertEqual({item['name']: item['size'] for item in entries if item['category'] == 'iterator'},
			{'word_value': 2, 'image': 8})

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_loop_copies_elements_and_crosses_pages(self):
		zeros = '[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		picture = '[01230123 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		source = (f'const tile blank = {zeros}\nconst tile full = {picture}\n'
			'const arr tile tiles = [' + ', '.join(['blank'] * 19 + ['full']) + ']\n'
			'const arr glyph icons = [[#....... ........ ........ ........ ........ ........ ........ ........],'
			'[.#...... ........ ........ ........ ........ ........ ........ ........]]\n'
			'const glyph empty = [........ ........ ........ ........ ........ ........ ........ ........]\n'
			'arr u16 words = [$1234, $BEEF]\n'
			'func void report(u8 value):\n asm(\n lda value\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'func void glyph_report(glyph image):\n asm(\n lda image\n sta $000\n lda image+1\n sta $001\n'
			' ldy #0\n lda ($000),y\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'func void tile_report(tile image):\n asm(\n lda image\n sta $000\n lda image+1\n sta $001\n'
			' ldy #0\n lda ($000),y\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'func void show_words(arr u16 data):\n for word_value in data:\n'
			' report(low_byte(word_value))\n report(high_byte(word_value))\n word_value = 0\n endfor\nendfunc\n'
			'show_words(words)\nreport(low_byte(words[0]))\nreport(high_byte(words[1]))\n'
			'for image in icons:\n glyph_report(image)\n image = empty\nendfor\n'
			'glyph_report(icons[0])\nfor picture in tiles:\n tile_report(picture)\nendfor\n')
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
			self.assertEqual(values, [0x34, 0x12, 0xEF, 0xBE, 0x34, 0xBE, 128, 64, 128] + [0] * 19 + [0x55])


if __name__ == '__main__': unittest.main()
