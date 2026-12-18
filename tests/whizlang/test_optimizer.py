# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.allocator import Allocator
from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class OptimizerTests(unittest.TestCase):
	def analyzed(self, source):
		return analyze_tree(parse(source))[0]

	def test_removes_unreferenced_declarations_and_transitive_functions(self):
		tree = self.analyzed('const u16 unused_const = 1234\nu8 unused_var = 5\n'
			'func u8 dead(u8 dead_arg):\n return dead_arg\nendfunc\n'
			'func u8 leaf(u8 number):\n return number + 1\nendfunc\n'
			'func u8 live(u8 number):\n return leaf(number)\nendfunc\n'
			'u8 result = live(4)\nasm(\n lda result\n)\n')
		entries = Allocator().allocate(tree)
		names = {entry['name'] for entry in entries}
		self.assertNotIn('unused_var', names)
		self.assertNotIn('dead_arg', names)
		self.assertIn('result', names)
		dead = next(n['symbol'] for n in tree['body'] if n.get('name') == 'dead')
		assembly = generate(tree)
		self.assertNotIn(f'wl_fn_{dead}:', assembly)
		self.assertNotIn('$D2, $04', assembly)
		self.assertEqual(assembly, generate(tree))

	def test_assembly_references_and_unknown_transfers_are_conservative(self):
		tree = self.analyzed('u8 referenced = 1\nu8 unused = 2\n'
			'func void hidden():\nendfunc\nasm(\n lda referenced\n jsr $F009\n)\n')
		names = {entry['name'] for entry in Allocator().allocate(tree)}
		self.assertIn('referenced', names)
		self.assertNotIn('unused', names)
		hidden = next(n['symbol'] for n in tree['body'] if n.get('name') == 'hidden')
		self.assertNotIn(f'wl_fn_{hidden}:', generate(tree))
		tree = self.analyzed('func void hidden():\nendfunc\nasm(\n jsr external_target\n)\n')
		hidden = tree['body'][0]['symbol']
		self.assertIn(f'wl_fn_{hidden}:', generate(tree))
		tree = self.analyzed('u8 possible = 1\nasm(\n lda $00A9\n)\n')
		self.assertIn('possible', {entry['name'] for entry in Allocator().allocate(tree)})
		tree = self.analyzed('u8 possible = 1\nasm(\n lda (0,x)\n)\n')
		self.assertIn('possible', {entry['name'] for entry in Allocator().allocate(tree)})
		tree = self.analyzed('func void hidden():\nendfunc\nasm(\n lda #<wl_fn_s1\n)\n')
		self.assertIn('wl_fn_' + tree['body'][0]['symbol'] + ':', generate(tree))

	def test_referenced_global_declared_inside_function_is_retained(self):
		tree = self.analyzed('func void setup():\n u8 global_value = 7\nendfunc\n'
			'global_value = 3\n')
		self.assertIn('global_value', {entry['name'] for entry in Allocator().allocate(tree)})
		self.assertIn('wl_fn_' + tree['body'][0]['symbol'] + ':', generate(tree))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_unused_initializers_keep_effects_and_independent_temporaries(self):
		source = ('u8 counter = 0\nfunc u8 bump():\n counter += 1\n return 9\nendfunc\n'
			'func void ignore(u16 unused_param):\n counter += 10\nendfunc\n'
			'u8 unused = bump()\narr u8 unused_array = [bump(), bump()]\n'
			'u8 unused_short = false && bump()\n'
			'ignore(bump())\n'
			'if true:\n temp u8 shared = 17\nfi\n'
			'if true:\n temp u8 shared = 5\n counter += shared\nfi\n'
			'asm(\n lda counter\n sta $00B\n jsr $F009\n)\n')
		tree = self.analyzed(source)
		names = {entry['name'] for entry in Allocator().allocate(tree)}
		self.assertNotIn('unused', names)
		self.assertNotIn('unused_array', names)
		self.assertNotIn('unused_param', names)
		self.assertIn('shared', names)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(config), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout, 'wait counter=19\n')


if __name__ == '__main__': unittest.main()
