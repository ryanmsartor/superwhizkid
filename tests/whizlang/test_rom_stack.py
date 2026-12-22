# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_calls import bank_call_stub
from src.whizlang.rom_stack import stack_peaks, validate_banked_stack


class RomStackTests(unittest.TestCase):
	def test_nested_calls_and_local_branches(self):
		assembly = '''.segment "CODE"
wl_entry:
 pha
 jsr wl_bank_call_s1
 pla
 rts
wl_fn_s1:
 bne :+
 pha
 pla
:
 rts
wl_irq:
 rts
wl_nmi:
 rts
''' + bank_call_stub('wl_fn_s1', 1, 0x40)
		peaks = stack_peaks(assembly)
		self.assertEqual(peaks['wl_fn_s1'], 1)
		self.assertGreater(peaks['wl_bank_call_s1'], 5)
		self.assertEqual(peaks['wl_entry'], 3 + peaks['wl_bank_call_s1'])

	def test_rejects_recursion_unbalanced_paths_and_stack_pointer_edits(self):
		for body in ('jsr wl_entry\n rts', 'pha\n rts', 'tsx\n rts', 'jmp nowhere'):
			with self.subTest(body=body), self.assertRaises(ValueError):
				stack_peaks('.segment "CODE"\nwl_entry:\n ' + body + '\n')

	def test_rejects_calls_deeper_than_the_stack(self):
		assembly = '.segment "CODE"\nwl_entry:\n jsr wl_fn_s0\n rts\n'
		for i in range(130):
			assembly += f'wl_fn_s{i}:\n' + (f' jsr wl_fn_s{i + 1}\n' if i < 129 else '') + ' rts\n'
		with self.assertRaisesRegex(ValueError, 'stack capacity'):
			stack_peaks(assembly)

	def test_counts_staged_values_across_calls(self):
		assembly = '.segment "CODE"\nwl_entry:\n' + ' pha\n' * 250 + ' jsr wl_fn_s1\n' + ' pla\n' * 250 + ' rts\n'
		assembly += 'wl_fn_s1:\n' + ' pha\n' * 5 + ' pla\n' * 5 + ' rts\n'
		self.assertEqual(stack_peaks(assembly)['wl_entry'], 257)

	def test_runtime_entry_call_counts_toward_stack_limit(self):
		assembly = '.segment "CODE"\nwl_entry:\n' + ' pha\n' * 255 + ' pla\n' * 255 + ' rts\n'
		with self.assertRaisesRegex(ValueError, 'stack capacity'):
			validate_banked_stack(assembly)
		assembly = '.segment "CODE"\nwl_entry:\n' + ' pha\n' * 180 + ' pla\n' * 180 + ' rts\n'
		assembly += 'wl_irq:\n rts\nwl_nmi:\n rts\n'
		with self.assertRaisesRegex(ValueError, 'stack capacity'):
			validate_banked_stack(assembly)

	def test_bios_and_nested_interrupt_budget_counts_toward_stack_limit(self):
		assembly = '''.segment "CODE"
wl_entry:
 jsr $F012
 rts
wl_irq:
 rts
wl_nmi:
 rts
'''
		peaks = validate_banked_stack(assembly)
		self.assertEqual(peaks['wl_entry'], 34)
		assembly = '.segment "CODE"\nwl_entry:\n rts\nwl_irq:\n' + ' pha\n' * 91 + ' pla\n' * 91
		assembly += ' rts\nwl_nmi:\n' + ' pha\n' * 91 + ' pla\n' * 91 + ' rts\n'
		with self.assertRaisesRegex(ValueError, 'with interrupts'):
			validate_banked_stack(assembly)


if __name__ == '__main__':
	unittest.main()
