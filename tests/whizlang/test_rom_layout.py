# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_layout import bank_offset, size_for_banks


class RomLayoutTests(unittest.TestCase):
	def test_smallest_banked_size_at_boundaries(self):
		for banks, expected in ((1, 0x10000), (4, 0x10000), (5, 0x20000),
				(8, 0x20000), (9, 0x40000), (16, 0x40000),
				(17, 0x80000), (32, 0x80000)):
			with self.subTest(banks=banks):
				self.assertEqual(size_for_banks(banks), expected)
		for banks in (0, -1, 33, True):
			with self.subTest(banks=banks), self.assertRaises(ValueError):
				size_for_banks(banks)

	def test_selectable_window_maps_to_physical_banks(self):
		self.assertEqual(bank_offset(0, 0xA000, 0x10000), 0)
		self.assertEqual(bank_offset(1, 0xA000, 0x10000), 0x4000)
		self.assertEqual(bank_offset(3, 0xDFFF, 0x10000), 0xFFFF)
		for bank, address, size in ((4, 0xA000, 0x10000), (0, 0x9FFF, 0x10000),
				(0, 0xE000, 0x10000), (0, 0xA000, 0x8000)):
			with self.subTest(bank=bank, address=address, size=size), self.assertRaises(ValueError):
				bank_offset(bank, address, size)


if __name__ == '__main__':
	unittest.main()
