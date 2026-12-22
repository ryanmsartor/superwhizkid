# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
import shutil
import subprocess
import tempfile
from pathlib import Path

from src.whizlang.rom_layout import (BANK_SIZE, BankOption, BankPlan, Placement, bank_offset, banked_linker_assertions,
	banked_linker_config, plan_banked_sections, select_banked_functions, select_banked_options, size_for_banks)


class RomLayoutTests(unittest.TestCase):
	def test_many_large_options_select_512k(self):
		options = [BankOption(f'F{i}', 13000, 1, frozenset({f'f{i}'})) for i in range(20)]
		plan = select_banked_options(BANK_SIZE + 19 * 12900, options, 100)
		self.assertEqual(plan.rom_size, 0x80000)
		self.assertEqual(len(plan.placements), 19)
	def test_overlapping_function_and_data_options_are_not_selected_twice(self):
		options = [BankOption('FIRST', 6000, 1, frozenset({'first'})),
			BankOption('SECOND', 6000, 1, frozenset({'second'})),
			BankOption('GROUP', 15000, 2, frozenset({'first', 'second', 'data'}))]
		plan = select_banked_options(BANK_SIZE + 14000, options, 100)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertEqual([p.name for p in plan.placements], ['GROUP'])
		with self.assertRaisesRegex(ValueError, 'cannot be placed'):
			select_banked_options(BANK_SIZE + 15000, options, 100)

	def test_combined_shared_data_option_can_save_a_smaller_image(self):
		options = [BankOption(name.upper(), 3000, 1, frozenset({name})) for name in ('a', 'b', 'c')]
		options += [BankOption('AB', 7000, 2, frozenset({'a', 'b', 'one'})),
			BankOption('BC', 7000, 2, frozenset({'b', 'c', 'two'})),
			BankOption('ABC', 11000, 3, frozenset({'a', 'b', 'c', 'one', 'two'}))]
		plan = select_banked_options(BANK_SIZE + 10400, options, 100)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertEqual([p.name for p in plan.placements], ['ABC'])
	def test_function_selection_considers_fixed_savings_and_bank_packing(self):
		sections = [(f'F{i}', size * 1600) for i, size in enumerate((2, 2, 2, 3, 5, 6, 9))]
		fixed_size = BANK_SIZE + sum(size for _, size in sections)
		plan = select_banked_functions(fixed_size, sections, 0)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertEqual(len(plan.placements), len(sections))
		self.assertEqual(len({p.bank for p in plan.placements}), 3)
		plan = select_banked_functions(BANK_SIZE + 1000, [('SMALL', 1100), ('BIG', 2000)], 100)
		self.assertEqual(plan.rom_size, 0x10000)
		self.assertGreaterEqual(sum(p.size - 100 for p in plan.placements), 1000)
		with self.assertRaisesRegex(ValueError, 'cannot be placed'):
			select_banked_functions(BANK_SIZE + 2000, [('SMALL', 1000)], 100)

	def test_banked_linker_rejects_invalid_placements(self):
		for placement in (Placement('CODE', 1, 0xA000, 1), Placement('bad-name', 1, 0xA000, 1),
				Placement('DATA', 0, 0xA000, 1), Placement('DATA', 1, 0xA001, 1),
				Placement('DATA', 1, 0xA000, BANK_SIZE + 1)):
			with self.subTest(placement=placement), self.assertRaises(ValueError):
				banked_linker_config(BankPlan(0x10000, (placement,)))

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_banked_linker_emits_physical_banks(self):
		sections = [('PAYLOAD_A', 0x3000), ('PAYLOAD_B', 0x2000), ('PAYLOAD_C', 0x1000)]
		plan = plan_banked_sections(0x100, sections)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'layout.cfg').write_text(banked_linker_config(plan))
			(root / 'checks.s').write_text(banked_linker_assertions(plan))
			(root / 'program.s').write_text('.segment "HEADER"\n.byte $42\n.segment "ENTRY"\n.byte $43\n'
				'.segment "RUNTIME"\n.byte $44\n.segment "CODE"\n.byte $45\n' +
				''.join(f'.segment "{name}"\n.res ${size:04X}, ${index + 1:02X}\n'
					for index, (name, size) in enumerate(sections)))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ca65', str(root / 'checks.s'), '-o', str(root / 'checks.o')], check=True)
			link = ['ld65', '-C', str(root / 'layout.cfg'), str(root / 'program.o'), str(root / 'checks.o'), '-o', str(root / 'image')]
			subprocess.run(link, check=True)
			image = (root / 'image').read_bytes()
			self.assertEqual(len(image), 0x10000)
			self.assertEqual(image[0], 0x42)
			self.assertEqual(image[0x20], 0x43)
			for placement in plan.placements:
				value = next(i + 1 for i, item in enumerate(sections) if item[0] == placement.name)
				offset = bank_offset(placement.bank, placement.address, len(image))
				self.assertEqual(image[offset:offset + placement.size], bytes([value]) * placement.size)
			(root / 'program.s').write_text((root / 'program.s').read_text().replace('.res $1000, $03', '.res $0FFF, $03'))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			failed = subprocess.run(link, capture_output=True, text=True)
			self.assertNotEqual(failed.returncode, 0)
			self.assertIn('banked segment size changed: PAYLOAD_C', failed.stderr)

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
