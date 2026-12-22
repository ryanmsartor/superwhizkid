# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Physical layouts for flat and common-mapper Gamate cartridges."""

from dataclasses import dataclass
import re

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


@dataclass(frozen=True)
class BankOption:
	name: str
	size: int
	stub_count: int
	members: frozenset[str]


def select_banked_options(fixed_size, options, stub_size):
	"""Find a smallest supported layout among non-overlapping placement options."""
	if not isinstance(fixed_size, int) or isinstance(fixed_size, bool) or fixed_size < 0:
		raise ValueError('invalid fixed content size')
	if not isinstance(stub_size, int) or isinstance(stub_size, bool) or stub_size < 0:
		raise ValueError('invalid stub size')
	items = list(options)
	if len({item.name for item in items}) != len(items): raise ValueError('duplicate option name')
	for item in items:
		if (not isinstance(item.name, str) or not item.name or not isinstance(item.size, int) or isinstance(item.size, bool)
			or item.size <= 0 or not isinstance(item.stub_count, int) or isinstance(item.stub_count, bool)
			or item.stub_count < 1 or not isinstance(item.members, frozenset) or not item.members
			or any(not isinstance(x, str) or not x for x in item.members)):
			raise ValueError('invalid bank placement option')
	items = sorted((item for item in items if item.size <= BANK_SIZE and item.size > item.stub_count * stub_size),
		key=lambda item: (-(item.size - item.stub_count * stub_size), item.name))
	member_ids = {name: i for i, name in enumerate(sorted({name for item in items for name in item.members}))}
	masks = [sum(1 << member_ids[name] for name in item.members) for item in items]
	remaining = [0] * (len(items) + 1)
	min_size = [BANK_SIZE + 1] * (len(items) + 1)
	for i in range(len(items) - 1, -1, -1):
		remaining[i] = remaining[i + 1] + items[i].size - items[i].stub_count * stub_size
		min_size[i] = min(min_size[i + 1], items[i].size)
	need = max(0, fixed_size - BANK_SIZE)
	for rom_size in AUTHENTIC_ROM_SIZES[1:]:
		capacity = rom_size // BANK_SIZE - 1
		stack = [(0, need, (0,) * capacity, 0, ())]
		visited = set()
		while stack:
			index, deficit, used, occupied_members, chosen = stack.pop()
			if deficit <= 0:
				cursor = [0] * capacity
				placements = []
				for item_index, bank in chosen:
					item = items[item_index]
					placements.append(Placement(item.name, bank + 1, 0xA000 + cursor[bank], item.size))
					cursor[bank] += item.size
				return BankPlan(rom_size, tuple(placements))
			if index == len(items) or remaining[index] < deficit: continue
			free = [BANK_SIZE - occupied for occupied in used]
			if sum(free) < deficit: continue
			# Even under ideal packing, each selected section consumes at least
			# the smallest remaining section size. Savings are sorted descending.
			slots = sum(space // min_size[index] for space in free)
			if remaining[index] - remaining[min(len(items), index + slots)] < deficit: continue
			key = (index, deficit, tuple(sorted(used)), occupied_members)
			if key in visited: continue
			visited.add(key)
			stack.append((index + 1, deficit, used, occupied_members, chosen))
			item = items[index]
			if occupied_members & masks[index]: continue
			seen = set()
			for bank, occupied in enumerate(used):
				if occupied in seen or occupied + item.size > BANK_SIZE: continue
				seen.add(occupied)
				next_used = list(used)
				next_used[bank] += item.size
				stack.append((index + 1, deficit - item.size + item.stub_count * stub_size,
					tuple(next_used), occupied_members | masks[index], chosen + ((index, bank),)))
	raise ValueError('program cannot be placed in supported banked ROM sizes')


def banked_linker_config(plan):
	"""Generate an ld65 layout for a packed bank plan.

	Each movable section uses its placement name as its ca65 segment name.
	Fixed CODE, runtime, font, header, and entry occupy physical bank zero.
	Link the assembly returned by banked_linker_assertions to verify sizes.
	"""
	if plan.rom_size not in AUTHENTIC_ROM_SIZES[1:]:
		raise ValueError('unsupported banked cartridge size')
	banks = [[] for _ in range(plan.rom_size // BANK_SIZE)]
	names = set()
	for section in plan.placements:
		if (not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', section.name)
			or section.name.upper() in {'HEADER', 'ENTRY', 'FONT', 'RUNTIME', 'CODE'}
			or section.name in names):
			raise ValueError('invalid or duplicate linker segment name')
		if not 1 <= section.bank < len(banks) or not 0 < section.size <= BANK_SIZE:
			raise ValueError('section is outside selectable banks')
		names.add(section.name)
		banks[section.bank].append(section)
	for bank in banks[1:]:
		end = 0xA000
		for section in sorted(bank, key=lambda p: p.address):
			if section.address != end or section.address + section.size > 0xE000:
				raise ValueError('bank sections must be contiguous and fit in the window')
			end += section.size
	lines = ['MEMORY {',
		'  HEADER_ROM: start = $6000, size = $0020, file = %O, fill = yes;',
		'  ENTRY_ROM: start = $6020, size = $0009, file = %O, fill = yes;',
		'  FIXED_ROM: start = $6029, size = $3FD7, file = %O, fill = yes;']
	for bank in range(1, len(banks)):
		lines.append(f'  BANK_{bank}: start = $A000, size = $4000, file = %O, fill = yes;')
	lines += ['}', 'SEGMENTS {', '  HEADER: load = HEADER_ROM, type = ro;',
		'  ENTRY: load = ENTRY_ROM, type = ro;', '  FONT: load = FIXED_ROM, type = ro, optional = yes;',
		'  RUNTIME: load = FIXED_ROM, type = ro;', '  CODE: load = FIXED_ROM, type = ro;']
	for bank, sections in enumerate(banks[1:], 1):
		for section in sorted(sections, key=lambda p: p.address):
			lines.append(f'  {section.name}: load = BANK_{bank}, type = ro, start = ${section.address:04X}, define = yes;')
	lines.append('}')
	return '\n'.join(lines) + '\n'


def banked_linker_assertions(plan):
	"""Generate link-time checks that actual segment sizes match the plan."""
	banked_linker_config(plan)  # Validate names and placement before emitting symbols.
	lines = ['; Generated banked ROM segment size checks.']
	for section in plan.placements:
		symbol = f'__{section.name}_SIZE__'
		lines.extend((f'.import {symbol}',
			f'.assert {symbol} = ${section.size:04X}, lderror, "banked segment size changed: {section.name}"'))
	return '\n'.join(lines) + '\n'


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


def select_banked_functions(fixed_size, sections, stub_size):
	"""Find the smallest banked layout able to free enough fixed-bank space.

	Each selected section is removed from fixed ROM and replaced by one stub.
	Search is exact for the supplied indivisible sections and fixed stub cost.
	"""
	if not isinstance(fixed_size, int) or isinstance(fixed_size, bool) or fixed_size < 0:
		raise ValueError('invalid fixed content size')
	if not isinstance(stub_size, int) or isinstance(stub_size, bool) or stub_size < 0:
		raise ValueError('invalid stub size')
	items = list(sections)
	if len({name for name, _ in items}) != len(items): raise ValueError('duplicate section name')
	for name, size in items:
		if not isinstance(name, str) or not name or not isinstance(size, int) or isinstance(size, bool) or size <= 0:
			raise ValueError('invalid function section')
	items = sorted(((name, size) for name, size in items if stub_size < size <= BANK_SIZE),
		key=lambda item: (-item[1], item[0]))
	need = max(0, fixed_size - BANK_SIZE)
	remaining = [0] * (len(items) + 1)
	for i in range(len(items) - 1, -1, -1): remaining[i] = remaining[i + 1] + items[i][1] - stub_size
	for rom_size in AUTHENTIC_ROM_SIZES[1:]:
		capacity = rom_size // BANK_SIZE - 1
		# Each state carries occupied bytes per physical selectable bank and
		# chosen item indices. Equal bank occupancies are interchangeable.
		stack = [(0, need, (0,) * capacity, ())]
		visited = set()
		while stack:
			index, deficit, used, chosen = stack.pop()
			if deficit <= 0:
				placements = []
				cursor = [0] * capacity
				for item_index, bank in chosen:
					name, size = items[item_index]
					placements.append(Placement(name, bank + 1, 0xA000 + cursor[bank], size))
					cursor[bank] += size
				return BankPlan(rom_size, tuple(placements))
			if index == len(items) or remaining[index] < deficit: continue
			key = (index, deficit, tuple(sorted(used)))
			if key in visited: continue
			visited.add(key)
			stack.append((index + 1, deficit, used, chosen))
			size = items[index][1]
			seen = set()
			for bank, occupied in enumerate(used):
				if occupied in seen or occupied + size > BANK_SIZE: continue
				seen.add(occupied)
				next_used = list(used)
				next_used[bank] += size
				stack.append((index + 1, deficit - (size - stub_size), tuple(next_used), chosen + ((index, bank),)))
	raise ValueError('program cannot be placed in supported banked ROM sizes')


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
