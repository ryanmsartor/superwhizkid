# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.whizlang.assembly_optimizer import expand_overlong_branches, inline_may_observe_stack, inline_single_call_functions, optimize_assembly
from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class AssemblyOptimizerTests(unittest.TestCase):
	def test_constant_condition_falls_through_only_when_taken(self):
		for value, branch in ((0, 'beq'), (1, 'bne'), (0x80, 'bne'), (0xff, 'bne')):
			lines = [f'lda #${value:02X}', 'cmp #$00', f'{branch} wl_body_1',
				'jmp wl_end_2', 'wl_body_1:', 'sta $20']
			with self.subTest(value=value, branch=branch):
				self.assertEqual(optimize_assembly(lines), [lines[0], '\tsec', *lines[4:]])
				for boundary in range(5):
					result = optimize_assembly(lines, {boundary})
					self.assertIn(lines[2], result)
					self.assertIn(lines[3], result)
		for value, branch in ((0, 'bne'), (1, 'beq')):
			lines = [f'lda #${value:02X}', 'cmp #$00', f'{branch} wl_body_1',
				'jmp wl_end_2', 'wl_body_1:']
			result = optimize_assembly(lines)
			self.assertIn(lines[2], result)
			self.assertIn(lines[3], result)
		for branch, jump, label in (('bne external', 'jmp wl_end_2', 'external:'),
			('bne wl_body_1', 'jmp external', 'wl_body_1:'),
			('bne wl_other', 'jmp wl_end_2', 'wl_body_1:')):
			lines = ['lda #$01', 'cmp #$00', branch, jump, label]
			result = optimize_assembly(lines)
			self.assertIn(branch, result)
			self.assertIn(jump, result)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_constant_condition_fallthrough_preserves_cpu_state(self):
		lines = ['.setcpu "6502"', '.segment "CODE"']
		for index, value in enumerate((0, 1, 128, 255)):
			branch = 'beq' if value == 0 else 'bne'
			lines += ['sed', 'clc', 'ldx #$35', 'ldy #$62', f'lda #${value:02X}',
				'cmp #$00', f'{branch} wl_body_{index}', f'jmp wl_end_{index}', f'wl_body_{index}:',
				'php', 'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
				'tya', 'sta $00B', 'jsr $F009', 'pla', 'and #$CB', 'sta $00B', 'jsr $F009',
				f'wl_end_{index}:']
		lines += ['cld', 'rts']
		optimized = optimize_assembly(lines)
		self.assertEqual(len(lines) - len(optimized), 8)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for assembly in (lines, optimized):
				(root / 'program.s').write_text('\n'.join(assembly) + '\n')
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs[0], outputs[1])

	def test_compare_zero_after_accumulator_flag_update(self):
		for previous in ('lda #$80', 'and #$7f', 'ora $20', 'eor #$01', 'txa', 'tya', 'pla'):
			with self.subTest(previous=previous):
				lines = [previous, 'cmp #$00', 'bne wl_nonzero']
				self.assertEqual(optimize_assembly(lines), [previous, '\tsec', lines[2]])
				self.assertEqual(optimize_assembly(lines, {0}), lines)
				self.assertEqual(optimize_assembly(lines, {1}), lines)
		for previous in ('adc #$00', 'sbc #$00', 'ldx #$00', 'label:', 'sta $20'):
			lines = [previous, 'cmp #$00', 'bne wl_nonzero']
			self.assertEqual(optimize_assembly(lines), lines)
		lines = ['lda #$01', 'cmp #$01', 'bne wl_nonzero']
		self.assertEqual(optimize_assembly(lines), lines)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_compare_zero_replacement_preserves_cpu_state(self):
		lines = ['.setcpu "6502"', '.segment "CODE"']
		for value in (0, 1, 127, 128, 255):
			for carry in (False, True):
				for decimal in (False, True):
					for overflow in (False, True):
						lines += (['lda #$40', 'sta $22', 'bit $22'] if overflow else ['clv'])
						lines += ['sec' if carry else 'clc', 'sed' if decimal else 'cld',
							'ldx #$35', 'ldy #$62', f'lda #${value:02X}', 'cmp #$00', 'php',
							'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
							'tya', 'sta $00B', 'jsr $F009', 'pla', 'and #$CB', 'sta $00B', 'jsr $F009']
		lines += ['cld', 'rts']
		optimized = optimize_assembly(lines)
		self.assertEqual(sum(line == '\tsec' for line in optimized), 40)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for assembly in (lines, optimized):
				(root / 'program.s').write_text('\n'.join(assembly) + '\n')
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs[0], outputs[1])

	def test_repeated_immediate_load_after_stores(self):
		lines = ['lda #$80', 'sta $20', 'sta $21', 'lda #$80', 'sta $22', 'lda #$80', 'bmi target']
		self.assertEqual(optimize_assembly(lines), [lines[i] for i in (0, 1, 2, 4, 6)])
		for boundary in (0, 1, 2, 3):
			with self.subTest(opaque=boundary):
				self.assertEqual(optimize_assembly(lines[:4], {boundary}), lines[:4])
		for middle in ('label:', 'adc #$00', 'lda $20', '.byte $00'):
			candidate = ['lda #$80', 'sta $20', middle, 'lda #$80']
			self.assertEqual(optimize_assembly(candidate), candidate)
		for candidate in (['lda #$00', 'sta $20', 'lda #$01'],
			['lda $20', 'sta $21', 'lda $20'], ['lda #$00', 'sta $20', 'lda #$00', 'tsx']):
			self.assertEqual(optimize_assembly(candidate, {3} if candidate[-1] == 'tsx' else ()), candidate)

	def test_zero_page_load_storeback_is_redundant(self):
		lines = ['lda $00A9', 'sta $00A9', 'sta $00AA']
		self.assertEqual(optimize_assembly(lines), [lines[0], lines[2]])
		self.assertEqual(optimize_assembly(lines, {1}), lines)
		self.assertEqual(optimize_assembly(['pla', 'ora #$00', 'tsx'], {2}), ['pla', 'tsx'])
		for candidate in (
			['lda $0100', 'sta $0100'],
			['lda $4000', 'sta $4000'],
			['lda $00A9', 'sta $00AA'],
			['lda $00A9,x', 'sta $00A9,x'],
		):
			self.assertEqual(optimize_assembly(candidate), candidate)

	def test_protected_scratch_x_storeback_is_redundant(self):
		lines = ['ldx $009B', 'lda $009A', 'stx $009B', 'lda $009A', 'jsr target']
		self.assertEqual(optimize_assembly(lines, protected={0x009A, 0x009B}),
			['ldx $009B', 'lda $009A', 'lda $009A', 'jsr target'])
		self.assertEqual(optimize_assembly(lines), lines)
		self.assertEqual(optimize_assembly(lines, {1}, {0x009A, 0x009B}), lines)

	def test_zero_or_after_accumulator_flag_operation_is_redundant(self):
		for operation in ('pla', 'lda #$80', 'and #$FE', 'ora #$01', 'eor #$02', 'txa', 'tya'):
			lines = [operation, 'ora #$00', 'stx $20']
			with self.subTest(operation=operation):
				self.assertEqual(optimize_assembly(lines), [lines[0], lines[2]])
		self.assertEqual(optimize_assembly(['pla', 'ora #$00', 'tsx'], {2}), ['pla', 'tsx'])
		for candidate in (
			['adc #$01', 'ora #$00'],
			['jsr helper', 'ora #$00'],
			['lda #$80', 'ora #$01'],
		):
			self.assertEqual(optimize_assembly(candidate), candidate)

	def test_reduce_protected_u16_divide_then_scale_shifts(self):
		lines = ['lsr $AA', 'ror $A9', 'lsr $AA', 'ror $A9',
			'ldx $AA', 'lda $A9', 'stx $AA', 'asl $A9', 'rol $AA', 'ldx $AA', 'lda $A9']
		optimized = optimize_assembly(lines, protected={0xA9, 0xAA})
		self.assertEqual(optimized, ['\tlsr $aa', '\tror $a9', '\tlda $a9', '\tand #$FE',
			'\tsta $a9', '\tclc', '\tldx $aa', '\tlda $a9'])
		self.assertEqual(optimize_assembly(lines), lines)
		for value in range(0x10000):
			original = (value >> 2) * 2
			rewritten = (value >> 1) & 0xfffe
			self.assertEqual(rewritten, original)

	def test_zero_or_after_single_return_a_flag_function_call(self):
		lines = ['jsr wl_fn_1', 'ora #$00', 'sta $20', 'wl_fn_1:',
			'lda $21', 'wl_return_1:', 'rts']
		self.assertEqual(optimize_assembly(lines),
			['jsr wl_fn_1', 'sta $20', 'wl_fn_1:', 'lda $21', 'wl_return_1:', 'rts'])
		for body in (
			['lda $21', 'rts', 'lda $22', 'rts'],
			['lda $21', 'wl_return_1:', 'rts', 'bne wl_return_1'],
		):
			candidate = ['jsr wl_fn_1', 'ora #$00', 'wl_fn_1:', *body]
			self.assertEqual(optimize_assembly(candidate), candidate)

	def test_repeated_immediate_load_after_inline_stores(self):
		inline = ['lda #$80', 'sta $20', 'sta $21', 'lda #$80', 'sta $22', 'lda #$80']
		opaque = set(range(len(inline)))
		self.assertEqual(optimize_assembly(inline, opaque), [inline[i] for i in (0, 1, 2, 4)])
		self.assertEqual(optimize_assembly(inline, {3}), inline)
		for candidate in (
			['lda #$80', 'sta $20', 'lda #$01'],
			['lda #$80', 'sta $20', 'adc #$00', 'lda #$80'],
			['lda #$80', 'sta $0100', 'lda #$80'],
		):
			self.assertEqual(optimize_assembly(candidate, set(range(len(candidate)))), candidate)
		for load, intervening_store in (('lda #$80', 'stx $20'), ('ldx #$12', 'sty $21'), ('ldy #$34', 'sta $22')):
			candidate = [load, intervening_store, load]
			self.assertEqual(optimize_assembly(candidate, set(range(len(candidate)))), [load, intervening_store])
			candidate = [load, 'inx', load]
			self.assertEqual(optimize_assembly(candidate, set(range(len(candidate)))), candidate)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_inline_repeated_load_preserves_store_and_branch_results(self):
		source = '''
asm(
 lda #$80
 sta $20
 lda #$80
 bmi negative
 lda #$00
 sta $21
 jmp done
 negative:
 lda #$01
 sta $21
 done:
 lda #$42
 ldx #$80
 sta $22
 ldx #$80
 bmi x_negative
 ldx #$00
 stx $23
 jmp x_done
 x_negative:
 ldx #$01
 stx $23
 x_done:
 ldx #$35
 ldy #$80
 stx $24
 ldy #$80
 bmi y_negative
 ldy #$00
 sty $25
 jmp y_done
 y_negative:
 ldy #$01
 sty $25
 y_done:
 lda $20
 sta $00B
 jsr $F009
 lda $21
 sta $00B
 jsr $F009
 lda $22
 sta $00B
 jsr $F009
 lda $23
 sta $00B
 jsr $F009
 lda $24
 sta $00B
 jsr $F009
 lda $25
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				self.assertEqual(assembly.count('lda #$80'), 1 if enabled else 2)
				self.assertEqual(assembly.count('ldx #$80'), 1 if enabled else 2)
				self.assertEqual(assembly.count('ldy #$80'), 1 if enabled else 2)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			expected = ''.join(f'wait counter={value}{chr(10)}' for value in (128, 1, 66, 1, 53, 1))
			self.assertEqual(outputs, [expected] * 2)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_repeated_immediate_load_preserves_cpu_state(self):
		lines = ['.setcpu "6502"', '.segment "CODE"']
		for value in (0, 1, 128, 255):
			lines += ['sec', 'sed', 'ldx #$35', 'ldy #$62', f'lda #${value:02X}',
				'sta $20', f'lda #${value:02X}', 'sta $21', 'php',
				'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
				'tya', 'sta $00B', 'jsr $F009', 'lda $20', 'sta $00B', 'jsr $F009',
				'lda $21', 'sta $00B', 'jsr $F009', 'pla', 'and #$CB', 'sta $00B', 'jsr $F009', 'cld']
		lines.append('rts')
		optimized = optimize_assembly(lines)
		self.assertEqual(len(lines) - len(optimized), 4)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for assembly in (lines, optimized):
				(root / 'program.s').write_text('\n'.join(assembly) + '\n')
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs[0], outputs[1])

	def test_protected_scratch_store_reload(self):
		lines = ['lda #$80', 'sta $00b5', 'lda $00b5', 'bmi wl_target']
		self.assertEqual(optimize_assembly(lines, protected={0xb5}), [lines[0], lines[1], lines[3]])
		self.assertEqual(optimize_assembly(lines), lines)
		self.assertEqual(optimize_assembly(lines, {1}, {0xb5}), lines)
		self.assertEqual(optimize_assembly(['adc $20', *lines[1:]], protected={0xb5}), ['adc $20', *lines[1:]])
		for op in ('adc', 'sbc'):
			candidate = [op + ' $20', 'sta $b5', 'lda $b5', 'pha', 'cmp #$01', 'beq target']
			self.assertEqual(optimize_assembly(candidate, protected={0xb5}), [candidate[0], candidate[1], *candidate[3:]])
			self.assertEqual(optimize_assembly(candidate, {4}, {0xb5}), candidate)

	def test_compare_zero_cannot_branch_on_carry_clear(self):
		lines = ['cmp #$00', 'bcc wl_false_1', 'beq wl_true_2']
		self.assertEqual(optimize_assembly(lines), [lines[0], lines[2]])
		self.assertEqual(optimize_assembly(lines, {0}), lines)
		self.assertEqual(optimize_assembly(lines, {1}), lines)
		self.assertEqual(optimize_assembly(['cmp #$01', *lines[1:]]), ['cmp #$01', *lines[1:]])
		self.assertEqual(optimize_assembly(['cmp #$00', 'bcc external']), ['cmp #$00', 'bcc external'])

	def test_unreachable_generated_jump(self):
		lines = ['jmp wl_return_1', 'jmp wl_end_2', 'wl_else_3:', 'rts']
		self.assertEqual(optimize_assembly(lines), [lines[0], *lines[2:]])
		self.assertEqual(optimize_assembly(lines, {0}), lines)
		self.assertEqual(optimize_assembly(lines, {1}), lines)
		self.assertEqual(optimize_assembly(lines + ['tsx'], {4}), [lines[0], *lines[2:], 'tsx'])
		for boundary in ('entry:', '.byte $00', 'jmp user_target'):
			candidate = [lines[0], boundary, lines[1], lines[2], lines[3]]
			self.assertIn(lines[1], optimize_assembly(candidate))

	def test_jump_to_next_generated_label(self):
		lines = ['\tjmp wl_done_1', 'wl_done_1:', '\tlda #$01']
		self.assertEqual(optimize_assembly(lines), lines[1:])
		self.assertEqual(optimize_assembly(lines, {0}), lines)
		self.assertEqual(optimize_assembly(lines, {1}), lines)
		for candidate in (['jmp wl_other', 'wl_done_1:'], ['jmp user_label', 'user_label:'],
			['jmp wl_done_1', 'nop', 'wl_done_1:']):
			self.assertEqual(optimize_assembly(candidate), candidate)

	def test_overlong_branch_expansion_preserves_opaque_marks(self):
		lines = ['bne wl_done_50'] + ['nop'] * 49 + ['wl_done_50:', 'lda #$01']
		expanded, marks = expand_overlong_branches(lines, {50})
		target = next(index for index, line in enumerate(expanded) if line == 'wl_done_50:')
		self.assertIn(target, marks)

	def test_single_call_inlining_boundaries(self):
		body = ['wl_fn_s1:', '\tlda #$2A', 'wl_return_1:', '\trts']
		call = '\tjsr wl_fn_s1'
		lines = [call, '\trts'] + body
		inlined, opaque = inline_single_call_functions(lines, set(), [('wl_fn_s1', 'wl_return_1')])
		self.assertEqual(inlined, ['\tlda #$2A', 'wl_return_1:', '\trts'])
		self.assertEqual(opaque, set())
		inlined, opaque = inline_single_call_functions(lines, {3}, [('wl_fn_s1', 'wl_return_1')])
		self.assertEqual(inlined, ['\tlda #$2A', 'wl_return_1:', '\trts'])
		self.assertEqual(opaque, {0})
		for candidate, opaque in (([call, '\trts'] + body, {0}),
			([call, '\trts'] + body + ['.word wl_fn_s1'], set()),
			([call, '\trts'] + body + ['jmp wl_return_1'], set()),
			([call, '\trts'] + body + ['tsx'], {6}),
			([call, '\trts', 'wl_fn_s1:', '@local:', 'wl_return_1:', '\trts'], {3}),
			([call, '\trts', 'wl_fn_s1:', 'local:', 'lda #$01', 'wl_return_1:', '\trts'], {3, 4})):
			with self.subTest(candidate=candidate, opaque=opaque):
				self.assertEqual(inline_single_call_functions(candidate, opaque, [('wl_fn_s1', 'wl_return_1')])[0], candidate)
		anonymous = [call, '\trts', 'wl_fn_s1:', 'bcc :+', 'lda #$01', ':', 'wl_return_1:', '\trts']
		inlined, opaque = inline_single_call_functions(anonymous, {3, 4, 5}, [('wl_fn_s1', 'wl_return_1')])
		self.assertEqual(inlined, ['bcc :+', 'lda #$01', ':', 'wl_return_1:', '\trts'])
		self.assertEqual(opaque, {0, 1, 2})
		repeated = [call, '\trts', call, '\trts'] + body
		inlined, opaque = inline_single_call_functions(repeated, set(), [('wl_fn_s1', 'wl_return_1')])
		self.assertEqual(inlined, ['\tlda #$2A', '\trts', '\tlda #$2A', '\trts'])
		self.assertEqual(opaque, set())
		source = ('func u8 increment(u8 value):\n return value + 1\nendfunc\n'
			'u8 first = increment(1)\nu8 second = increment(2)\n'
			'asm(\n lda first\n lda second\n)\n')
		tree, _ = analyze_tree(parse(source))
		self.assertEqual(generate(tree).count('\tjsr wl_fn_'), 2)
		source = ('func void helper():\n asm(\n lda #$2A\n )\nendfunc\nhelper()\n')
		tree, _ = analyze_tree(parse(source))
		self.assertNotIn('\tjsr wl_fn_', generate(tree))

	def test_removes_only_when_flags_are_safe(self):
		for previous, following, removed in (
			('lda #$00', ['beq somewhere'], True),
			('cmp #$00', ['sta $10', 'lda $11', 'beq somewhere'], True),
			('cmp #$00', ['sta $10', 'beq somewhere'], False),
			('adc #$01', ['beq somewhere'], False),
			('sbc #$01', ['bmi somewhere'], False),
			('cmp #$00', ['sta $10', 'bmi somewhere'], False),
			('cmp #$00', ['php', 'lda $11'], False),
			('cmp #$00', ['jsr $f009', 'lda $11'], False),
			('cmp #$00', ['label:', 'lda $11'], False),
			('cmp #$00', ['bcc somewhere', 'lda $11'], False),
		):
			with self.subTest(previous=previous, following=following):
				lines = [previous, 'pha', 'pla'] + following
				self.assertEqual(len(optimize_assembly(lines)), len(lines) - (2 if removed else 0))

	def test_register_transfer_round_trips(self):
		for first, second in (('tax', 'txa'), ('txa', 'tax'), ('tay', 'tya'), ('tya', 'tay')):
			with self.subTest(first=first, second=second):
				lines = ['lda #$80', first, second, 'bmi negative']
				self.assertEqual(optimize_assembly(lines), [lines[0], first, lines[3]])
				self.assertEqual(optimize_assembly(lines, {1}), lines)
				self.assertEqual(optimize_assembly(lines, {2}), lines)
				self.assertEqual(optimize_assembly([first, 'label:', second]), [first, 'label:', second])
		for lines in (['tax', 'tya'], ['tax', 'inx', 'txa'], ['tay', 'dey', 'tya'], ['tax', 'txa #1']):
			with self.subTest(lines=lines): self.assertEqual(optimize_assembly(lines), lines)

	def test_inline_assembly_is_opaque_and_stack_inspection_disables_pass(self):
		lines = ['lda #$01', 'pha', 'pla', 'sta $04', 'lda $4400']
		self.assertEqual(optimize_assembly(lines, {1, 2}), lines)
		self.assertEqual(optimize_assembly(lines, {4}), [lines[0], *lines[3:]])
		self.assertFalse(inline_may_observe_stack(['and #%10111111'], {0}))
		self.assertTrue(inline_may_observe_stack(['and %10111111'], {0}))
		for probe in ('tsx', 'pla', 'lda $01fe', 'lda ($10),y', 'lda unknown', 'jsr unknown', '.byte $00'):
			with self.subTest(probe=probe):
				candidate = lines[:4] + [probe]
				self.assertEqual(optimize_assembly(candidate, {4}), candidate)
		for block in (['bcc :+', 'lda #$01', ':'], ['beq done', 'lda #$01', 'done:']):
			candidate = lines[:4] + block
			self.assertEqual(optimize_assembly(candidate, set(range(4, len(candidate)))), [lines[0], *lines[3:4], *block])
		for block in (['jmp external'], ['beq missing', ':'], ['jmp :+', ':', 'tsx']):
			candidate = lines[:4] + block
			self.assertEqual(optimize_assembly(candidate, set(range(4, len(candidate)))), candidate)

	def test_direct_word_argument_staging(self):
		lines = ['lda #$80', 'ldx #$12', 'pha', 'txa', 'pha', 'pla',
			'sta $04', 'pla', 'sta $05', 'jsr target']
		self.assertEqual(optimize_assembly(lines), ['lda #$80', 'ldx #$12',
			'\tora #$00', '\tstx $04', 'sta $05', 'jsr target'])
		self.assertEqual(optimize_assembly(lines, {4}), lines)
		stack_write = [line.replace('$04', '$0100') for line in lines]
		self.assertNotIn('\tstx $0100', optimize_assembly(stack_write))
		tree, _ = analyze_tree(parse('func void helper(u16 value):\n asm(\n lda value[lo]\n sta $00B\n )\nendfunc\nhelper($1234)\n'))
		self.assertIn('\tstx ', generate(tree))
		self.assertIn('\tpha\n\ttxa\n\tpha\n\tpla\n', generate(tree, optimize_assembly_output=False))

	def test_work_ram_word_staging_is_direct(self):
		lines = ['lda $0016', 'pha', 'lda $0017', 'tax', 'pla',
			'sta $0004', 'stx $0005']
		self.assertEqual(optimize_assembly(lines), [
			'\tlda $0016', '\tldx $0017', '\tsta $0004', '\tstx $0005', '\tlda $0016'])
		self.assertEqual(optimize_assembly(lines, {2}), lines)
		stack_alias = ['lda $0016', 'pha', 'lda $0017', 'tax', 'pla',
			'sta $0016', 'stx $0005']
		self.assertEqual(optimize_assembly(stack_alias), stack_alias)

		lines = ['lda $0016', 'ldx $0017', 'pha', 'txa', 'pha', 'pla',
			'sta $0009', 'pla', 'sta $0008']
		self.assertEqual(optimize_assembly(lines), [
			'\tlda $0016', '\tldx $0017', '\tstx $0009', '\tlda $0016', '\tsta $0008'])

	def test_direct_multiple_literal_arguments(self):
		lines = ['lda #$01', 'pha', 'lda #$02', 'pha',
			'lda #$34', 'pha', 'lda #$12', 'tax', 'pla', 'pha', 'txa', 'pha',
			'pla', 'sta $20', 'pla', 'sta $21', 'pla', 'sta $22', 'pla', 'sta $23',
			'jsr wl_fn_s1']
		self.assertEqual(optimize_assembly(lines), ['\tldx #$12', '\tlda #$12', '\tsta $20',
			'\tlda #$34', '\tsta $21', '\tlda #$02', '\tsta $22', '\tlda #$01', '\tsta $23', lines[-1]])
		unused = ['lda #$01', 'pha', 'lda #$02', 'pha', 'pla', 'sta $20', 'pla', 'jsr wl_fn_s1']
		self.assertEqual(optimize_assembly(unused), ['\tlda #$02', '\tsta $20', '\tlda #$01', unused[-1]])
		self.assertEqual(optimize_assembly(lines + ['tsx'], {len(lines)}), lines + ['tsx'])
		unsafe = [line.replace('sta $20', 'sta $0100') for line in lines]
		self.assertNotIn('\tsta $0100', optimize_assembly(unsafe))
		dynamic = ['lda $04', 'pha', 'lda #$02', 'pha', 'pla', 'sta $05', 'pla', 'sta $06']
		self.assertEqual(optimize_assembly(dynamic)[:2], dynamic[:2])
		self.assertEqual(optimize_assembly(dynamic)[-2:], dynamic[-2:])

	def test_indexed_inline_access_stack_analysis(self):
		prefix = ['lda #$01', 'pha', 'pla', 'sta $04']
		for operand in ('$0000,x', '$0001,x', '$0061,x', '$0200,x', '$0300,y', '$03ff,x', '$4000,y', '$ff80,x', '512,x'):
			with self.subTest(safe=operand):
				lines = prefix + ['lda ' + operand]
				self.assertEqual(optimize_assembly(lines, {4}), [prefix[0], prefix[3], lines[4]])
		for operand in ('$0001,y', '$0100,x', '$01ff,y', '$0401,x', '$04ff,y', '$1cff,x', '256,y', '$10000,x', 'unknown,x', '($10),y'):
			with self.subTest(unsafe=operand):
				lines = prefix + ['lda ' + operand]
				self.assertEqual(optimize_assembly(lines, {4}), lines)

	def test_immediate_word_loads(self):
		for low, high in (('#$80', '#$12'), ('#<font_label', '#>font_label')):
			lines = [f'lda {low}', 'pha', f'lda {high}', 'tax', 'pla', 'sta $04', 'stx $05']
			self.assertEqual(optimize_assembly(lines), [f'\tldx {high}', lines[0], *lines[5:]])
			self.assertEqual(optimize_assembly(lines, {2}), lines)
			self.assertEqual(optimize_assembly(lines + ['tsx'], {7}), lines + ['tsx'])
		# Reordering reads from RAM or hardware could observe a different value.
		for low, high in (('$04', '#$12'), ('#$80', '$5006'), ('#<*', '#$12')):
			lines = [f'lda {low}', 'pha', f'lda {high}', 'tax', 'pla']
			self.assertEqual(optimize_assembly(lines), lines)

	def test_default_codegen_and_opt_out_preserve_inline_assembly(self):
		source = ('func void helper(u8 value):\n asm(\n lda value\n pha\n pla\n )\nendfunc\nhelper(7)\n')
		tree, _ = analyze_tree(parse(source))
		# A stack-manipulating inline block disables the pass for the whole program.
		self.assertEqual(generate(tree), generate(tree, optimize_assembly_output=False))
		source = source.replace(' pha\n pla\n', '')
		tree, _ = analyze_tree(parse(source))
		plain = generate(tree, optimize_assembly_output=False)
		optimized = generate(tree)
		self.assertIn('\tpha\n\tpla\n', plain)
		self.assertNotIn('\tpha\n\tpla\n', optimized)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_direct_word_staging_preserves_execution_state(self):
		lines = ['.setcpu "6502"', '.segment "CODE"']
		expected = []
		for low, high in ((0, 255), (128, 0), (1, 2), (255, 128)):
			lines += [f'lda #${low:02X}', f'ldx #${high:02X}', 'sec',
				'pha', 'txa', 'pha', 'pla', 'sta $20', 'pla', 'sta $21',
				'php', 'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
				'lda $20', 'sta $00B', 'jsr $F009', 'lda $21', 'sta $00B', 'jsr $F009',
				'pla', 'and #$83', 'sta $00B', 'jsr $F009']
			expected.extend((low, high, high, low, 1 | (2 if low == 0 else 0) | (low & 0x80)))
		for low, high in ((0, 255), (128, 0), (1, 2), (255, 128)):
			lines += ['sec', f'lda #${low:02X}', 'pha', f'lda #${high:02X}', 'tax', 'pla',
				'php', 'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
				'pla', 'and #$83', 'sta $00B', 'jsr $F009']
			expected.extend((low, high, 1 | (2 if low == 0 else 0) | (low & 0x80)))
		lines += ['sec', 'lda #$80', 'pha', 'lda #$34', 'pha', 'lda #$12', 'tax', 'pla', 'pha', 'txa', 'pha',
			'pla', 'sta $20', 'pla', 'sta $21', 'pla', 'sta $22',
			'php', 'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
			'lda $20', 'sta $00B', 'jsr $F009', 'lda $21', 'sta $00B', 'jsr $F009',
			'lda $22', 'sta $00B', 'jsr $F009', 'pla', 'and #$83', 'sta $00B', 'jsr $F009']
		expected.extend((128, 18, 18, 52, 128, 129))
		lines.append('rts')
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for assembly in (lines, optimize_assembly(lines)):
				(root / 'program.s').write_text('\n'.join(assembly) + '\n')
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_literal_argument_staging_executes_equivalently(self):
		source = '''func void report(u8 first, u16 middle, u8 last):
 asm(
  lda first
  sta $00B
  jsr $F009
  lda middle[lo]
  sta $00B
  jsr $F009
  lda middle[hi]
  sta $00B
  jsr $F009
  lda last
  sta $00B
  jsr $F009
 )
endfunc
report(11, $1234, 22)
'''
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				entry = assembly.split('wl_entry:', 1)[1].split('jsr wl_fn_', 1)[0]
				self.assertEqual('\tpha' in entry, not enabled)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout, 'wait counter=11\nwait counter=52\nwait counter=18\nwait counter=22\n')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_single_call_inlining_executes_returns_and_nested_calls(self):
		source = '''u8 counter = 3
func u8 increment(u8 value):
 counter += 1
 return value + counter
endfunc
func u8 choose(u8 value):
 if value > 4:
  return increment(value)
 fi
 return 7
endfunc
u8 answer = choose(5)
asm(
 lda answer
 sta $00B
 jsr $F009
 lda counter
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze_tree(parse(source))
		plain = generate(tree, optimize_assembly_output=False)
		optimized = generate(tree)
		self.assertIn('\tjsr wl_fn_', plain)
		self.assertNotIn('\tjsr wl_fn_', optimized)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for assembly in (plain, optimized):
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout, 'wait counter=9\nwait counter=4\n')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_safe_indexed_inline_execution(self):
		source = ('func void report(u8 value):\n asm(\n lda value\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'asm(\n ldx #$05\n lda #$37\n sta $0200,x\n lda $0200,x\n sta $00B\n jsr $F009\n)\nreport(42)\n')
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				self.assertEqual('\tpha\n\tpla\n' in assembly, not enabled)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout, 'wait counter=55\nwait counter=42\n')

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_register_transfers_preserve_cpu_state_and_flags(self):
		lines = ['.setcpu "6502"', '.segment "CODE"']
		expected = []
		for value in (0, 1, 128, 255):
			for first, second in (('tax', 'txa'), ('txa', 'tax'), ('tay', 'tya'), ('tya', 'tay')):
				acc, x, y = value, (value + 1) & 255, (value + 2) & 255
				lines += [f'ldx #${x:02X}', f'ldy #${y:02X}', f'lda #${acc:02X}', 'sec', first, second,
					'php', 'sta $00B', 'jsr $F009', 'txa', 'sta $00B', 'jsr $F009',
					'tya', 'sta $00B', 'jsr $F009', 'pla', 'and #$83', 'sta $00B', 'jsr $F009']
				if first == 'tax': x = acc
				elif first == 'txa': acc = x
				elif first == 'tay': y = acc
				else: acc = y
				expected.extend((acc, x, y, 1 | (2 if acc == 0 else 0) | (acc & 0x80)))
		lines.append('rts')
		optimized = optimize_assembly(lines)
		self.assertEqual(len(lines) - len(optimized), 16)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for assembly in (lines, optimized):
				(root / 'program.s').write_text('\n'.join(assembly) + '\n')
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()], expected)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_optimized_and_unoptimized_execute_equivalently(self):
		source = ('func void report(u8 value):\n asm(\n lda value\n sta $00B\n jsr $F009\n )\nendfunc\n'
			'for index in 0..8:\n report(index)\nendfor\n')
		tree, _ = analyze_tree(parse(source))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			outputs = []
			for enabled in (False, True):
				assembly = generate(tree, optimize_assembly_output=enabled)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				outputs.append(result.stdout)
			self.assertEqual(outputs[0], outputs[1])
			self.assertEqual(outputs[0], ''.join(f'wait counter={i}\n' for i in range(8)))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65')), 'cc65 required')
	def test_cli_build_opt_out_changes_generated_cartridge(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source = root / 'main.wl'
			source.write_text('func void helper(u8 value):\n asm(\n lda value\n sta $00B\n )\nendfunc\nhelper(7)\n')
			plain, optimized = root / 'plain.bin', root / 'optimized.bin'
			for output, options in ((plain, ['--no-assembly-optimization']), (optimized, [])):
				subprocess.run([sys.executable, str(ROOT / 'src/whizlang/build.py'), str(source), '-o', str(output), *options], check=True, capture_output=True, text=True)
			self.assertNotEqual(plain.read_bytes(), optimized.read_bytes())
			for options, present in (([], False), (['--no-assembly-optimization'], True)):
				result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/codegen.py'), str(source), *options], check=True, capture_output=True, text=True)
				self.assertEqual('\tpha\n\tpla\n' in result.stdout, present)


if __name__ == '__main__': unittest.main()
