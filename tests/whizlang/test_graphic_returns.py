# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class GraphicReturnTests(unittest.TestCase):
	def test_return_type_is_checked(self):
		with self.assertRaises(SemanticError):
			analyze_tree(parse('func glyph wrong():\n return 3\nendfunc\n'))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_return_values_are_independent_and_nestable(self):
		source = '''const arr glyph icons = [
 [#....... ........ ........ ........ ........ ........ ........ ........],
 [.#...... ........ ........ ........ ........ ........ ........ ........]
]
const glyph blank = [........ ........ ........ ........ ........ ........ ........ ........]
const tile picture = [01230123 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
u8 count = 0
func glyph make(u8 index):
 glyph selected_glyph = icons[index]
 count += 1
 return selected_glyph
endfunc
func glyph forward(u8 index):
 return make(index)
endfunc
func tile make_tile():
 return picture
endfunc
func void report(glyph image):
 asm(
 lda image
 sta $000
 lda image+1
 sta $001
 ldy #$00
 lda ($000),y
 sta $00B
 jsr $F009
 )
endfunc
func void pair(glyph first, glyph second):
 report(first)
 report(second)
 first = blank
endfunc
func void report_tile(tile image):
 asm(
 lda image
 sta $000
 lda image+1
 sta $001
 ldy #$00
 lda ($000),y
 sta $00B
 jsr $F009
 ldy #$08
 lda ($000),y
 sta $00B
 jsr $F009
 )
endfunc
glyph saved = forward(0)
tile saved_tile = make_tile()
arr glyph work = [make(1), saved]
pair(make(0), make(1))
report(saved)
report(work[0])
work[1] = forward(1)
report(work[1])
report_tile(saved_tile)
report_tile(make_tile())
make(0)
asm(
 lda count
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			actual = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(actual, [128, 64, 128, 64, 64, 85, 51, 85, 51, 6])


if __name__ == '__main__': unittest.main()
