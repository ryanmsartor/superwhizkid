# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import Generator
from src.whizlang.bank_build import _first_unsafe_asm, _prune_unreachable_functions, _unsafe_asm
from src.whizlang.parser import parse
from src.whizlang.rom_bios import (fixed_graphic_f015_blocks, fixed_row_stream_f01b_blocks,
	fixed_string_f012_blocks, reachable_source_functions)
from src.whizlang.typecheck import analyze_tree


class RomBiosTests(unittest.TestCase):
	def test_constant_row_stream_requires_in_bounds_terminator(self):
		wrapper = ('func void draw(u16 pointer):\n asm(\n lda $015\n and #%10111111\n sta $015\n'
			' lda pointer[lo]\n sta $000\n lda pointer[hi]\n sta $001\n jsr $F01B\n )\nendfunc\n')
		def proof(values, tail='draw(@stream[0])\n'):
			tree, _ = analyze_tree(parse('const arr u8 stream = [' + values + ']\n' + wrapper + tail))
			return fixed_row_stream_f01b_blocks(Generator(tree))
		self.assertEqual(len(proof('0, 5, 1, $FF, $FE')), 1)
		self.assertEqual(len(proof('$FE')), 1)
		self.assertFalse(proof('0, 5, 1, $FF'))
		self.assertFalse(proof('0, 5'))
		self.assertFalse(proof('0, 5, 1, $FF, $FE', 'draw(@stream[0])\ndraw($A000)\n'))
	def test_unreachable_calls_do_not_invalidate_bios_proof(self):
		wrapper = ('func void show(u16 ptr):\n asm(\n lda ptr[lo]\n sta $000\n'
			' lda ptr[hi]\n sta $001\n jsr $F012\n )\nendfunc\n')
		source = ('const str message = "Hi"\n' + wrapper +
			'func void unused():\n show($A000)\nendfunc\nshow(@message)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		dead = next(node for node in tree['body'] if node.get('name') == 'unused')
		generator.tree['body'].append(dead)
		self.assertNotIn(dead['symbol'], reachable_source_functions(generator))
		self.assertEqual(len(fixed_string_f012_blocks(generator)), 1)
		interrupt = source.replace('func void unused()', 'func nmi unused()')
		self.assertFalse(self.proof(interrupt))

	def test_unreachable_assembly_is_removed_after_reachability_validation(self):
		source = ('u8 item = 1\nfunc void unused(u8 parameter):\n asm(\n jsr $F018\n )\nendfunc\n'
			'asm(\n lda $04\n)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		dead = next(node for node in tree['body'] if node.get('name') == 'unused')
		if not any(node.get('symbol') == dead['symbol'] for node in generator.tree['body']):
			generator.tree['body'].append(dead)
		reachable = reachable_source_functions(generator)
		self.assertIsNone(_first_unsafe_asm(generator.tree, 0x40, generator, reachable=reachable))
		_prune_unreachable_functions(generator, reachable)
		self.assertNotIn('jsr $F018', generator.generate(optimize_assembly_output=False))
		live_source = source + 'unused(0)\n'
		live_tree, _ = analyze_tree(parse(live_source))
		live_generator = Generator(live_tree)
		self.assertIsNotNone(_first_unsafe_asm(live_generator.tree, 0x40, live_generator,
			reachable=reachable_source_functions(live_generator)))
	def test_fixed_tile_plane_proof_and_forwarding(self):
		tile = 'const tile image = [\n' + ' ........\n' * 8 + ']\n'
		wrapper = ('func void copy(u8 xpos, u8 ypos, u8 width, u8 height, u16 first, u16 second):\n asm(\n'
			' ldx xpos\n ldy ypos\n lda width\n sta $01C\n lda height\n sta $01D\n'
			' lda first[lo]\n sta $000\n lda first[hi]\n sta $001\n'
			' lda second[lo]\n sta $002\n lda second[hi]\n sta $003\n jsr $F015\n )\nendfunc\n')
		def proof(source):
			tree, _ = analyze_tree(parse(source))
			return fixed_graphic_f015_blocks(Generator(tree))
		direct = tile + wrapper + 'copy(0, 0, 8, 8, @image, @image + 8)\n'
		self.assertEqual(len(proof(direct)), 1)
		forward = tile + wrapper + ('func void draw(tile graphic):\n'
			' copy(0, 0, 8, 8, @graphic, @graphic + 8)\nendfunc\ndraw(image)\n')
		self.assertEqual(len(proof(forward)), 1)
		for source in (direct.replace('@image + 8', '@image + 9'),
				direct.replace('0, 0, 8, 8', '0, 0, 16, 16'),
				direct + 'asm(\n sed\n)\n'):
			with self.subTest(source=source): self.assertFalse(proof(source))

	def test_fixed_bitmap_header_and_plane_calculation(self):
		bitmap = 'const bitmap picture = [8, 2, 11111111 00000000]\n'
		wrapper = ('func void copy(u8 xpos, u8 ypos, u8 width, u8 height, u16 first, u16 second):\n asm(\n'
			' ldx xpos\n ldy ypos\n lda width\n sta $01C\n lda height\n sta $01D\n'
			' lda first[lo]\n sta $000\n lda first[hi]\n sta $001\n'
			' lda second[lo]\n sta $002\n lda second[hi]\n sta $003\n jsr $F015\n )\nendfunc\n')
		forwarder = ('func void draw(bitmap graphic):\n'
			' temp u16 plane_bytes = graphic[width][u16] / 8\n'
			' plane_bytes *= graphic[height][u16]\n'
			' copy(0, 0, graphic[width], graphic[height], @graphic + 2, @graphic + 2 + plane_bytes)\n'
			'endfunc\ndraw(picture)\n')
		def proof(source):
			tree, _ = analyze_tree(parse(source))
			return fixed_graphic_f015_blocks(Generator(tree))
		self.assertEqual(len(proof(bitmap + wrapper + forwarder)), 1)
		self.assertEqual(len(proof(bitmap.replace('const bitmap', 'const bmp') + wrapper + forwarder)), 1)
		for source in (bitmap + wrapper + forwarder.replace('/ 8', '/ 4'),
				bitmap + wrapper + forwarder.replace('@graphic + 2,', '@graphic + 1,'),
				bitmap.replace('const bitmap', 'bitmap') + wrapper + forwarder,
				bitmap + wrapper + forwarder + 'asm(\n sed\n)\n'):
			with self.subTest(source=source): self.assertFalse(proof(source))

	def proof(self, source):
		tree, _ = analyze_tree(parse(source))
		return fixed_string_f012_blocks(Generator(tree))

	def test_only_fixed_nonempty_strings_are_proven(self):
		wrapper = ('func void show(u16 ptr):\n asm(\n lda ptr[lo]\n sta $000\n'
			' lda ptr[hi]\n sta $001\n ldx #1\n ldy #2\n jsr $F012\n )\nendfunc\n')
		self.assertEqual(len(self.proof('const str message = "Hi"\n' + wrapper + 'show(@message)\n')), 1)
		for source in ('str message = "Hi"\n' + wrapper + 'show(@message)\n',
				'const str message = ""\n' + wrapper + 'show(@message)\n',
				'const str message = "Hi"\n' + wrapper + 'show(@message)\nshow($A000)\n',
				'const str message = "Hi"\n' + wrapper.replace(' ldx #1', ' sta $000\n ldx #1') + 'show(@message)\n'):
			with self.subTest(source=source): self.assertFalse(self.proof(source))

	def test_proof_approves_only_the_proven_block(self):
		source = ('const str message = "Hi"\nfunc void show(u16 ptr):\n asm(\n lda ptr[lo]\n sta $000\n'
			' lda ptr[hi]\n sta $001\n jsr $F012\n )\nendfunc\nshow(@message)\n')
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		block = next(node for node in generator.tree['body'] if node.get('kind') == 'function')['body'][0]
		self.assertTrue(_unsafe_asm(block, 0x40, generator))
		self.assertFalse(_unsafe_asm(block, 0x40, generator, fixed_string_f012_blocks(generator)))

	def test_forwarded_literal_and_constant_strings_are_proven(self):
		wrapper = ('func void show(u16 ptr):\n asm(\n lda ptr[lo]\n sta $000\n'
			' lda ptr[hi]\n sta $001\n jsr $F012\n )\nendfunc\n')
		forwarder = ('func void display(str text):\n u8 length = text[len]\n'
			' if length == 0:\n  return\n fi\n show(@text)\nendfunc\n')
		self.assertEqual(len(self.proof(wrapper + forwarder + 'display("Hi")\n')), 1)
		self.assertEqual(len(self.proof('const str message = "Hi"\n' + wrapper + forwarder + 'display(message)\n')), 1)
		for call in ('display("")', 'str message = "Hi"\ndisplay(message)'):
			with self.subTest(call=call): self.assertFalse(self.proof(wrapper + forwarder + call + '\n'))
		mutating = forwarder.replace('show(@text)', 'u8 accumulator = 0\n accumulator = 1\n show(@text)')
		self.assertFalse(self.proof(wrapper + mutating + 'display("Hi")\n'))

	def test_f033_output_descriptor_is_proven_only_after_formatting(self):
		draw = ('func void draw(u16 pointer):\n asm(\n lda pointer[lo]\n sta $000\n'
			' lda pointer[hi]\n sta $001\n ldx #0\n ldy #0\n jsr $F012\n )\nendfunc\n')
		format_ = ('func void format(bcd24 score):\n asm(\n lda score[hi]\n ldx score[mid]\n'
			' ldy score[lo]\n jsr $F033\n )\nendfunc\nconst u16 output = $0A1\n')
		display = ('func void display(bcd24 score):\n format(score)\n draw(output)\nendfunc\n'
			'bcd24 score = 123456\ndisplay(score)\n')
		self.assertEqual(len(self.proof(draw + format_ + display)), 1)
		for source in (draw + format_ + display.replace('format(score)\n draw(output)', 'draw(output)'),
				draw + format_.replace('$0A1', '$0A2') + display,
				draw + format_ + display.replace('format(score)\n draw(output)', 'draw(output)\n format(score)')):
			with self.subTest(source=source): self.assertFalse(self.proof(source))


if __name__ == '__main__':
	unittest.main()
