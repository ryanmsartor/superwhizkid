# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.graphics_bank import GraphicsBank


class GraphicsBankTests(unittest.TestCase):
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
