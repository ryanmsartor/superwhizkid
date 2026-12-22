# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import Generator
from src.whizlang.parser import parse
from src.whizlang.rom_bios import fixed_row_stream_f01b_blocks, reachable_source_functions
from src.whizlang.rom_compositor import compositor_selectors, fixed_compositor_f027_blocks, fixed_rom_planes_contain
from src.whizlang.typecheck import analyze_tree


class RomCompositorTests(unittest.TestCase):
	def test_object_disable_background_ff_and_large_wrap(self):
		selectors = compositor_selectors(small_objects=[3, 255], large_objects=[254, 255], background=[255])
		self.assertEqual(selectors, {0, 1, 3, 254, 255})
		self.assertEqual(compositor_selectors(small_objects=[255], large_objects=[255]), set())
		for invalid in (-1, 256, True):
			with self.subTest(invalid=invalid), self.assertRaises(ValueError):
				compositor_selectors(background=[invalid])

	def test_every_read_must_fit_both_planes_and_fixed_window(self):
		selectors = compositor_selectors(small_objects=[0], large_objects=[1])
		self.assertTrue(fixed_rom_planes_contain(selectors, [(0x7000, 40), (0x8000, 40)]))
		self.assertFalse(fixed_rom_planes_contain(selectors, [(0x7000, 40), (0x8000, 39)]))
		self.assertFalse(fixed_rom_planes_contain(selectors, [(0x9ff0, 40), (0x8000, 40)]))
		self.assertFalse(fixed_rom_planes_contain(selectors, [(0xa000, 40), (0x8000, 40)]))
		self.assertFalse(fixed_rom_planes_contain(compositor_selectors(background=[255]), [(0x7000, 2040), (0x8000, 2048)]))
		self.assertTrue(fixed_rom_planes_contain(compositor_selectors(background=[255]), [(0x7000, 2048), (0x8000, 2048)]))
		with self.assertRaises(ValueError): fixed_rom_planes_contain([0], [(0x7000, 8)])

	def test_f027_proof_accepts_fixed_bases_records_and_row_map(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile icon = [{rows}]
const u8 blank_selector = icon[sel]
const arr u8 background = [0, blank_selector, 32, $FF, $FE]
func void set_bases(u16 zero, u16 one):
 asm(
  lda zero[lo]
  sta $006
  lda zero[hi]
  sta $007
  lda one[lo]
  sta $008
  lda one[hi]
  sta $009
 )
endfunc
func void stream(u16 pointer):
 asm(
  lda pointer[lo]
  sta $000
  lda pointer[hi]
  sta $001
  jsr $F01B
 )
endfunc
func void init(u8 index, tile image):
 t u8 selector = image[sel]
 asm(
  lda index
  asl
  asl
  asl
  tax
  lda selector
  sta $0063,x
  lda #$80
  sta $0068,x
 )
endfunc
func void process():
 asm(
  jsr $F027
 )
endfunc
set_bases(icon[p0], icon[p1])
stream(@background[0])
init(0, icon)
process()
'''
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		streams = fixed_row_stream_f01b_blocks(generator)
		self.assertEqual(len(fixed_compositor_f027_blocks(generator, reachable_source_functions(generator), streams)), 1)
		for calls in (
			'process()\nset_bases(icon[p0], icon[p1])\nstream(@background[0])\ninit(0, icon)\nprocess()\n',
			'set_bases(icon[p0], icon[p1])\ninit(0, icon)\nprocess()\nstream(@background[0])\n',
		):
			reordered = source[:source.rfind('set_bases(')] + calls
			tree, _ = analyze_tree(parse(reordered))
			generator = Generator(tree)
			streams = fixed_row_stream_f01b_blocks(generator)
			with self.subTest(calls=calls):
				self.assertFalse(fixed_compositor_f027_blocks(generator, reachable_source_functions(generator), streams))

	def test_f027_proof_rejects_mutable_bases_and_dynamic_objects(self):
		rows = ' '.join(['11111111'] * 8)
		wrappers = f'''const tile fixed = [{rows}]
tile image = [{rows}]
func void set_bases(u16 zero, u16 one):
 asm(
  lda zero[lo]
  sta $006
  lda zero[hi]
  sta $007
  lda one[lo]
  sta $008
  lda one[hi]
  sta $009
 )
endfunc
func void process():
 asm(
  jsr $F027
 )
endfunc
set_bases(image[p0], image[p1])
process()
'''
		tree, _ = analyze_tree(parse(wrappers))
		generator = Generator(tree)
		self.assertFalse(fixed_compositor_f027_blocks(generator, reachable_source_functions(generator), ()))
		dynamic_object = wrappers.replace('set_bases(image[p0], image[p1])',
			'''func void init(u8 index, tile graphic):
 t u8 selector = graphic[sel]
 asm(
  lda index
  asl
  asl
  asl
  tax
  lda selector
  sta $0063,x
 )
endfunc
set_bases(fixed[p0], fixed[p1])
init(0, image)''')
		tree, _ = analyze_tree(parse(dynamic_object))
		generator = Generator(tree)
		self.assertFalse(fixed_compositor_f027_blocks(generator, reachable_source_functions(generator), ()))


if __name__ == '__main__':
	unittest.main()
