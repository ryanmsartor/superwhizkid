# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.graphics_bank import GraphicsBank
from src.whizlang.codegen import CodegenError, Generator, generate
from src.whizlang.typecheck import analyze
from src.whizlang.semantic import SemanticError


class GraphicsBankTests(unittest.TestCase):
	def test_selectors_are_constant_expressions_for_map_arrays(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile first = [{rows}]
const tile second = [{rows}]
const u8 first_slot = first[sel]
const arr u8 mapdata = [first_slot second[selector] first[sel]]
u8 value = mapdata[1]
asm(
 lda value
)
'''
		tree, _ = analyze(source)
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\t.byte $03, $00, $01, $00', assembly)
		self.assertIn('wl_graphics_plane_0:', assembly)
		self.assertIn('wl_graphics_plane_1:', assembly)
	def test_source_accessors_emit_shared_bases_and_selectors(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
const tile icon = [11111111 11111111 11111111 11111111 11111111 11111111 11111111 11111111]
u8 first = image[sel]
u8 second = icon[selector]
u16 basezero = image[p0]
u16 baseone = icon[p1]
u16 original = @image
asm(
 lda first
 lda second
 lda basezero
 lda baseone
 lda original
)
'''
		tree, _ = analyze(source)
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('lda #$04', assembly)
		self.assertIn('lda #<wl_graphics_plane_0', assembly)
		self.assertIn('lda #<wl_graphics_plane_1', assembly)
		self.assertIn('wl_graphics_plane_0:', assembly)
		self.assertIn('wl_graphics_plane_1:', assembly)
		self.assertIn('wl_constant_', assembly)

	def test_source_accessors_reject_mutation_and_mutable_assets(self):
		rows = ' '.join(['................'] * 16)
		for source in (f'sprite image = [{rows}]\nu8 value = image[sel]\n',
			f'const sprite image = [{rows}]\nimage[sel] = 2\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError):
				analyze(source)
	def test_tile_and_sprite_are_packed_in_selector_order(self):
		bank = GraphicsBank()
		self.assertEqual(bank.add('tile', bytes([1] * 8 + [2] * 8)), 0)
		blocks = [bytes([i] * 8) for i in range(8)]
		self.assertEqual(bank.add('sprite', b''.join(blocks)), 1)
		self.assertEqual(bank.planes[0], bytes([1] * 8) + b''.join(blocks[i] for i in (0, 2, 1, 3)))
		self.assertEqual(bank.planes[1], bytes([2] * 8) + b''.join(blocks[i] for i in (4, 6, 5, 7)))

	def test_capacity_and_invalid_input_leave_bank_unchanged(self):
		bank = GraphicsBank()
		for _ in range(256):
			bank.add('tile', bytes(16))
		before = tuple(bytes(p) for p in bank.planes)
		for kind, data in [('tile', bytes(16)), ('sprite', bytes(64)), ('tile', bytes(15)), ('glyph', bytes(8))]:
			with self.assertRaises(ValueError):
				bank.add(kind, data)
			self.assertEqual(tuple(bytes(p) for p in bank.planes), before)

	def test_generator_packs_live_constant_once_and_emits_plane_labels(self):
		rows = ' '.join(['1.......2.......'] * 16)
		tree, _ = analyze(f'const sprite image = [{rows}]\nu16 addr = @image\nasm(\n lda addr\n)\n')
		generator = Generator(tree)
		decl = next(n for n in generator.tree['body'] if n.get('name') == 'image')
		self.assertEqual(generator.bank_constant_graphic(decl, decl), 0)
		self.assertEqual(generator.bank_constant_graphic(decl, decl), 0)
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertIn('wl_graphics_plane_0:\n', assembly)
		self.assertIn('wl_graphics_plane_1:\n', assembly)
		self.assertEqual(generator.graphics_bank.planes[0], bytes([128] * 8 + [0] * 8 + [128] * 8 + [0] * 8))
		self.assertEqual(generator.graphics_bank.planes[1], bytes([0] * 8 + [128] * 8 + [0] * 8 + [128] * 8))

	def test_generator_rejects_mutable_bank_image(self):
		rows = ' '.join(['................'] * 16)
		tree, _ = analyze(f'sprite image = [{rows}]\nu16 addr = @image\nasm(\n lda addr\n)\n')
		generator = Generator(tree)
		decl = next(n for n in generator.tree['body'] if n.get('name') == 'image')
		with self.assertRaisesRegex(CodegenError, 'requires a constant'):
			generator.bank_constant_graphic(decl, decl)
