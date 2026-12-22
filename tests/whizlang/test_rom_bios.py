# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import Generator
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


if __name__ == '__main__':
	unittest.main()
