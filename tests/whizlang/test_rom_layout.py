# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.rom_layout import BANK_SIZE, bank_offset, plan_banked_sections, size_for_banks


class RomLayoutTests(unittest.TestCase):
	def test_search_finds_smaller_cartridge_than_first_fit(self):
		sections = [(str(i), size * 1600) for i, size in enumerate((2, 2, 2, 3, 5, 6, 9))]
		plan = plan_banked_sections(BANK_SIZE, sections)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertEqual(len({p.bank for p in plan.placements}), 3)
		for bank in {p.bank for p in plan.placements}:
			self.assertLessEqual(sum(p.size for p in plan.placements if p.bank == bank), BANK_SIZE)

	def test_plan_packs_sections_without_overlapping_fixed_bank(self):
		sections = [('small', 0x1000), ('large', 0x3000), ('other', 0x2800), ('tail', 0x1800)]
		plan = plan_banked_sections(0x3fff, sections)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertEqual({p.name for p in plan.placements}, {name for name, _ in sections})
		self.assertEqual(plan, plan_banked_sections(0x3fff, reversed(sections)))
		for i, p in enumerate(plan.placements):
			self.assertGreaterEqual(p.bank, 1)
			self.assertGreaterEqual(p.address, 0xA000)
			self.assertLessEqual(p.address + p.size, 0xE000)
			for q in plan.placements[i + 1:]:
				if p.bank == q.bank:
					self.assertTrue(p.address + p.size <= q.address or q.address + q.size <= p.address)

	def test_plan_capacity_and_rejections(self):
		self.assertEqual(plan_banked_sections(BANK_SIZE, [(str(i), BANK_SIZE) for i in range(3)]).rom_size, 0x10000)
		self.assertEqual(plan_banked_sections(BANK_SIZE, [(str(i), BANK_SIZE) for i in range(4)]).rom_size, 0x20000)
		for fixed, sections in ((BANK_SIZE + 1, []), (0, [('large', BANK_SIZE + 1)]),
				(0, [('zero', 0)]), (0, [('x', 1), ('x', 1)]),
				(0, [(str(i), BANK_SIZE) for i in range(32)])):
			with self.subTest(fixed=fixed, sections=sections), self.assertRaises(ValueError):
				plan_banked_sections(fixed, sections)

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
