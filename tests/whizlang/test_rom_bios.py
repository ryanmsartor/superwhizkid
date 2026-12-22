# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import Generator
from src.whizlang.bank_build import _unsafe_asm
from src.whizlang.parser import parse
from src.whizlang.rom_bios import fixed_string_f012_blocks
from src.whizlang.typecheck import analyze_tree


class RomBiosTests(unittest.TestCase):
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


if __name__ == '__main__':
	unittest.main()
