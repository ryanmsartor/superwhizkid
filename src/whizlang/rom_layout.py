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
	any bank-switching overhead. A first-fit plan supplies an upper bound;
	exact search checks smaller supported cartridge sizes when necessary.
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
	items.sort(key=lambda item: (-item[1], item[0]))
	used = []
	placements = []
	for name, size in items:
		bank_index = next((i for i, occupied in enumerate(used) if occupied + size <= BANK_SIZE), len(used))
		if bank_index == len(used): used.append(0)
		placements.append(Placement(name, bank_index + 1, 0xA000 + used[bank_index], size))
		used[bank_index] += size
	upper = size_for_banks(1 + len(used)) if len(used) <= 31 else None
	for rom_size in AUTHENTIC_ROM_SIZES[1:]:
		if upper is not None and rom_size >= upper:
			return BankPlan(upper, tuple(placements))
		capacity = rom_size // BANK_SIZE - 1
		if sum(size for _, size in items) > capacity * BANK_SIZE: continue
		assignment = _pack_sections(items, capacity)
		if assignment is not None:
			used = [0] * capacity
			result = []
			for (name, size), bank_index in zip(items, assignment):
				result.append(Placement(name, bank_index + 1, 0xA000 + used[bank_index], size))
				used[bank_index] += size
			return BankPlan(rom_size, tuple(result))
	raise ValueError('program exceeds the largest supported banked cartridge')


def _pack_sections(items, capacity):
	"""Find a packing using iterative backtracking and equivalent-bin pruning."""
	used = [0] * capacity
	assignment = []
	choices = [0]
	while choices:
		index = len(assignment)
		if index == len(items): return assignment
		size = items[index][1]
		candidate = choices[-1]
		while candidate < capacity:
			if used[candidate] + size <= BANK_SIZE and used[candidate] not in used[:candidate]: break
			candidate += 1
		if candidate == capacity:
			choices.pop()
			if assignment:
				previous = assignment.pop()
				used[previous] -= items[len(assignment)][1]
			continue
		choices[-1] = candidate + 1
		assignment.append(candidate)
		used[candidate] += size
		choices.append(0)
	return None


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
