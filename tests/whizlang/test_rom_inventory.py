# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_inventory import FunctionSpan, function_spans


class RomInventoryTests(unittest.TestCase):
	def test_function_offsets_and_irq_boundary(self):
		listing = '''000000r 1               wl_entry:
000004r 1               wl_fn_s1:
000004r 1  A9 01         lda #$01
000006r 1               wl_return_1:
000006r 1  60            rts
000007r 1               wl_fn_s2:
000009r 1  60            rts
00000Ar 1               wl_irq:
'''
		self.assertEqual(function_spans(listing), (FunctionSpan('wl_fn_s1', 4, 3), FunctionSpan('wl_fn_s2', 7, 3)))

	def test_rejects_segment_changes_and_incomplete_listing(self):
		with self.assertRaisesRegex(ValueError, 'segment change'):
			function_spans('000000r 1               wl_fn_s1:\n000000r 1               .segment "OTHER"\n')
		with self.assertRaisesRegex(ValueError, 'IRQ wrapper'):
			function_spans('000000r 1               wl_fn_s1:\n')


if __name__ == '__main__':
	unittest.main()
