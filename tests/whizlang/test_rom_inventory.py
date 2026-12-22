# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_inventory import (FunctionSpan, RegionReferences, direct_call_graph,
	function_spans, reachable_functions, region_references)


class RomInventoryTests(unittest.TestCase):
	def test_rom_data_and_unresolved_transfers(self):
		assembly = '''wl_entry:
 jsr wl_fn_s1
wl_fn_s1:
 lda #<wl_string_1
 ldx #>wl_string_1
 lda wl_font_s2,x
 jsr $F012
 jmp (ptr)
 bne wl_local
wl_local:
 rts
wl_irq:
 rts
wl_nmi:
 rts
wl_string_1:
 .byte $01
.segment "FONT"
wl_font_s2:
 .byte $00
'''
		refs = region_references(assembly)['wl_fn_s1']
		self.assertEqual(refs, RegionReferences(('wl_font_s2', 'wl_string_1'), ('jmp (ptr)', 'jsr $F012')))

	def test_interrupt_reachability_through_direct_transfers_and_cycles(self):
		assembly = '''wl_entry:
 jsr wl_fn_s1
wl_fn_s1:
 jsr wl_fn_s2 ; common helper
wl_fn_s2:
 jmp wl_fn_s1
wl_fn_s3:
 jsr wl_fn_s2
wl_irq:
 jsr wl_fn_s3
 rts
wl_nmi:
 jsr wl_fn_s2
 rts
wl_data:
 .byte $20
'''
		graph = direct_call_graph(assembly)
		self.assertEqual(reachable_functions(graph, 'wl_irq'), {'wl_fn_s1', 'wl_fn_s2', 'wl_fn_s3'})
		self.assertEqual(reachable_functions(graph, 'wl_nmi'), {'wl_fn_s1', 'wl_fn_s2'})
		self.assertEqual(reachable_functions(graph, 'missing'), set())
		self.assertNotIn('wl_fn_s3', graph['wl_nmi'])

	def test_transfers_to_internal_labels_resolve_to_owner(self):
		assembly = '''wl_entry:
 jsr wl_internal
wl_fn_s1:
wl_internal:
 jsr wl_other
 rts
wl_fn_s2:
wl_other:
 rts
wl_irq:
 jmp wl_internal
 rts
wl_nmi:
 rts
'''
		graph = direct_call_graph(assembly)
		self.assertEqual(reachable_functions(graph, 'wl_irq'), {'wl_fn_s1', 'wl_fn_s2'})
		self.assertEqual(reachable_functions(graph, 'wl_entry'), {'wl_fn_s1', 'wl_fn_s2'})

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
