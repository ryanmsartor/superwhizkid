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
GLYPH = '[#....... ........ ........ ........ ........ ........ ........ ........]'
BLANK = '[........ ........ ........ ........ ........ ........ ........ ........]'
TILE = '[01230123 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'


class GraphicArrayTests(unittest.TestCase):
	def test_const_mutation_is_rejected_through_element(self):
		source = (f'const arr glyph icons = [{GLYPH}]\nconst glyph blank = {BLANK}\n'
			'func void mutate(glyph image):\n image = blank\nendfunc\n'
			'func void forward(glyph image):\n mutate(image)\nendfunc\nforward(icons[0])\n')
		with self.assertRaises(SemanticError): analyze_tree(parse(source))

	def test_inline_and_indexed_initializers_parse(self):
		source = (f'const arr glyph icons = [{GLYPH}, {BLANK}]\n'
			'arr glyph more = [icons[0], icons[1]]\n'
			f'const arr tile tiles = [{TILE}]\n')
		analyze_tree(parse(source))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_graphic_arrays_run_and_indices_evaluate_once(self):
		read = ''.join(f' ldy #${i:02X}\n lda ($000),y\n sta $00B\n jsr $F009\n' for i in range(8))
		source = (f'const arr glyph icons = [{GLYPH}, {BLANK}]\n'
			f'const tile picture = {TILE}\nconst arr tile pictures = [' + ', '.join(['picture'] * 20) + ']\n'
			'arr glyph work = [icons[0], icons[1]]\narr tile worktiles = [pictures[19]]\nu8 counter = 0\n'
			'func u8 next_index():\n counter += 1\n return 0\nendfunc\n'
			'func void report(u16 ptr):\n asm(\n lda ptr\n sta $000\n lda ptr+1\n sta $001\n' + read + ')\nendfunc\n'
			'func void show(glyph image):\n report(@image)\nendfunc\n'
			'func void clear(glyph image):\n image = icons[1]\nendfunc\n'
			'func void show_tile(tile image):\n report(@image)\nendfunc\n'
			'show(icons[next_index()])\nreport(@icons[next_index()])\n'
			'work[next_index()] = icons[next_index()]\nshow(work[0])\nclear(work[0])\nshow(work[0])\n'
			'show_tile(pictures[19])\nworktiles[0] = pictures[19]\nshow_tile(worktiles[0])\nasm(\n lda counter\n sta $00B\n jsr $F009\n)\n')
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
			self.assertEqual(actual, [128] + [0] * 7 + [128] + [0] * 7 + [128] + [0] * 7 + [0] * 8 + [85] + [0] * 7 + [85] + [0] * 7 + [4])


if __name__ == '__main__': unittest.main()
