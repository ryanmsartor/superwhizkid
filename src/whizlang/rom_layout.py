# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Physical layouts for flat and common-mapper Gamate cartridges."""

from dataclasses import dataclass

BANK_SIZE = 0x4000
FLAT_ROM_SIZE = 0x8000
AUTHENTIC_ROM_SIZES = (0x8000, 0x10000, 0x20000, 0x40000, 0x80000)


@dataclass(frozen=True)
class Placement:
	name: str
	bank: int
	address: int
	size: int


@dataclass(frozen=True)
class BankPlan:
	rom_size: int
	placements: tuple[Placement, ...]


def plan_banked_sections(fixed_size, sections):
	"""Pack indivisible sections into upper-window banks after fixed bank zero.

	fixed_size includes the header, entry stubs, runtime and any other content
	that must remain mapped. Sections are (unique name, byte size) pairs whose
	contents are independently movable. Sizes must already include padding and
	any bank-switching overhead. This first-fit decreasing heuristic is
	deterministic, but does not guarantee the globally smallest packing.
	"""
	if not isinstance(fixed_size, int) or isinstance(fixed_size, bool) or not 0 <= fixed_size <= BANK_SIZE:
		raise ValueError('fixed content must fit in bank zero')
	items = list(sections)
	names = set()
	for name, size in items:
		if not isinstance(name, str) or not name or name in names:
			raise ValueError('section names must be unique nonempty strings')
		if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= BANK_SIZE:
			raise ValueError(f'section {name} must fit within one bank')
		names.add(name)
	used = []
	placements = []
	for name, size in sorted(items, key=lambda item: (-item[1], item[0])):
		bank_index = next((i for i, occupied in enumerate(used) if occupied + size <= BANK_SIZE), len(used))
		if bank_index == len(used): used.append(0)
		placements.append(Placement(name, bank_index + 1, 0xA000 + used[bank_index], size))
		used[bank_index] += size
	return BankPlan(size_for_banks(1 + len(used)), tuple(placements))


def size_for_banks(bank_count):
	"""Choose the smallest banked cartridge containing the requested physical banks.

	Bank zero is fixed in the lower window and is also selectable in the upper
	window. Callers must count it once, even though it has two CPU mappings.
	"""
	if not isinstance(bank_count, int) or isinstance(bank_count, bool) or bank_count < 1:
		raise ValueError('bank count must be a positive integer')
	for size in AUTHENTIC_ROM_SIZES[1:]:
		if bank_count * BANK_SIZE <= size:
			return size
	raise ValueError('program exceeds the largest supported banked cartridge')


def bank_offset(bank, address, rom_size):
	"""Translate an upper-window CPU address to a physical banked ROM offset."""
	if rom_size not in AUTHENTIC_ROM_SIZES[1:]:
		raise ValueError('unsupported banked cartridge size')
	if not isinstance(bank, int) or isinstance(bank, bool) or not 0 <= bank < rom_size // BANK_SIZE:
		raise ValueError('bank is outside the cartridge')
	if not isinstance(address, int) or isinstance(address, bool) or not 0xA000 <= address <= 0xDFFF:
		raise ValueError('address is outside the upper cartridge window')
	return bank * BANK_SIZE + address - 0xA000
