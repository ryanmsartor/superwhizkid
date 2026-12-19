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

	def test_bcd24_range_iterator_type_and_size(self):
		source = ('bcd24 first = 0099FF\nbcd24 end = 0102FF\n'
			'for score in first..end:\n u8 score_byte = score[lo]\nendfor\n'
			'for count in 998..1001:\n u8 count_byte = count[lo]\nendfor\n')
		tree, _ = analyze_tree(parse(source))
		loops = [node for node in tree['body'] if node['kind'] == 'for']
		self.assertEqual([loop['iterator_type'] for loop in loops], ['bcd24', 'bcd24'])
		entries, _ = allocate(source)
		self.assertEqual({item['name']: item['size'] for item in entries if item['category'] == 'iterator'},
			{'score': 3, 'count': 3})

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bcd24_ranges_and_while_counters_on_cpu(self):
		source = '''func void report(u8 value):
 asm(
  lda value
  sta $00B
  jsr $F009
 )
endfunc
u8 index_calls = 0
func u8 next_index():
 index_calls++
 return 0
endfunc
arr bcd24 choices = [0000FF, 0042FF]
if choices[next_index()][bcd24]:
 report(11)
else:
 report(12)
endif
if choices[1]:
 report(13)
endif
report(index_calls)
for score in choices:
 report(score[lo])
 report(score[mid])
 report(score[hi])
 score++
endfor
bcd24 first = 0099FF
bcd24 bound = 0102FF
for score in first..bound:
 report(score[lo])
 report(score[mid])
 report(score[hi])
endfor
for count in 998..1001:
 report(count[lo])
 report(count[mid])
 report(count[hi])
endfor
bcd24 counter = 0
while counter < 3:
 report(counter[lo])
 counter++
endwhile
for wrap in 0..257:
 report(14)
 wrap = 999999
endfor
report(15)
'''
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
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
					[12, 13, 1, 0xff, 0, 0, 0xff, 0x42, 0, 0x99, 0, 0, 0, 1, 0, 1, 1, 0, 0x98, 9, 0, 0x99, 9, 0, 0, 0x10, 0,
					 0, 1, 2, 14, 15])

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
			' report(word_value[lo])\n report(word_value[hi])\n word_value = 0\n endfor\nendfunc\n'
			'show_words(words)\nreport(words[0][lo])\nreport(words[1][hi])\n'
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
