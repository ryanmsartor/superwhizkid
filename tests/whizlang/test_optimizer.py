# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import src.whizlang.allocator as allocator_module
import src.whizlang.optimizer as optimizer_module
from src.whizlang.allocator import Allocator
from src.whizlang.codegen import generate
from src.whizlang.parser import parse, parse_file
from src.whizlang.optimizer import unknown_assembly
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class OptimizerTests(unittest.TestCase):
	def test_fold_unsigned_byte_constants_without_wrapping(self):
		from src.whizlang.optimizer import optimize
		source = ('const u8 height = 150\nu8 y = (height / 2) - 8\n'
			'u8 wraps = height + 150\nasm(\n lda y\n lda wraps\n)\n')
		optimized = optimize(self.analyzed(source))
		values = {node['name']: node['value'] for node in optimized['body'] if node.get('kind') == 'declaration'}
		self.assertEqual((values['y']['kind'], values['y']['value']), ('literal', 67))
		self.assertEqual(values['wraps']['kind'], 'binary')

	def analyzed(self, source):
		return analyze_tree(parse(source))[0]

	def test_anonymous_assembly_branches_are_local_only(self):
		for body in ('bcc :+\n lda #$01\n:', ':\n dex\n bne :-',
			'bcc :++\n :\n nop\n :', ': lda #$01\n bne :-',
			': : lda #$01\n bne :--', 'lda #$01\n jsr $F009'):
			with self.subTest(body=body): self.assertFalse(unknown_assembly(body))
		for body in ('bcc :+', ':\n bne :--', 'bcc :++\n:',
			'bcc :-\n:', 'jsr :+\n:', 'jmp outside', 'rts', '.byte $00'):
			with self.subTest(body=body): self.assertTrue(unknown_assembly(body))

	def test_local_anonymous_branches_do_not_retain_unrelated_code(self):
		source = ('u8 unused = 7\nfunc void dead():\nendfunc\n'
			'func void live():\n asm(\n lda #$01\n bcc :+\n lda #$02\n :\n )\nendfunc\nlive()\n')
		tree = self.analyzed(source)
		entries = Allocator().allocate(tree)
		self.assertNotIn('unused', {entry['name'] for entry in entries})
		dead = next(node['symbol'] for node in tree['body'] if node.get('name') == 'dead')
		self.assertNotIn(f'wl_fn_{dead}:', generate(tree))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_audio_local_branches_preserve_execution(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('import audio\nset_channel_a_pitch($1000)\n')
			tree, _ = analyze_tree(parse_file(source))
			original_check = optimizer_module.unknown_assembly
			def previous_check(body):
				return original_check(body) or ':+' in body or ':-' in body
			with patch.object(optimizer_module, 'unknown_assembly', previous_check), patch.object(allocator_module, 'unknown_assembly', previous_check):
				before = generate(tree)
			after = generate(tree)
			self.assertLess(len(after), len(before))
			runner = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner = runner.replace('int completed = machine.cpu.pc == 0x5FFF;',
				'fprintf(stderr, "ay=%u,%u\\n", machine.ayRegisters[0], machine.ayRegisters[1]);\n\tint completed = machine.cpu.pc == 0x5FFF;')
			(root / 'runner.c').write_text(runner)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for assembly in (before, after):
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stderr, 'ay=255,15\n')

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
