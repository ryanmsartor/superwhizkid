# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_compositor import compositor_selectors, fixed_rom_planes_contain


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


if __name__ == '__main__':
	unittest.main()
