#!/usr/bin/env python3
# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Conservatively follow cartridge control flow and report mirrored-RAM uses."""

from collections import deque
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile

def load_module(name, filename):
	spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
	module = importlib.util.module_from_spec(spec)
	assert spec and spec.loader
	spec.loader.exec_module(module)
	return module


ACCESS_REPORT = load_module("gamate_rom_mirror_access_report",
	"gamate-rom-mirror-access-report.py")
DISASSEMBLER = load_module("gamate_rom_disassembler", "gamate-rom-disassemble.py")
ABSOLUTE = ACCESS_REPORT.ABSOLUTE
RAM_END = ACCESS_REPORT.RAM_END
RAM_SIZE = ACCESS_REPORT.RAM_SIZE
access_kinds = ACCESS_REPORT.access_kinds
indexed_candidates = ACCESS_REPORT.indexed_candidates

BRANCHES = {"BPL", "BMI", "BVC", "BVS", "BCC", "BCS", "BNE", "BEQ"}
TERMINATORS = {"RTS", "RTI", "BRK"}
CACHE_VERSION = 15
SCRATCH_STATE_LIMIT = 240000


def cache_encode(value):
	if isinstance(value, set):
		return {"$set": [cache_encode(item) for item in sorted(value, key=repr)]}
	if isinstance(value, tuple):
		return {"$tuple": [cache_encode(item) for item in value]}
	if isinstance(value, dict):
		return {"$dict": [[cache_encode(key), cache_encode(item)]
			for key, item in value.items()]}
	if isinstance(value, list):
		return [cache_encode(item) for item in value]
	return value


def cache_decode(value):
	if isinstance(value, list):
		return [cache_decode(item) for item in value]
	if not isinstance(value, dict):
		return value
	if set(value) == {"$set"}:
		return {cache_decode(item) for item in value["$set"]}
	if set(value) == {"$tuple"}:
		return tuple(cache_decode(item) for item in value["$tuple"])
	if set(value) == {"$dict"}:
		return {cache_decode(key): cache_decode(item) for key, item in value["$dict"]}
	return {key: cache_decode(item) for key, item in value.items()}


def read_runtime_trace(path):
	"""Read a completed observation from gamate-mirror-trace, without ROM contents."""
	lines = path.read_text(encoding="utf-8").splitlines()
	if len(lines) < 6 or lines[0] != "GAMATE_ADDRESS_TRACE 1":
		raise ValueError("expected a version 1 address trace")
	if not lines[1].startswith("cartridge=") or not lines[2].startswith("bios="):
		raise ValueError("missing cartridge or BIOS label")
	cartridge, bios = lines[1][10:], lines[2][5:]
	if not cartridge or not bios or "/" in cartridge or "/" in bios or "\\" in cartridge or "\\" in bios:
		raise ValueError("cartridge and BIOS labels must be basenames")
	metadata = re.fullmatch(r"post-entry frames=(\d+) inputs=(none|[0-9A-Fa-fxX,:]+)", lines[3])
	if not metadata or not lines[4].startswith("selected CPU addresses:"):
		raise ValueError("missing frame, input, or selected-address metadata")
	range_text = lines[4].removeprefix("selected CPU addresses:").strip()
	tokens = range_text.split()
	if not tokens:
		raise ValueError("empty traced address selection")
	try:
		selection = ACCESS_REPORT.selected_addresses([ACCESS_REPORT.parse_address_range(token) for token in tokens])
	except argparse.ArgumentTypeError as exc:
		raise ValueError("invalid traced address selection") from exc
	end = re.fullmatch(r"unique=(\d+) omitted=(\d+)", lines[-1])
	if not end or int(end.group(1)) != len(lines) - 6:
		raise ValueError("trace is incomplete or has an inconsistent event count")
	events = []
	for line in lines[5:-1]:
		match = re.fullmatch(r"frame=(\d+) pc=\$([0-9A-F]{4}) address=\$([0-9A-F]{4}) "
			r"access=([RW]) dummy=([01]) count=(\d+)", line)
		if not match:
			raise ValueError("invalid trace event")
		frame, pc, address, kind, dummy, count = match.groups()
		frame, pc, address, count = int(frame), int(pc, 16), int(address, 16), int(count)
		if not 1 <= frame <= int(metadata.group(1)) or address not in selection or count < 1:
			raise ValueError("trace event lies outside its frame or address selection")
		events.append((frame, pc, address, kind, int(dummy), count))
	return {"title": cartridge.removesuffix(".bin"), "bios": bios, "frames": int(metadata.group(1)),
		"inputs": metadata.group(2), "selected": selection, "events": events,
		"omitted": int(end.group(2))}


def annotate_bios_data(path, destination, uses, reachable_code=None):
	"""Write a listing with conditional BIOS input uses, preserving every decoded line."""
	code_offsets = set()
	if uses and reachable_code is not None:
		banks, _ = load_banks(path)
		for code_bank, local in reachable_code:
			size, _ = DISASSEMBLER.instruction(banks[code_bank], local, 0x6000 + local)
			code_offsets.update(code_bank * 0x4000 + offset
				for offset in range(local, min(local + size, 0x4000)))
	grouped = {}
	for call_bank, call_pc, offset, role in uses:
		grouped.setdefault((call_bank, call_pc, role, offset in code_offsets), set()).add(offset)
	annotations = []
	for (bank, pc, role, overlap), offsets in sorted(grouped.items()):
		ordered = sorted(offsets)
		start = previous = ordered[0]
		for offset in ordered[1:] + [None]:
			if offset is not None and offset == previous + 1:
				previous = offset
				continue
			annotations.append((start, previous, bank, pc, role, overlap))
			start = previous = offset
	annotations.sort()
	destination.mkdir(parents=True, exist_ok=True)
	output = destination / path.name
	temporary = output.with_suffix(f".tmp-{os.getpid()}")
	pending = iter(annotations)
	current = next(pending, None)
	with path.open(encoding="utf-8") as source, temporary.open("w", encoding="utf-8", newline="\n") as target:
		target.write(source.readline())
		target.write("; BIOS input annotations are conditional data uses, not exclusive code/data boundaries.\n")
		for line in source:
			parts = re.split(r" {2,}", line.rstrip())
			if len(parts) >= 3 and re.fullmatch(r"[0-9A-F]{6}", parts[0]):
				start = int(parts[0], 16)
				end = start + len(parts[2].split()) - 1
				while current is not None and current[0] <= end:
					first, last, bank, pc, role, overlap = current
					if first < start:
						raise ValueError("BIOS input annotation does not map to a listing byte")
					overlap_label = "overlaps reached code" if overlap else "no reached code overlap; other code possible"
					service, label = ("$F015", role.removeprefix("F015 ")) if role.startswith("F015 ") else ("$F012", role)
					target.write(f"; BIOS INPUT: {service} {label}, ROM offsets ${first:06X}-${last:06X}; "
						f"possible call bank {bank} PC ${pc:04X}; {overlap_label}.\n")
					current = next(pending, None)
			target.write(line)
		if current is not None:
			raise ValueError("BIOS input annotation extends beyond the listing")
	os.replace(temporary, output)
	return len(annotations)
BIOS_SERVICE_SLOTS = {0xF000 + index * 3 for index in range(18)}
BIOS_POINTER_SLOTS = {0xF012, 0xF015, 0xF018, 0xF01B, 0xF01E, 0xF021}
BIOS_PRESERVES_POINTER_00_01 = {0xF033}
BIOS_PRESERVES_REGISTERS = {0xF033: {"X"}}
ZERO_PAGE = re.compile(r"\$([0-9A-F]{2})(?:,([XY]))?$")


def indirect_write_targets(operand, pointer_low, pointer_high, x_value, y_value):
	"""Return a finite target set for a known $00-$01 pointer, or None if unknown."""
	if pointer_low is None or pointer_high is None:
		return None
	base = pointer_low | pointer_high << 8
	indirect_y = re.fullmatch(r"\(\$([0-9A-F]{2})\),Y", operand)
	if indirect_y and int(indirect_y.group(1), 16) == 0:
		indices = (y_value,) if y_value is not None else range(256)
		return {(base + index) & 0xffff for index in indices}
	indirect_x = re.fullmatch(r"\(\$([0-9A-F]{2}),X\)", operand)
	if indirect_x and x_value is not None and ((int(indirect_x.group(1), 16) + x_value) & 0xff) == 0:
		return {base}
	return None


def check_abstract_path(path):
	"""Find a definite register/branch contradiction in one uninterrupted path.

	Unknown values and effects are widened, so a path without a contradiction is
	neither a proof of execution nor a complete feasibility check.
	"""
	registers = {"A": None, "X": None, "Y": None}
	z = carry = None
	for index, item in enumerate(path):
		bank, pc, *_, incoming, text = item
		if incoming == "JSR return":
			registers = dict.fromkeys(registers)
			z = carry = None
		match = re.fullmatch(r"([A-Z]{2,3})(?:\s+(.*))?", text)
		if not match:
			registers = dict.fromkeys(registers)
			z = carry = None
			continue
		mnemonic, operand = match.group(1), match.group(2) or ""
		immediate = int(operand[2:], 16) if re.fullmatch(r"#\$[0-9A-F]{2}", operand) else None
		if mnemonic in {"LDA", "LDX", "LDY"}:
			registers[mnemonic[-1]] = immediate
			z = immediate == 0 if immediate is not None else None
		elif mnemonic in {"TAX", "TAY", "TXA", "TYA"}:
			registers[mnemonic[-1]] = registers[mnemonic[1]]
			value = registers[mnemonic[-1]]
			z = value == 0 if value is not None else None
		elif mnemonic in {"INX", "INY", "DEX", "DEY"}:
			reg = mnemonic[-1]
			value = registers[reg]
			value = (value + (1 if mnemonic.startswith("IN") else -1)) & 0xff if value is not None else None
			registers[reg] = value
			z = value == 0 if value is not None else None
		elif mnemonic in {"CMP", "CPX", "CPY"}:
			value = registers[{"CMP": "A", "CPX": "X", "CPY": "Y"}[mnemonic]]
			z = value == immediate if value is not None and immediate is not None else None
			carry = value >= immediate if value is not None and immediate is not None else None
		elif mnemonic in {"BEQ", "BNE", "BCC", "BCS"} and index + 1 < len(path):
			condition = z if mnemonic in {"BEQ", "BNE"} else carry
			if condition is not None:
				taken = condition if mnemonic in {"BEQ", "BCS"} else not condition
				next_pc, next_edge = path[index + 1][1], path[index + 1][-2]
				# A zero-displacement branch has identical taken/fall-through destinations.
				if next_pc != ((pc + 2) & 0xffff) or int(operand.removeprefix("$"), 16) != next_pc:
					if (next_edge == "conditional branch" and not taken or
						next_edge == "fall-through" and taken):
						return bank, pc, f"{mnemonic} must be {'taken' if taken else 'not taken'}"
		elif mnemonic == "CLC":
			carry = False
		elif mnemonic == "SEC":
			carry = True
		elif mnemonic in {"STA", "STX", "STY", "JMP", "JSR", "RTS", "PHA", "PHP", "NOP", "TXS"} | BRANCHES:
			pass
		elif mnemonic in {"INC", "DEC", "BIT"}:
			z = None
		elif mnemonic == "TSX":
			registers["X"] = z = None
		else:
			# Covers arithmetic, shifts, stack pulls and any unmodeled opcode.
			registers = dict.fromkeys(registers)
			z = carry = None
	return None


def check_indirect_store_loop(pointer, count, target, state_limit=200000, initial_y_values=None):
	"""Explore arbitrary store bytes and selected initial Y values for a copy loop.

	Only the pointer bytes are modeled as mutable RAM. For a target, return a possible
	(iteration, pointer, Y), False if excluded, or None on state exhaustion. If target
	is None, return the complete set of possible target addresses instead.
	The caller must establish the loop structure and uninterrupted entry state.
	"""
	states = {(pointer, y) for y in (range(256) if initial_y_values is None else initial_y_values)}
	targets = set()
	for iteration in range(1, count + 1):
		next_states = set()
		for current, y in states:
			address = (current + y) & 0xffff
			if target is None:
				targets.add(address)
			elif address == target:
				return iteration, current, y
			next_y = (y + 1) & 0xff
			physical = (address & 0x3ff) if address < 0x2000 else None
			if physical == 0:
				next_states.update(((current & 0xff00) | value, next_y) for value in range(256))
			elif physical == 1:
				next_states.update(((current & 0x00ff) | value << 8, next_y) for value in range(256))
			else:
				next_states.add((current, next_y))
			if len(next_states) > state_limit:
				return None
		states = next_states
	return targets if target is None else False


def format_indirect_targets(addresses):
	"""Compact repeated byte-offset patterns without changing the selected set."""
	remaining = set(addresses)
	pages = {}
	for address in addresses:
		pages.setdefault(address >> 8, set()).add(address & 0xff)
	patterns = []
	for page in sorted(pages):
		if page - 1 in pages and pages[page - 1] == pages[page]:
			continue
		last = page
		while last + 1 in pages and pages[last + 1] == pages[page]:
			last += 1
		if last - page < 3:
			continue
		offsets = sorted(pages[page])
		offset_ranges = []
		first = previous = offsets[0]
		for offset in offsets[1:] + [None]:
			if offset is not None and offset == previous + 1:
				previous = offset
				continue
			offset_ranges.append(f"${first:02X}" if first == previous else f"${first:02X}-${previous:02X}")
			first = previous = offset
		patterns.append(f"pages ${page:02X}-${last:02X}: offsets {', '.join(offset_ranges)}")
		remaining.difference_update((current << 8) | offset
			for current in range(page, last + 1) for offset in offsets)
	parts = ([ACCESS_REPORT.format_ranges(remaining)] if remaining else []) + patterns
	return "; ".join(parts) if parts else "—"


def find_indirect_copy_loops(banks):
	"""Recognize a strict counted copy loop in either cartridge window."""
	loops = []
	for bank, code in banks.items():
		data = bytes(code)
		local = data.find(b"\xa2\x00")
		while local >= 0:
			for window in (0x6000, 0xa000):
				pc = window + local
				items = []
				for _ in range(8):
					if not window <= pc < window + 0x4000:
						break
					size, text = decode_at(banks, bank, pc)
					mnemonic, operand = parse_instruction(text)
					items.append((pc, mnemonic, operand or ""))
					pc += size
				if len(items) != 8:
					continue
				ops = [(m, o) for _, m, o in items]
				load_y = ZERO_PAGE.fullmatch(ops[1][1]) or ABSOLUTE.fullmatch(ops[1][1])
				load_a = ABSOLUTE.fullmatch(ops[2][1])
				compare = re.fullmatch(r"#\$([0-9A-F]{2})", ops[6][1])
				if (ops[0] != ("LDX", "#$00") or ops[1][0] != "LDY" or
					not (re.fullmatch(r"#\$[0-9A-F]{2}", ops[1][1]) or
						(load_y and not load_y.group(2))) or
					ops[2][0] != "LDA" or not load_a or load_a.group(2) != "X" or
					ops[3:6] != [("STA", "($00),Y"), ("INY", ""), ("INX", "")] or
					ops[6][0] != "CPX" or not compare or
					ops[7] != ("BNE", f"${items[2][0]:04X}")):
					continue
				count = int(compare.group(1), 16) or 256
				loops.append((bank, tuple(item[0] for item in items), count))
			local = data.find(b"\xa2\x00", local + 1)
	return loops


def load_banks(path):
	banks = {}
	data_offsets = {}
	for line in path.read_text(encoding="utf-8").splitlines():
		parts = re.split(r" {2,}", line.rstrip())
		if len(parts) < 3 or not re.fullmatch(r"[0-9A-F]{6}", parts[0]):
			continue
		offset = int(parts[0], 16)
		bank, local = divmod(offset, 0x4000)
		if bank not in banks:
			banks[bank] = bytearray([0xFF] * 0x4000)
		data = banks[bank]
		is_known_data = parts[-1].startswith(".byte") and "; undefined" not in parts[-1]
		for index, byte in enumerate(parts[2].split()):
			if re.fullmatch(r"[0-9A-F]{2}", byte) and local + index < len(data):
				data[local + index] = int(byte, 16)
				if is_known_data:
					data_offsets.setdefault(bank, set()).add(local + index)
	return banks, data_offsets


def parse_instruction(text):
	match = re.match(r"([A-Z]{2,3})\s*(.*)$", text)
	return match.groups() if match else (None, None)


def decode_at(banks, bank, pc):
	local = pc - (0x6000 if pc <= 0x9FFF else 0xA000)
	return DISASSEMBLER.instruction(banks[bank], local, pc)


def nested_pointer_table_candidates(banks, reachable_code, addresses, four_in_one=False):
	"""Find possible first reads from a recognized banked, nested ROM pointer table.

	This is positive structural evidence only: unknown calls, pointer writes, bank
	changes and entry paths are not excluded, and these results never replace an
	unknown indirect target with a supposedly complete set.
	"""
	if four_in_one or len(banks) < 4 or 0 not in banks:
		return []
	positions = sorted(local + 0x6000 for bank, local in reachable_code if bank == 0)
	position_set = set(positions)

	def sequence(start, count):
		items = []
		pc = start
		for _ in range(count):
			if pc not in position_set or not 0x6000 <= pc <= 0x9fff:
				return []
			size, text = decode_at(banks, 0, pc)
			mnemonic, operand = parse_instruction(text)
			items.append((pc, mnemonic, operand or ""))
			pc += max(size, 1)
		return items

	def read_rom(address, selected_bank):
		address &= 0xffff
		if 0x6000 <= address <= 0x9fff:
			bank, offset = 0, address - 0x6000
		elif 0xa000 <= address <= 0xdfff:
			bank, offset = selected_bank, address - 0xa000
		else:
			return None
		return banks[bank][offset] if bank in banks else None

	def word(address, selected_bank):
		lo, hi = read_rom(address, selected_bank), read_rom(address + 1, selected_bank)
		return None if lo is None or hi is None else lo | hi << 8

	initializers = []
	for pc in positions:
		prefix = sequence(pc, 3)
		if not prefix or prefix[0][1] != "LDX" or prefix[1][1] != "LDA" or prefix[2][1:] != ("STA", "$C000"):
			continue
		selector = prefix[0][2]
		if not ((ABSOLUTE.fullmatch(selector) or ZERO_PAGE.fullmatch(selector)) and "," not in selector):
			continue
		bank_table = ABSOLUTE.fullmatch(prefix[1][2])
		if not bank_table or bank_table.group(2) != "X":
			continue
		bank_base = int(bank_table.group(1), 16)
		if not 0x6000 <= bank_base <= 0x9f00:
			continue
		# Follow a short straight-line bank-selection prologue to the table lookup.
		for i in range(3, 12):
			prologue = sequence(pc, i + 13)
			if not prologue:
				break
			part = prologue[i:i + 13]
			if len(part) != 13 or part[0][1:] != ("LDA", selector) or part[1][1:] != ("ASL", "A") or part[2][1] != "TAX":
				continue
			first = ABSOLUTE.fullmatch(part[3][2]); second = ABSOLUTE.fullmatch(part[5][2])
			temp = ZERO_PAGE.fullmatch(part[4][2]); temp_hi = ZERO_PAGE.fullmatch(part[6][2])
			out = ZERO_PAGE.fullmatch(part[9][2]); out_hi = ZERO_PAGE.fullmatch(part[12][2])
			if not (part[3][1] == "LDA" and first and first.group(2) == "X" and
				part[4][1] == "STA" and temp and not temp.group(2) and
				part[5][1] == "LDA" and second and second.group(2) == "X" and
				part[6][1] == "STA" and temp_hi and not temp_hi.group(2) and
				part[7][1:] == ("LDY", "#$00") and part[8][1] == "LDA" and
				part[9][1] == "STA" and out and not out.group(2) and part[10][1] == "INY" and
				part[11][1] == "LDA" and part[12][1] == "STA" and out_hi and not out_hi.group(2)):
				continue
			table = int(first.group(1), 16); temporary = int(temp.group(1), 16); output = int(out.group(1), 16)
			if not (0x6000 <= table <= 0x9f00 and int(second.group(1), 16) == table + 1 and
				int(temp_hi.group(1), 16) == (temporary + 1) & 0xff and
				int(out_hi.group(1), 16) == (output + 1) & 0xff and
				{temporary, (temporary + 1) & 0xff}.isdisjoint({output, (output + 1) & 0xff}) and
				part[8][2] == part[11][2] == f"(${temporary:02X}),Y"):
				continue
			if any(item[1] in BRANCHES | {"JMP", "JSR", "RTS", "RTI", "BRK"} for item in prologue[3:i]):
				continue
			entry = pc - 1 if pc - 1 in position_set and parse_instruction(decode_at(banks, 0, pc - 1)[1])[0] == "SEI" else pc
			initializers.append((entry, pc, bank_base, table, output))
			break

	if not initializers:
		return []
	results = []
	selected_bitmap = bytearray(0x10000)
	for address in addresses:
		selected_bitmap[address] = 1
	window_prefix = [0]
	for selected in selected_bitmap + selected_bitmap:
		window_prefix.append(window_prefix[-1] + selected)
	for entry, initializer_pc, bank_base, table, output in initializers:
		operand = f"(${output:02X}),Y"
		for pc in positions:
			seq = sequence(pc, 8)
			if not seq or [item[1] for item in seq] != ["LDA", "PHA", "INY", "LDA", "STA", "PLA", "STA", "LDY"]:
				continue
			if not (seq[0][2] == seq[3][2] == operand and seq[4][2] == f"${(output + 1) & 0xff:02X}" and
				seq[6][2] == f"${output:02X}" and seq[7][2] == "#$00"):
				continue
			calls = []
			for before in positions:
				if not pc - 128 <= before < pc:
					continue
				_, text = decode_at(banks, 0, before)
				if parse_instruction(text) == ("JSR", f"${entry:04X}"):
					calls.append(before)
			if not calls:
				continue
			cursor = seq[-1][0] + 2
			consumer = None
			for _ in range(12):
				items = sequence(cursor, 1)
				if not items:
					break
				_, mnemonic, op = items[0]
				if mnemonic == "LDA" and op == operand:
					consumer = cursor
					break
				if mnemonic in BRANCHES | {"JSR", "JMP", "RTS", "RTI", "BRK", "LDY", "INY", "DEY", "TAY"}:
					break
				_, writes = access_kinds(mnemonic)
				if writes and (op.startswith("(") or op in {f"${output:02X}", f"${(output + 1) & 0xff:02X}"}):
					break
				cursor += max(1, decode_at(banks, 0, cursor)[0])
			if consumer is None:
				continue
			witnesses = {}
			for selector_value in range(256):
				bank_value = read_rom(bank_base + selector_value, 0)
				if bank_value is None:
					continue
				selected_bank = bank_value % len(banks)
				pointer = word(table + ((selector_value * 2) & 0xff), 0)
				if pointer is None:
					continue
				second_table = word(pointer, selected_bank)
				if second_table is None:
					continue
				for offset in range(0, 511, 2):
					base = word((second_table + offset) & 0xffff, selected_bank)
					if base is None or window_prefix[base + 256] == window_prefix[base]:
						continue
					for y in range(256):
						target = (base + y) & 0xffff
						if target not in addresses:
							continue
						candidate = (selector_value, selected_bank, pointer, second_table, offset, base, y)
						if target not in witnesses or (y, offset) < (witnesses[target][6], witnesses[target][4]):
							witnesses[target] = candidate
			if witnesses:
				results.append((initializer_pc, calls[-1], pc, consumer, witnesses))
	return results


def find_loop_initializer(banks, bank, target, register):
	"""Find a nearby immediate index initializer without intervening index writes."""
	for start in range(target - 8, target):
		if start < (0x6000 if target <= 0x9FFF else 0xA000):
			continue
		_, text = decode_at(banks, bank, start)
		match = re.fullmatch(rf"LD{register}\s+#\$([0-9A-F]{{2}})", text)
		if not match:
			continue
		cursor = start + 2
		valid = True
		while cursor < target:
			step_size, body_text = decode_at(banks, bank, cursor)
			mnemonic, _ = parse_instruction(body_text)
			if (mnemonic in {f"LD{register}", f"ST{register}", f"IN{register}", f"DE{register}",
					"TAX" if register == "X" else "TAY", "JSR", "JMP"} or
				body_text.startswith(".byte")):
				valid = False
				break
			cursor += max(1, step_size)
		if valid and cursor == target:
			return int(match.group(1), 16)
	return None


def simulate_straight_index_loop(banks, bank, target, increment_pc, register, initial, limit):
	"""Collect index values for straight-line counted loops with scratch-register restores."""
	indices = {}
	other_register = "Y" if register == "X" else "X"
	other_initial = find_loop_initializer(banks, bank, target, other_register)
	values = {register: initial, other_register: other_initial}
	scratch = {address: None for address in range(0x1B, 0x20)}
	iterations = 0
	while values[register] != limit:
		iterations += 1
		if iterations > 256 or values[register] is None:
			return None
		pc = target
		while pc <= increment_pc:
			size, text = decode_at(banks, bank, pc)
			mnemonic, operand = parse_instruction(text)
			if (mnemonic in BRANCHES or mnemonic in {"JMP", "JSR"} or text.startswith(".byte") or
				mnemonic is None):
				return None
			absolute = ABSOLUTE.fullmatch(operand)
			if absolute and absolute.group(2):
				index = absolute.group(2)
				reads, writes = access_kinds(mnemonic)
				for kind, enabled in (("read", reads), ("write", writes)):
					if enabled:
						indices.setdefault((pc, index), set()).add(values[index])
			if mnemonic in {"LDX", "LDY"}:
				register_name = mnemonic[-1]
				if operand.startswith("#$"):
					values[register_name] = int(operand[2:], 16)
				elif ZERO_PAGE.fullmatch(operand) and int(ZERO_PAGE.fullmatch(operand).group(1), 16) in scratch:
					values[register_name] = scratch[int(ZERO_PAGE.fullmatch(operand).group(1), 16)]
				else:
					values[register_name] = None
			elif mnemonic in {"INX", "DEX", "INY", "DEY"}:
				register_name = "X" if mnemonic.endswith("X") else "Y"
				value = values[register_name]
				values[register_name] = ((value + (1 if mnemonic.startswith("IN") else -1)) & 0xFF
					if value is not None else None)
			zero_page = ZERO_PAGE.fullmatch(operand)
			if zero_page:
				address = int(zero_page.group(1), 16)
				if address in scratch:
					if mnemonic == "STX":
						scratch[address] = values["X"]
					elif mnemonic == "STY":
						scratch[address] = values["Y"]
					elif mnemonic in {"INC", "DEC"}:
						value = scratch[address]
						scratch[address] = ((value + (1 if mnemonic == "INC" else -1)) & 0xFF
							if value is not None else None)
			pc += max(1, size)
		if pc != increment_pc + 1:
			return None
	return indices


def simulate_branching_counted_loop(banks, bank, target, branch_pc, register, initial, limit,
	preserves_call=None, scratch_after_call=None):
	"""Explore a finite counted loop with internal conditional branches and no calls."""
	other_register = "Y" if register == "X" else "X"
	other_initial = find_loop_initializer(banks, bank, target, other_register)
	initial_values = (initial, other_initial) if register == "X" else (other_initial, initial)
	pending = [(target, initial_values[0], initial_values[1], (None,) * 5, None, None, None)]
	seen = set()
	indices = {}
	while pending:
		pc, x_value, y_value, scratch, a_value, carry, zero = pending.pop()
		state = pc, x_value, y_value, scratch, a_value, carry, zero
		if state in seen:
			continue
		seen.add(state)
		if len(seen) > 512:
			return None
		if pc == branch_pc:
			counter = x_value if register == "X" else y_value
			if counter != limit:
				pending.append((target, x_value, y_value, scratch, a_value, carry, zero))
			continue
		size, text = decode_at(banks, bank, pc)
		mnemonic, operand = parse_instruction(text)
		if mnemonic is None or text.startswith(".byte"):
			return None
		if mnemonic not in {"CPX", "CPY", "CMP", "BEQ", "BNE"}:
			zero = None
		if mnemonic not in {"CLC", "SEC", "ASL", "LSR", "ROL", "ROR", "CMP", "CPX", "CPY", "ADC", "SBC", "BCS", "BCC"}:
			carry = None
		if mnemonic == "JSR":
			match = ABSOLUTE.fullmatch(operand)
			if not match or preserves_call is None or scratch_after_call is None:
				return None
			if not preserves_call(pc, text, "X"):
				x_value = None
			if not preserves_call(pc, text, "Y"):
				y_value = None
			scratch = scratch_after_call(pc, int(match.group(1), 16), scratch)
			pending.append(((pc + size) & 0xFFFF, x_value, y_value, scratch, None, None, None))
			continue
		absolute = ABSOLUTE.fullmatch(operand)
		if absolute and absolute.group(2):
			index = absolute.group(2)
			reads, writes = access_kinds(mnemonic)
			for kind, enabled in (("read", reads), ("write", writes)):
				if enabled:
					indices.setdefault((pc, index), set()).add(x_value if index == "X" else y_value)
		if mnemonic in {"LDX", "LDY"}:
			register_name = mnemonic[-1]
			if operand.startswith("#$"):
				value = int(operand[2:], 16)
			elif ZERO_PAGE.fullmatch(operand) and int(ZERO_PAGE.fullmatch(operand).group(1), 16) in range(0x1B, 0x20):
				value = scratch[int(ZERO_PAGE.fullmatch(operand).group(1), 16) - 0x1B]
			else:
				value = None
			if register_name == "X":
				x_value = value
			else:
				y_value = value
		elif mnemonic == "LDA":
			a_value = int(operand[2:], 16) if operand.startswith("#$") else None
		elif mnemonic == "TXA":
			a_value = x_value
		elif mnemonic == "TYA":
			a_value = y_value
		elif mnemonic in {"AND", "ORA", "EOR", "ADC", "SBC", "PLA"}:
			a_value = None
		elif mnemonic == "CLC":
			carry = False
		elif mnemonic == "SEC":
			carry = True
		elif mnemonic in {"LSR", "ASL", "ROL", "ROR"} and operand == "A":
			if a_value is None:
				carry = None
			else:
				carry = bool(a_value & (1 if mnemonic in {"LSR", "ROR"} else 0x80))
				if mnemonic == "LSR":
					a_value >>= 1
				elif mnemonic == "ASL":
					a_value = (a_value << 1) & 0xFF
		if mnemonic in {"CPX", "CPY"}:
			match = re.fullmatch(r"#\$([0-9A-F]{2})", operand)
			value = x_value if mnemonic == "CPX" else y_value
			if match:
				zero = value == int(match.group(1), 16) if value is not None else None
			else:
				zp = ZERO_PAGE.fullmatch(operand)
				compared = scratch[int(zp.group(1), 16) - 0x1B] if (
					zp and int(zp.group(1), 16) in range(0x1B, 0x20)) else None
				zero = value == compared if value is not None and compared is not None else None
		elif mnemonic == "CMP":
			match = re.fullmatch(r"#\$([0-9A-F]{2})", operand)
			zero = a_value == int(match.group(1), 16) if match and a_value is not None else None
		elif mnemonic in {"INX", "DEX", "INY", "DEY"}:
			register_name = "X" if mnemonic.endswith("X") else "Y"
			value = x_value if register_name == "X" else y_value
			value = ((value + (1 if mnemonic.startswith("IN") else -1)) & 0xFF
				if value is not None else None)
			if register_name == "X":
				x_value = value
			else:
				y_value = value
		zero_page = ZERO_PAGE.fullmatch(operand)
		if zero_page:
			address = int(zero_page.group(1), 16)
			if 0x1B <= address <= 0x1F:
				scratch_values = list(scratch)
				if mnemonic == "STX":
					scratch_values[address - 0x1B] = x_value
				elif mnemonic == "STY":
					scratch_values[address - 0x1B] = y_value
				elif mnemonic in {"INC", "DEC"}:
					value = scratch_values[address - 0x1B]
					scratch_values[address - 0x1B] = ((value + (1 if mnemonic == "INC" else -1)) & 0xFF
						if value is not None else None)
				scratch = tuple(scratch_values)
		if mnemonic in BRANCHES:
			match = re.fullmatch(r"\$([0-9A-F]{4})", operand)
			if not match:
				return None
			branch_target = int(match.group(1), 16)
			fallthrough = (pc + size) & 0xFFFF
			take_branch = (carry if mnemonic == "BCS" else not carry
				if mnemonic in {"BCS", "BCC"} and carry is not None else None)
			if mnemonic in {"BEQ", "BNE"} and zero is not None:
				zero_taken = zero if mnemonic == "BEQ" else not zero
				if zero_taken:
					take_branch = True
				else:
					take_branch = False
			if take_branch is not False and target <= branch_target < branch_pc:
				pending.append((branch_target, x_value, y_value, scratch, a_value, carry, zero))
			if take_branch is not True and target <= fallthrough <= branch_pc:
				pending.append((fallthrough, x_value, y_value, scratch, a_value, carry, zero))
			continue
		if mnemonic == "JMP":
			match = ABSOLUTE.fullmatch(operand)
			jump_target = int(match.group(1), 16) if match else None
			if jump_target is None:
				return None
			if target <= jump_target < branch_pc:
				pending.append((jump_target, x_value, y_value, scratch, a_value, carry, zero))
			continue
		pending.append(((pc + size) & 0xFFFF, x_value, y_value, scratch, a_value, carry, zero))
	return indices


def infer_accumulator_range_before_store(banks, bank, store_pc, reachable_positions, control_targets):
	"""Bound A at a store from nearby reachable loads and simple bit shifts/masks."""
	# An edge entering the store bypasses every preceding load in this analysis.
	if store_pc in control_targets:
		return None
	ranges = []
	for start_pc in range(max(0x6000, store_pc - 16), store_pc):
		start_local = start_pc - (0x6000 if start_pc <= 0x9FFF else 0xA000)
		if (bank, start_local) not in reachable_positions:
			continue
		_, start_text = decode_at(banks, bank, start_pc)
		mnemonic, operand = parse_instruction(start_text)
		if mnemonic != "LDA":
			continue
		value_range = ((int(operand[2:], 16), int(operand[2:], 16)) if operand.startswith("#$")
			else (0, 0xFF))
		cursor = start_pc
		valid = True
		while cursor < store_pc:
			if cursor != start_pc and cursor in control_targets:
				valid = False
				break
			size, text = decode_at(banks, bank, cursor)
			current, current_operand = parse_instruction(text)
			if current in BRANCHES or current in {"JMP", "JSR"} or text.startswith(".byte"):
				valid = False
				break
			if current == "LDA":
				value_range = ((int(current_operand[2:], 16), int(current_operand[2:], 16))
					if current_operand.startswith("#$") else (0, 0xFF))
			elif current in {"LSR", "ASL"} and current_operand == "A":
				if current == "LSR":
					value_range = (value_range[0] >> 1, value_range[1] >> 1)
				else:
					value_range = ((0, 0xFF) if value_range[1] >= 0x80 else
						(value_range[0] << 1, value_range[1] << 1))
			elif current == "AND" and current_operand.startswith("#$"):
				value_range = (0, min(value_range[1], int(current_operand[2:], 16)))
			elif current in {"ORA", "EOR", "ADC", "SBC", "PLA", "TXA", "TYA"} or (
				current in {"ROL", "ROR"} and current_operand == "A"):
				value_range = (0, 0xFF)
			cursor += max(1, size)
		if valid and cursor == store_pc:
			ranges.append(value_range)
	return (min(item[0] for item in ranges), max(item[1] for item in ranges)) if ranges else None


class ScratchStateLimit(Exception):
	pass


def scan_game(path, track_scratch=True, addresses=ACCESS_REPORT.DEFAULT_ADDRESSES, explain_site=None,
		mapper_loop_exclusions=None):
	banks, data_offsets = load_banks(path)
	bank_count = max(banks, default=-1) + 1
	is_four_in_one = "4-in-1" in path.name.casefold()
	copy_loops = find_indirect_copy_loops(banks) if mapper_loop_exclusions is None and (is_four_in_one or bank_count >= 4) else []
	loop_positions = {(bank, pc) for bank, pcs, _ in copy_loops for pc in pcs[1:]}
	incoming_loop_edges = {}
	result = {
		"title": path.read_text(encoding="utf-8").splitlines()[0][2:].removesuffix(".bin"),
		"instructions": 0, "direct_read": set(), "direct_write": set(),
		"indexed_read": set(), "indexed_write": set(),
		"direct_read_sites": set(), "direct_write_sites": set(),
		"direct_read_refs": [], "direct_write_refs": [],
		"indexed_read_sites": set(), "indexed_write_sites": set(),
		"indirect_read_sites": set(), "indirect_write_sites": set(),
		"indirect_targets": {},
		"indirect_pointer_states": {},
		"indirect_jumps": set(), "bank_forks": set(),
		"bios_calls": {}, "bios_ram_pointer_reads": [], "bios_pointer_args": [],
		"f012_descriptors": [], "bios_data_uses": set(), "reachable_code": set(),
		"indexed_index_values": {}, "bounded_index_loops": [],
		"indexed_details": [], "indexed_bounds": [], "reachable_call_sites": {},
		"scratch_widened": not track_scratch,
	}

	def map_target(address, lower_bank, upper_bank, preferred=None):
		if 0x6000 <= address <= 0x9FFF:
			window = 0x6000
		elif 0xA000 <= address <= 0xDFFF:
			window = 0xA000
		else:
			return []
		if not is_four_in_one and bank_count <= 2:
			mapped_banks = (((address - 0x6000) // 0x4000) % bank_count,)
		elif window == 0x6000 and not is_four_in_one:
			mapped_banks = (0,)
		else:
			selected = lower_bank if window == 0x6000 else upper_bank
			if preferred is not None:
				selected = preferred
			mapped_banks = (selected,) if selected is not None else range(bank_count)
		states = []
		for mapped_bank in mapped_banks:
			if mapped_bank not in banks:
				continue
			next_lower, next_upper = lower_bank, upper_bank
			if is_four_in_one and window == 0x6000:
				next_lower = mapped_bank
			elif (is_four_in_one or bank_count >= 4) and window == 0xA000:
				next_upper = mapped_bank
			states.append((mapped_bank, address, next_lower, next_upper))
		return states

	preserve_cache = {}
	preserve_positions = {}
	function_returns_cache = {}
	def function_preserves(start_bank, start_pc, register, active=frozenset()):
		key = start_bank, start_pc, register
		if key in preserve_cache:
			return preserve_cache[key]
		if key in active:
			return False
		pending = [(start_bank, start_pc, "X", "Y", "unknown", ())]
		seen = set()
		returns = 0
		preserves = True
		while pending:
			current_bank, current_pc, x_origin, y_origin, a_origin, stack = pending.pop()
			state = current_bank, current_pc, x_origin, y_origin, a_origin, stack
			if state in seen:
				continue
			seen.add(state)
			if len(seen) > 4096 or not (0x6000 <= current_pc <= 0x9FFF or
				0xA000 <= current_pc <= 0xDFFF):
				preserve_cache[key] = False
				return False
			local_pc = current_pc - (0x6000 if current_pc <= 0x9FFF else 0xA000)
			step_size, decoded = DISASSEMBLER.instruction(banks[current_bank], local_pc, current_pc)
			mnemonic, operand = parse_instruction(decoded)
			if mnemonic is None or decoded.startswith(".byte"):
				preserve_cache[key] = False
				return False
			if mnemonic == "TXA":
				a_origin = x_origin
			elif mnemonic == "TYA":
				a_origin = y_origin
			elif mnemonic in {"LDA", "PLA", "ADC", "SBC", "AND", "ORA", "EOR"} or (
				mnemonic in {"ASL", "LSR", "ROL", "ROR"} and operand == "A"):
				a_origin = "unknown"
			elif mnemonic in {"INX", "DEX", "TSX", "PLX"}:
				x_origin = "changed"
			elif mnemonic in {"INY", "DEY", "PLY"}:
				y_origin = "changed"
			elif mnemonic == "TAX":
				x_origin = a_origin
			elif mnemonic == "TAY":
				y_origin = a_origin
			elif mnemonic == "LDX":
				x_origin = "changed"
			elif mnemonic == "LDY":
				y_origin = "changed"
			if mnemonic == "PHA":
				stack = stack + (a_origin,)
			elif mnemonic == "PHP":
				stack = stack + ("other",)
			elif mnemonic in {"PLA", "PLP"}:
				if not stack:
					preserve_cache[key] = False
					return False
				a_origin = stack[-1] if mnemonic == "PLA" else "other"
				stack = stack[:-1]
			if mnemonic in TERMINATORS:
				if mnemonic != "RTS" or stack:
					preserve_cache[key] = False
					function_returns_cache[key] = False
					return False
				returns += 1
				if (x_origin if register == "X" else y_origin) != register:
					preserves = False
				continue
			if mnemonic in {"STA", "STX", "STY"} and ABSOLUTE.fullmatch(operand):
				base = int(ABSOLUTE.fullmatch(operand).group(1), 16)
				changes_current_window = (
					is_four_in_one and 0x8000 <= base <= 0xBFFF and current_pc <= 0x9FFF) or (
					(bank_count >= 4 or is_four_in_one) and 0xC000 <= base <= 0xFFFF and
					0xA000 <= current_pc <= 0xDFFF)
				if changes_current_window:
					preserve_cache[key] = False
					return False
			if mnemonic in {"STA", "STX", "STY"} and operand.startswith("("):
				may_remap_current_window = (
					is_four_in_one and current_pc <= 0x9FFF) or (
					(bank_count >= 4 or is_four_in_one) and 0xA000 <= current_pc <= 0xDFFF)
				if may_remap_current_window:
					preserve_cache[key] = False
					return False
			if mnemonic == "JMP" and ABSOLUTE.fullmatch(operand):
				target_pc = int(ABSOLUTE.fullmatch(operand).group(1), 16)
				preferred = current_bank if (current_pc <= 0x9FFF) == (target_pc <= 0x9FFF) else None
				pending.extend((mapped[0], target_pc, x_origin, y_origin, a_origin, stack) for mapped in
					map_target(target_pc, 0, 0, preferred))
				continue
			if mnemonic == "JMP":
				preserve_cache[key] = False
				return False
			if mnemonic == "JSR" and ABSOLUTE.fullmatch(operand):
				target_pc = int(ABSOLUTE.fullmatch(operand).group(1), 16)
				callee_banks = []
				if register in BIOS_PRESERVES_REGISTERS.get(target_pc, set()):
					if "X" not in BIOS_PRESERVES_REGISTERS.get(target_pc, set()):
						x_origin = "changed"
					if "Y" not in BIOS_PRESERVES_REGISTERS.get(target_pc, set()):
						y_origin = "changed"
				elif target_pc in BIOS_SERVICE_SLOTS:
					preserve_cache[key] = False
					return False
				else:
					preferred = current_bank if (current_pc <= 0x9FFF) == (target_pc <= 0x9FFF) else None
					callee_banks = map_target(target_pc, 0, 0, preferred)
					if not callee_banks:
						preserve_cache[key] = False
						function_returns_cache[key] = False
						return False
					callee_x_preserves = all(function_preserves(mapped[0], target_pc, "X",
						active | {key}) for mapped in callee_banks)
					callee_y_preserves = all(function_preserves(mapped[0], target_pc, "Y",
						active | {key}) for mapped in callee_banks)
					if any(not function_returns_cache.get((mapped[0], target_pc, register), False)
						for mapped in callee_banks):
						preserve_cache[key] = False
						function_returns_cache[key] = False
						return False
					if not callee_x_preserves:
						x_origin = "changed"
					if not callee_y_preserves:
						y_origin = "changed"
				for mapped in callee_banks:
					seen.update(preserve_positions.get((mapped[0], target_pc, register), set()))
				pending.append((current_bank, (current_pc + step_size) & 0xFFFF,
					x_origin, y_origin, "unknown", stack))
				continue
			if mnemonic == "JSR":
				preserve_cache[key] = False
				return False
			if mnemonic in BRANCHES:
				target_pc = int(operand[1:], 16) if operand.startswith("$") else None
				if target_pc is None:
					preserve_cache[key] = False
					return False
				preferred = current_bank if (current_pc <= 0x9FFF) == (target_pc <= 0x9FFF) else None
				pending.extend((mapped[0], target_pc, x_origin, y_origin, a_origin, stack) for mapped in
					map_target(target_pc, 0, 0, preferred))
			pending.append((current_bank, (current_pc + step_size) & 0xFFFF,
				x_origin, y_origin, a_origin, stack))
		function_returns_cache[key] = returns > 0
		preserve_cache[key] = returns > 0 and preserves
		preserve_positions[key] = {(item[0], item[1]) for item in seen}
		return preserve_cache[key]

	def call_preserves_register(current_bank, current_pc, text, register):
		mnemonic, operand = parse_instruction(text)
		if mnemonic != "JSR" or not ABSOLUTE.fullmatch(operand):
			return False
		target_pc = int(ABSOLUTE.fullmatch(operand).group(1), 16)
		if register in BIOS_PRESERVES_REGISTERS.get(target_pc, set()):
			return True
		if target_pc in BIOS_SERVICE_SLOTS:
			return False
		preferred = current_bank if (current_pc <= 0x9FFF) == (target_pc <= 0x9FFF) else None
		mapped = map_target(target_pc, 0, 0, preferred)
		return bool(mapped) and all(function_preserves(item[0], target_pc, register)
			for item in mapped)

	def scratch_values_after_call(current_bank, current_pc, target_pc, lower_bank, upper_bank,
		scratch_values):
		if target_pc in BIOS_SERVICE_SLOTS:
			return (None,) * 5
		preferred = current_bank if (current_pc <= 0x9FFF) == (target_pc <= 0x9FFF) else None
		mapped = map_target(target_pc, lower_bank, upper_bank, preferred)
		if not mapped:
			return (None,) * 5
		result_values = list(scratch_values)
		for mapped_bank, _, _, _ in mapped:
			for register in ("X", "Y"):
				function_preserves(mapped_bank, target_pc, register)
				key = mapped_bank, target_pc, register
				if not function_returns_cache.get(key, False):
					return (None,) * 5
				positions = preserve_positions.get(key, set())
				for site_bank, site_pc in positions:
					_, text = decode_at(banks, site_bank, site_pc)
					mnemonic, operand = parse_instruction(text)
					reads, writes = access_kinds(mnemonic)
					if not writes:
						continue
					if operand.startswith("("):
						return (None,) * 5
					zero_page = ZERO_PAGE.fullmatch(operand)
					absolute = ABSOLUTE.fullmatch(operand)
					if zero_page and not zero_page.group(2):
						address = int(zero_page.group(1), 16)
					elif absolute and not absolute.group(2):
						address = int(absolute.group(1), 16)
					else:
						continue
					if 0x1B <= address <= 0x1F:
						result_values[address - 0x1B] = None
		return tuple(result_values)

	queue = deque()
	queued = set()
	parents = {}
	for address in (0x6020, 0x6023, 0x6026):
		state = (0, address, 0, 0, None, None, None, None, None, (None,) * 5)
		queue.append(state)
		queued.add(state)
		parents[state] = (None, "header stub seed")

	def enqueue(targets, source, edge):
		for state in targets:
			position = state[:2]
			if position in loop_positions:
				incoming_loop_edges.setdefault(position, set()).add((source[0], source[1], edge))
			if state not in visited and state not in queued:
				parents[state] = (source, edge)
				queued.add(state)
				queue.append(state)

	visited = set()
	explanation_state = None
	while queue:
		(bank, pc, lower_bank, upper_bank, accumulator, x_value, y_value,
		 pointer_low, pointer_high, scratch_values) = queue.popleft()
		state = (bank, pc, lower_bank, upper_bank, accumulator, x_value, y_value,
			pointer_low, pointer_high, scratch_values)
		queued.discard(state)
		if state in visited:
			continue
		visited.add(state)
		if explain_site == (bank, pc) and explanation_state is None:
			explanation_state = state
		if len(visited) > SCRATCH_STATE_LIMIT and track_scratch:
			raise ScratchStateLimit
		if not (0x6000 <= pc <= 0x9FFF or 0xA000 <= pc <= 0xDFFF):
			continue
		local = pc - (0x6000 if pc <= 0x9FFF else 0xA000)
		if local in data_offsets.get(bank, set()):
			continue
		# Bank zero contains the cartridge header and three aligned JMP stubs.
		# Do not accept paths into header bytes or into another stub's operands.
		if bank == 0 and (local < 0x20 or
			(0x20 <= local <= 0x28 and local not in (0x20, 0x23, 0x26))):
			continue
		code = banks[bank]
		result["reachable_code"].add((bank, local))
		size, text = DISASSEMBLER.instruction(code, local, pc)
		match = re.match(r"([A-Z]{2,3})\s*(.*)$", text)
		if not match or text.startswith(".byte"):
			continue
		mnemonic, operand = match.groups()
		operand = operand.strip()
		result["instructions"] += 1
		reads, writes = access_kinds(mnemonic)
		absolute = ABSOLUTE.fullmatch(operand)
		if reads or writes:
			if operand.startswith("("):
				site = (bank, bank * 0x4000 + local, pc, code[local])
				if reads:
					result["indirect_read_sites"].add(site)
				if writes:
					result["indirect_write_sites"].add(site)
				# Track a target only when both pointer bytes and Y are known. A
				# separate unknown entry prevents a partially resolved site being
				# mistaken for a complete list of its targets.
				match_indirect = re.fullmatch(r"\(\$00\),Y", operand)
				pointer = (pointer_low | pointer_high << 8) if (
					match_indirect and pointer_low is not None and pointer_high is not None) else None
				result["indirect_pointer_states"].setdefault(site, set()).add((pointer, y_value))
			elif absolute or ZERO_PAGE.fullmatch(operand):
				access_address = absolute or ZERO_PAGE.fullmatch(operand)
				base = int(access_address.group(1), 16)
				index = access_address.group(2)
				if index:
					index_value = x_value if index == "X" else y_value
					for kind, enabled in (("read", reads), ("write", writes)):
						if enabled:
							result[f"indexed_{kind}_sites"].add(
								(bank, bank * 0x4000 + local, pc, code[local]))
							key = (kind, bank, bank * 0x4000 + local, pc, code[local],
								text, base, index)
							result["indexed_index_values"].setdefault(key, set()).add(index_value)
				elif base in addresses:
					for kind, enabled in (("read", reads), ("write", writes)):
						if enabled:
							result[f"direct_{kind}"].add(base)
							result[f"direct_{kind}_sites"].add(
								(bank, bank * 0x4000 + local, pc, code[local]))
							result[f"direct_{kind}_refs"].append(
								(bank, bank * 0x4000 + local, pc, code[local], text, base,
								 parents.get(state)))

		if mnemonic in TERMINATORS:
			continue
		# Track only constants that can flow directly into mapper-register stores.
		next_a, next_x, next_y = accumulator, x_value, y_value
		if mnemonic == "LDA":
			next_a = int(operand[2:], 16) if operand.startswith("#$") else None
		elif mnemonic == "LDX":
			next_x = int(operand[2:], 16) if operand.startswith("#$") else None
		elif mnemonic == "LDY":
			next_y = int(operand[2:], 16) if operand.startswith("#$") else None
		elif mnemonic == "TAX":
			next_x = accumulator
		elif mnemonic == "TAY":
			next_y = accumulator
		elif mnemonic == "TXA":
			next_a = x_value
		elif mnemonic == "TYA":
			next_a = y_value
		zero_page = ZERO_PAGE.fullmatch(operand)
		if zero_page or (absolute and not absolute.group(2)):
			base = int(zero_page.group(1), 16) if zero_page else int(absolute.group(1), 16)
			if 0x1B <= base <= 0x1F:
				stored_value = scratch_values[base - 0x1B]
				if mnemonic == "LDA":
					next_a = stored_value
				elif mnemonic == "LDX":
					next_x = stored_value
				elif mnemonic == "LDY":
					next_y = stored_value
		if mnemonic in {"PLA", "ADC", "SBC", "AND", "ORA", "EOR"} or (
			mnemonic in {"ASL", "LSR", "ROL", "ROR"} and operand == "A"):
			next_a = None
		if mnemonic in {"INX", "DEX"}:
			# Keep general path states finite; bounded-loop simulation handles exact counters.
			next_x = None
		elif mnemonic == "TSX":
			next_x = None
		if mnemonic in {"INY", "DEY"}:
			next_y = None
		next_pointer_low, next_pointer_high = pointer_low, pointer_high
		next_scratch = list(scratch_values)
		# Account for RAM mirrors when deciding whether the store can alter
		# the pointer used by subsequent iterations.
		if writes and operand.startswith("("):
			possible = indirect_write_targets(operand, pointer_low, pointer_high, x_value, y_value)
			if possible is None or any(address < 0x2000 and (address & 0x3ff) == 0 for address in possible):
				next_pointer_low = None
			if possible is None or any(address < 0x2000 and (address & 0x3ff) == 1 for address in possible):
				next_pointer_high = None
		if writes and absolute and absolute.group(2):
			base = int(absolute.group(1), 16)
			index = x_value if absolute.group(2) == "X" else y_value
			possible = ({(base + index) & 0xFFFF} if index is not None else
				{(base + offset) & 0xFFFF for offset in range(256)})
			if any(address < 0x2000 and (address & 0x3ff) == 0 for address in possible):
				next_pointer_low = None
			if any(address < 0x2000 and (address & 0x3ff) == 1 for address in possible):
				next_pointer_high = None
		if writes and (zero_page or (absolute and not absolute.group(2))):
			zp = int(zero_page.group(1), 16) if zero_page else int(absolute.group(1), 16)
			physical = (zp & 0x3ff) if zp < 0x2000 else None
			if zero_page and zero_page.group(2):
				next_pointer_low = next_pointer_high = None
			elif physical == 0:
				next_pointer_low = next_a if mnemonic == "STA" else None
			elif physical == 1:
				next_pointer_high = next_a if mnemonic == "STA" else None
			elif track_scratch and 0x1B <= zp <= 0x1F:
				next_scratch[zp - 0x1B] = (next_a if mnemonic == "STA" else
					x_value if mnemonic == "STX" else y_value if mnemonic == "STY" else None)
		if mnemonic in {"INC", "DEC"} and zero_page:
			zp = int(zero_page.group(1), 16)
			if track_scratch and 0x1B <= zp <= 0x1F:
				value = scratch_values[zp - 0x1B]
				next_scratch[zp - 0x1B] = ((value + (1 if mnemonic == "INC" else -1)) & 0xFF
					if value is not None else None)

		if mnemonic == "JMP" and operand.startswith("("):
			result["indirect_jumps"].add((bank, bank * 0x4000 + local, pc, code[local]))
			continue
		if mnemonic == "JMP" and absolute:
			target = int(absolute.group(1), 16)
			preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high,
				tuple(next_scratch)) for mapped in
				map_target(target, lower_bank, upper_bank, preferred)], state, "JMP target")
			continue
		if mnemonic == "JSR" and absolute:
			target = int(absolute.group(1), 16)
			target_preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			call_mapped = map_target(target, lower_bank, upper_bank, target_preferred)
			for mapped in call_mapped:
				result["reachable_call_sites"].setdefault((mapped[0], target), set()).add((bank, pc))
			if target in BIOS_SERVICE_SLOTS:
				result["bios_calls"].setdefault(target, set()).add(
					(bank, bank * 0x4000 + local, pc))
				if target in BIOS_POINTER_SLOTS and pointer_low is not None and pointer_high is not None:
					pointer = pointer_low | (pointer_high << 8)
					result["bios_pointer_args"].append(
						(target, pointer, bank, bank * 0x4000 + local, pc))
					if target == 0xF012:
						for mapped in map_target(pointer, lower_bank, upper_bank):
							source_bank, _, _, _ = mapped
							page = pointer & 0xFF00
							width = banks[source_bank][pointer - (0x6000 if pointer <= 0x9FFF else 0xA000)]
							selector_count = width if width else 256
							descriptor_offsets = {0}
							descriptor_offsets.update((1 + index) & 0xFF
								for index in range(selector_count))
							result["f012_descriptors"].append(
								(bank, pc, source_bank, pointer, width, mapped[2], mapped[3]))
					elif target == 0xF015:
						# The first plane always reads its source at least once, even
						# when a zero dimension encodes a 256-iteration loop. Do not
						# infer the remaining extent without the caller's dimensions.
						for mapped in map_target(pointer, lower_bank, upper_bank):
							mapped_bank = mapped[0]
							base = 0x6000 if pointer <= 0x9fff else 0xa000
							result["bios_data_uses"].add((bank, pc,
								mapped_bank * 0x4000 + pointer - base, "F015 first-plane source start"))
					if pointer in addresses:
						result["bios_ram_pointer_reads"].append(
							(target, pointer, bank, bank * 0x4000 + local, pc))
			target_preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high,
				tuple(next_scratch)) for mapped in
				map_target(target, lower_bank, upper_bank, target_preferred)], state, "JSR target")
			# JSR returns to the instruction after the call.
		elif mnemonic in BRANCHES:
			target = int(operand[1:], 16) if operand.startswith("$") else None
			if target is not None:
				target_preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
				enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high,
					tuple(next_scratch)) for mapped in
					map_target(target, lower_bank, upper_bank, target_preferred)], state, "conditional branch")

		next_pc = (pc + size) & 0xFFFF
		fallthrough_preferred = bank if (pc <= 0x9FFF) == (next_pc <= 0x9FFF) else None
		# Writes that may select a cartridge bank invalidate the current mapping for
		# following instructions. Explore every physical bank in that window.
		bank_targets = set()
		if writes and absolute:
			base = int(absolute.group(1), 16)
			index = absolute.group(2)
			index_value = x_value if index == "X" else y_value if index == "Y" else None
			bank_targets = ({(base + index_value) & 0xFFFF} if index_value is not None else
				{(base + offset) & 0xFFFF for offset in range(256)} if index else {base})
		bank_select_lower = bool(is_four_in_one and writes and 0x8000 in bank_targets)
		bank_select_upper = bool((is_four_in_one or bank_count >= 4) and
			writes and 0xC000 in bank_targets)
		if writes and operand.startswith("("):
			indirect_targets = indirect_write_targets(operand, pointer_low, pointer_high, x_value, y_value)
			bank_select_lower |= is_four_in_one and (indirect_targets is None or 0x8000 in indirect_targets)
			bank_select_upper |= ((is_four_in_one or bank_count >= 4) and
				(indirect_targets is None or 0xC000 in indirect_targets))
			if mapper_loop_exclusions and (bank, pc) in mapper_loop_exclusions:
				bank_select_lower = bank_select_upper = False
		if bank_select_lower or bank_select_upper:
			register_value = (next_a if mnemonic == "STA" else
				next_x if mnemonic == "STX" else next_y if mnemonic == "STY" else None)
			selected = None if register_value is None else register_value % bank_count
			if bank_select_lower:
				lower_bank = selected
			if bank_select_upper:
				upper_bank = selected
			result["bank_forks"].add((bank, bank * 0x4000 + local, pc, code[local]))
			fallthrough_preferred = None
		mapped_next = map_target(next_pc, lower_bank, upper_bank, fallthrough_preferred)
		if mnemonic == "JSR":
			next_a = next_x = next_y = None
			if track_scratch:
				next_scratch = list(scratch_values_after_call(
					bank, pc, int(absolute.group(1), 16) if absolute else 0xFFFF,
					lower_bank, upper_bank, tuple(next_scratch)))
			else:
				next_scratch = [None] * 5
			if not absolute or int(absolute.group(1), 16) not in BIOS_PRESERVES_POINTER_00_01:
				next_pointer_low = next_pointer_high = None
		enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high,
			tuple(next_scratch))
			for mapped in mapped_next], state,
			"bank-select write" if (bank_select_lower or bank_select_upper) else
			"JSR return" if mnemonic == "JSR" else "fall-through")

	if mapper_loop_exclusions is None:
		certified = []
		certified_targets = {}
		for loop_bank, pcs, count in copy_loops:
			entries = [state for state in visited if state[:2] == (loop_bank, pcs[0])]
			if not entries or any(state[7] is None or state[8] is None for state in entries):
				continue
			expected = {pcs[i]: {(loop_bank, pcs[i - 1], "fall-through")}
				for i in range(1, len(pcs))}
			expected[pcs[2]].add((loop_bank, pcs[7], "conditional branch"))
			# The first pass may fork back into the same bank at the store.
			expected[pcs[4]].add((loop_bank, pcs[3], "bank-select write"))
			if any(incoming_loop_edges.get((loop_bank, pc), set()) - edges
				for pc, edges in expected.items()):
				continue
			pointers = {state[7] | state[8] << 8 for state in entries}
			mapper_targets = (0x8000, 0xc000) if is_four_in_one else (0xc000,)
			loop_targets = [check_indirect_store_loop(pointer, count, None) for pointer in pointers]
			if all(targets is not None and not any(target in targets for target in mapper_targets)
				for targets in loop_targets):
				certified.append((loop_bank, pcs[0], pcs[3], count, tuple(sorted(pointers))))
				certified_targets[(loop_bank, pcs[3])] = set().union(*loop_targets)
		if certified:
			excluded = {(bank, store) for bank, _, store, _, _ in certified}
			# Do not retain the first graph while the refined walk allocates another.
			visited.clear()
			parents.clear()
			queued.clear()
			incoming_loop_edges.clear()
			result.clear()
			banks.clear()
			refined = scan_game(path, track_scratch=track_scratch, addresses=addresses,
				explain_site=explain_site, mapper_loop_exclusions=excluded)
			refined["proven_mapper_loops"] = certified
			for site in refined["indirect_targets"]:
				position = (site[0], site[2])
				if position in certified_targets:
					refined["indirect_targets"][site] = certified_targets[position]
			return refined
	result["proven_mapper_loops"] = []
	descriptor_results = []
	loop_ranges = {}
	helper_contexts = []
	table_index_addresses = set()
	for visited_bank, branch_pc, *_ in visited:
		if not (0x6000 <= branch_pc <= 0x9FFF or 0xA000 <= branch_pc <= 0xDFFF):
			continue
		_, branch_text = decode_at(banks, visited_bank, branch_pc)
		branch_match = re.fullmatch(r"BPL\s+\$([0-9A-F]{4})", branch_text)
		if (not branch_match or parse_instruction(
			decode_at(banks, visited_bank, branch_pc - 1)[1])[0] != "DEX"):
			continue
		target = int(branch_match.group(1), 16)
		initializer_pc = target - 3
		_, initializer_text = decode_at(banks, visited_bank, initializer_pc)
		initializer_mnemonic, initializer_operand = parse_instruction(initializer_text)
		initializer_absolute = ABSOLUTE.fullmatch(initializer_operand or "")
		if (initializer_mnemonic != "LDX" or not initializer_absolute or
			initializer_absolute.group(2) != "Y"):
			continue
		_, index_load_text = decode_at(banks, visited_bank, initializer_pc - 3)
		index_load_mnemonic, index_load_operand = parse_instruction(index_load_text)
		index_load_absolute = ABSOLUTE.fullmatch(index_load_operand or "")
		index_load_zp = ZERO_PAGE.fullmatch(index_load_operand or "")
		if index_load_mnemonic == "LDY" and index_load_absolute and not index_load_absolute.group(2):
			table_index_addresses.add(int(index_load_absolute.group(1), 16))
		elif index_load_mnemonic == "LDY" and index_load_zp and not index_load_zp.group(2):
			table_index_addresses.add(int(index_load_zp.group(1), 16))
	write_value_ranges = {}
	control_targets = set()
	for visited_bank, visited_pc, *_ in visited:
		if not (0x6000 <= visited_pc <= 0x9FFF or 0xA000 <= visited_pc <= 0xDFFF):
			continue
		_, visited_text = decode_at(banks, visited_bank, visited_pc)
		visited_mnemonic, visited_operand = parse_instruction(visited_text)
		if visited_mnemonic in BRANCHES | {"JMP", "JSR"}:
			match = ABSOLUTE.fullmatch(visited_operand or "")
			if match:
				control_targets.add(int(match.group(1), 16))
			elif (visited_mnemonic in BRANCHES and visited_operand and
				visited_operand.startswith("$")):
				control_targets.add(int(visited_operand[1:], 16))
	for visited_bank, visited_pc, *_ in visited:
		if not (0x6000 <= visited_pc <= 0x9FFF or 0xA000 <= visited_pc <= 0xDFFF):
			continue
		_, visited_text = decode_at(banks, visited_bank, visited_pc)
		visited_mnemonic, visited_operand = parse_instruction(visited_text)
		_, visited_writes = access_kinds(visited_mnemonic)
		visited_absolute = ABSOLUTE.fullmatch(visited_operand or "")
		visited_zp = ZERO_PAGE.fullmatch(visited_operand or "")
		visited_address = (int(visited_absolute.group(1), 16) if visited_absolute and
			not visited_absolute.group(2) else int(visited_zp.group(1), 16) if visited_zp and
			not visited_zp.group(2) else None)
		if visited_writes and visited_address in table_index_addresses:
			value_range = (infer_accumulator_range_before_store(
				banks, visited_bank, visited_pc, result["reachable_code"], control_targets)
				if visited_mnemonic == "STA" else None)
			write_value_ranges.setdefault(visited_address, []).append(value_range or (0, 0xFF))
	for address, ranges in write_value_ranges.items():
		result.setdefault("memory_value_ranges", {})[address] = (
			min(value_range[0] for value_range in ranges),
			max(value_range[1] for value_range in ranges))
	for bank, branch_pc, *_ in visited:
		if not (0x6000 <= branch_pc <= 0x9FFF or 0xA000 <= branch_pc <= 0xDFFF):
			continue
		branch_local = branch_pc - (0x6000 if branch_pc <= 0x9FFF else 0xA000)
		size, branch_text = DISASSEMBLER.instruction(banks[bank], branch_local, branch_pc)
		branch_match = re.fullmatch(r"(BPL|BNE)\s+\$([0-9A-F]{4})", branch_text)
		if not branch_match:
			continue
		branch_kind, target_text = branch_match.groups()
		target = int(target_text, 16)
		if target >= branch_pc or (target <= 0x9FFF) != (branch_pc <= 0x9FFF):
			continue
		previous_pc = branch_pc - 1
		previous_local = previous_pc - (0x6000 if previous_pc <= 0x9FFF else 0xA000)
		_, previous_text = DISASSEMBLER.instruction(banks[bank], previous_local, previous_pc)
		previous_mnemonic, _ = parse_instruction(previous_text)
		if branch_kind == "BPL" and previous_mnemonic == "DEX":
			cursor = target
			initial = find_loop_initializer(banks, bank, target, "X")
			valid = True
			while cursor <= previous_pc:
				local_cursor = cursor - (0x6000 if cursor <= 0x9FFF else 0xA000)
				step_size, text = DISASSEMBLER.instruction(banks[bank], local_cursor, cursor)
				if text.startswith("JSR ") and call_preserves_register(bank, cursor, text, "X"):
					pass
				elif text.startswith("JMP "):
					jump_match = ABSOLUTE.fullmatch(parse_instruction(text)[1])
					jump_target = int(jump_match.group(1), 16) if jump_match else None
					if jump_target is None or not cursor < jump_target <= previous_pc:
						valid = False
				elif text.startswith("JSR ") or text.startswith(".byte"):
					valid = False
				elif cursor < previous_pc and parse_instruction(text)[0] in {"LDX", "TAX", "INX", "DEX"}:
					valid = False
				if cursor == previous_pc and parse_instruction(text)[0] != "DEX":
					valid = False
				cursor += max(1, step_size)
			if valid and initial is not None and initial <= 0x7F:
				cursor = target
				while cursor <= previous_pc:
					step_size, call_text = decode_at(banks, bank, cursor)
					call_mnemonic, call_operand = parse_instruction(call_text)
					if call_mnemonic == "JSR" and ABSOLUTE.fullmatch(call_operand):
						call_target = int(ABSOLUTE.fullmatch(call_operand).group(1), 16)
						preferred = bank if (cursor <= 0x9FFF) == (call_target <= 0x9FFF) else None
						for mapped in map_target(call_target, 0, 0, preferred):
							if function_preserves(mapped[0], call_target, "X"):
								helper_contexts.append(((mapped[0], call_target, "X"),
									(bank, cursor), set(range(initial + 1))))
					cursor += max(1, step_size)
				for site_key in result["indexed_index_values"]:
					kind, site_bank, _, site_pc, _, _, _, index = site_key
					if site_bank == bank and index == "X" and target <= site_pc <= previous_pc:
						loop_ranges.setdefault((bank, site_pc, index), set()).update(range(initial + 1))
						result["bounded_index_loops"].append((bank, target, branch_pc, "X", 0, initial))
			elif valid:
				initializer_pc = target - 3
				_, initializer_text = decode_at(banks, bank, initializer_pc)
				initializer_mnemonic, initializer_operand = parse_instruction(initializer_text)
				initializer_absolute = ABSOLUTE.fullmatch(initializer_operand or "")
				if (initializer_mnemonic == "LDX" and initializer_absolute and
					initializer_absolute.group(2) == "Y"):
					table_address = int(initializer_absolute.group(1), 16)
					_, index_load_text = decode_at(banks, bank, initializer_pc - 3)
					index_load_mnemonic, index_load_operand = parse_instruction(index_load_text)
					index_load_absolute = ABSOLUTE.fullmatch(index_load_operand or "")
					index_load_zp = ZERO_PAGE.fullmatch(index_load_operand or "")
					index_address = (int(index_load_absolute.group(1), 16)
						if index_load_mnemonic == "LDY" and index_load_absolute and
						not index_load_absolute.group(2) else
						int(index_load_zp.group(1), 16) if index_load_mnemonic == "LDY" and
						index_load_zp and not index_load_zp.group(2) else None)
					table_index_range = result.get("memory_value_ranges", {}).get(index_address)
					if table_index_range is not None:
						base = 0x6000 if table_address <= 0x9FFF else 0xA000
						local_table = table_address - base
						table_values = banks[bank][local_table + table_index_range[0]:
							local_table + table_index_range[1] + 1]
						if len(table_values) == table_index_range[1] - table_index_range[0] + 1:
							possible_indices = set()
							for initial_index in table_values:
								if initial_index <= 0x80:
									possible_indices.update(range(initial_index + 1))
								else:
									possible_indices.add(initial_index)
							for site_key in result["indexed_index_values"]:
								_, site_bank, _, site_pc, _, _, _, index = site_key
								if site_bank == bank and index == "X" and target <= site_pc <= previous_pc:
									loop_ranges.setdefault((bank, site_pc, index), set()).update(
										possible_indices)
							result["bounded_index_loops"].append(
								(bank, target, branch_pc, "X", min(possible_indices),
									max(possible_indices)))
		if branch_kind == "BNE":
			# A simple INX/INY followed by CPX/CPY #limit and BNE back-edge bounds
			# the index to the immediate initialization through limit - 1.
			compare_pc = branch_pc - 2
			_, compare_text = decode_at(banks, bank, compare_pc)
			compare_mnemonic, compare_operand = parse_instruction(compare_text)
			for register, increment, compare in (("X", "INX", "CPX"), ("Y", "INY", "CPY")):
				if compare_mnemonic != compare or not re.fullmatch(r"#\$[0-9A-F]{2}", compare_operand):
					continue
				limit = int(compare_operand[2:], 16)
				increment_pc = compare_pc - 1
				_, increment_text = decode_at(banks, bank, increment_pc)
				if parse_instruction(increment_text)[0] != increment:
					continue
				initial = find_loop_initializer(banks, bank, target, register)
				if initial is None or initial >= limit:
					continue
				valid = True
				cursor = target
				while cursor <= increment_pc:
					step_size, body_text = decode_at(banks, bank, cursor)
					mnemonic, _ = parse_instruction(body_text)
					if body_text.startswith("JSR ") and call_preserves_register(
						bank, cursor, body_text, register):
						pass
					elif body_text.startswith("JSR "):
						valid = False
					elif body_text.startswith("JMP "):
						match = ABSOLUTE.fullmatch(parse_instruction(body_text)[1])
						jump_target = int(match.group(1), 16) if match else None
						if jump_target is None or not cursor < jump_target <= increment_pc:
							valid = False
					elif body_text.startswith(".byte") or cursor < increment_pc and mnemonic in {
						f"LD{register}", f"ST{register}", increment, "DEX" if register == "X" else "DEY",
						"TAX" if register == "X" else "TAY", "JSR", "JMP"}:
						valid = False
						break
					cursor += max(1, step_size)
				if valid and cursor == increment_pc + 1:
					cursor = target
					while cursor <= increment_pc:
						step_size, call_text = decode_at(banks, bank, cursor)
						call_mnemonic, call_operand = parse_instruction(call_text)
						if call_mnemonic == "JSR" and ABSOLUTE.fullmatch(call_operand):
							call_target = int(ABSOLUTE.fullmatch(call_operand).group(1), 16)
							preferred = bank if (cursor <= 0x9FFF) == (call_target <= 0x9FFF) else None
							for mapped in map_target(call_target, 0, 0, preferred):
								if function_preserves(mapped[0], call_target, register):
									helper_contexts.append(((mapped[0], call_target, register),
										(bank, cursor), set(range(initial, limit))))
						cursor += max(1, step_size)
					for site_key in result["indexed_index_values"]:
						_, site_bank, _, site_pc, _, _, _, index = site_key
						if site_bank == bank and index == register and target <= site_pc <= increment_pc:
							loop_ranges.setdefault((bank, site_pc, index), set()).update(range(initial, limit))
					result["bounded_index_loops"].append(
						(bank, target, branch_pc, register, initial, limit - 1))
				elif initial is not None:
					loop_indices = simulate_straight_index_loop(
						banks, bank, target, increment_pc, register, initial, limit)
					if loop_indices is None:
						loop_indices = simulate_branching_counted_loop(
							banks, bank, target, branch_pc, register, initial, limit,
							lambda call_pc, call_text, call_register: call_preserves_register(
								bank, call_pc, call_text, call_register),
							lambda call_pc, call_target, scratch: scratch_values_after_call(
								bank, call_pc, call_target, 0, 0, scratch))
					if loop_indices is None and register == "X":
						_, head_text = decode_at(banks, bank, target)
						head_mnemonic, head_operand = parse_instruction(head_text)
						head_zp = ZERO_PAGE.fullmatch(head_operand or "")
						if head_mnemonic == "STX" and head_zp and not head_zp.group(2):
							counter_zp = int(head_zp.group(1), 16)
							valid_scratch_counter = 0x1B <= counter_zp <= 0x1F
							_, tail_load_text = decode_at(banks, bank, increment_pc - 2)
							tail_load_mnemonic, tail_load_operand = parse_instruction(tail_load_text)
							tail_load_zp = ZERO_PAGE.fullmatch(tail_load_operand or "")
							valid_scratch_counter &= bool(tail_load_mnemonic == "LDX" and tail_load_zp and
								int(tail_load_zp.group(1), 16) == counter_zp)
							cursor = target
							body_positions = []
							while valid_scratch_counter and cursor <= increment_pc:
								body_positions.append(cursor)
								step_size, body_text = decode_at(banks, bank, cursor)
								body_mnemonic, body_operand = parse_instruction(body_text)
								body_zp = ZERO_PAGE.fullmatch(body_operand or "")
								if body_mnemonic == "JSR" and ABSOLUTE.fullmatch(body_operand):
									target_pc = int(ABSOLUTE.fullmatch(body_operand).group(1), 16)
									preserved = scratch_values_after_call(bank, cursor, target_pc,
										0, 0, tuple(0x5A if offset == counter_zp - 0x1B else None
											for offset in range(5)))
									valid_scratch_counter = preserved[counter_zp - 0x1B] == 0x5A
								elif (body_zp and not body_zp.group(2) and
									int(body_zp.group(1), 16) == counter_zp and cursor != target and
									body_mnemonic in {"STA", "STX", "STY", "INC", "DEC"}):
									valid_scratch_counter = False
								cursor += max(1, step_size)
							if valid_scratch_counter:
								for load_pc in body_positions:
									_, load_text = decode_at(banks, bank, load_pc)
									load_mnemonic, load_operand = parse_instruction(load_text)
									load_zp = ZERO_PAGE.fullmatch(load_operand or "")
									if not (load_mnemonic == "LDX" and load_zp and
										int(load_zp.group(1), 16) == counter_zp):
										continue
									cursor = load_pc + 2
									while cursor <= increment_pc:
										step_size, body_text = decode_at(banks, bank, cursor)
										body_mnemonic, _ = parse_instruction(body_text)
										for key in result["indexed_index_values"]:
											_, site_bank, _, site_pc, _, _, _, index = key
											if site_bank == bank and site_pc == cursor and index == "X":
												loop_ranges.setdefault((bank, site_pc, "X"), set()).update(
													range(initial, limit))
										if body_mnemonic in {"LDX", "TAX", "INX", "DEX", "PLX", "TSX",
											"JSR", "JMP"} or body_mnemonic in BRANCHES:
											break
										cursor += max(1, step_size)
					if loop_indices is not None:
						for (site_pc, index), values in loop_indices.items():
							loop_ranges.setdefault((bank, site_pc, index), set()).update(values)
						result["bounded_index_loops"].append(
							(bank, target, branch_pc, register, initial, limit - 1))
	covered_helper_calls = {}
	for helper_key, call_site, values in helper_contexts:
		covered_helper_calls.setdefault(helper_key, set()).add(call_site)
	for helper_key, call_sites in covered_helper_calls.items():
		bank, target_pc, register = helper_key
		if not result["reachable_call_sites"].get((bank, target_pc), set()) <= call_sites:
			continue
		for site_bank, site_pc in preserve_positions.get(helper_key, set()):
			values = set().union(*(values for key, caller, values in helper_contexts
				if key == helper_key and caller in call_sites))
			if values:
				loop_ranges.setdefault((site_bank, site_pc, register), set()).update(values)
	for site, pointer_states in result["indirect_pointer_states"].items():
		bank, _, pc, _ = site
		indices = loop_ranges.get((bank, pc, "Y"))
		targets = set()
		for pointer, index in pointer_states:
			if pointer is None:
				targets.add(None)
				continue
			values = ({index} if index is not None else indices if indices is not None else range(256))
			for value in values:
				if value is None:
					targets.add(None)
				else:
					targets.add((pointer + value) & 0xFFFF)
		result["indirect_targets"][site] = targets
	for key, index_values in result["indexed_index_values"].items():
		kind, bank, _, pc, _, _, base, index = key
		bounded = loop_ranges.get((bank, pc, index))
		possible = bounded if bounded is not None else index_values
		if possible and None not in possible:
			result["indexed_bounds"].append((kind, bank, pc, key[5], base, index,
				min(possible), max(possible), "loop" if bounded is not None else "flow"))
		candidates_for_site = set()
		for value in possible:
			zero_page = bool(ZERO_PAGE.fullmatch(parse_instruction(key[5])[1] or ""))
			if value is None:
				candidates = indexed_candidates(base, addresses, zero_page)
			else:
				effective = (base + value) & (0xff if zero_page else 0xffff)
				candidates = {effective} if effective in addresses else set()
			candidates_for_site.update(candidates)
		result[f"indexed_{kind}"].update(candidates_for_site)
		if candidates_for_site:
			result["indexed_details"].append((kind, bank, key[2], pc, key[5], base, index,
				(None, min(bounded), max(bounded)) if bounded is not None and None not in bounded else
				(None, None, None) if None in possible else (tuple(sorted(possible)), None, None),
				tuple(sorted(candidates_for_site))))
	result["bounded_index_loops"] = sorted(set(result["bounded_index_loops"]))
	code_positions = set()
	for code_bank, local in result["reachable_code"]:
		size, _ = DISASSEMBLER.instruction(banks[code_bank], local, 0x6000 + local)
		code_positions.update((code_bank, offset) for offset in range(local, min(local + size, 0x4000)))
	for bank, pc, source_bank, pointer, width, lower_bank, upper_bank in set(result["f012_descriptors"]):
		selector_count = width if width else 256
		descriptor_offsets = [(0, "width")] + [((1 + index) & 0xFF, "selector")
			for index in range(selector_count)]
		positions = set()
		for offset, role in descriptor_offsets:
			address = (pointer + offset) & 0xFFFF
			for mapped_bank, _, _, _ in map_target(address, lower_bank, upper_bank):
				base = 0x6000 if address <= 0x9FFF else 0xA000
				local = address - base
				positions.add((mapped_bank, local))
				result["bios_data_uses"].add((bank, pc, mapped_bank * 0x4000 + local, role))
		descriptor_results.append((bank, pc, source_bank, pointer, width,
			len(positions & code_positions)))
	result["f012_descriptors"] = descriptor_results
	result["bios_pointer_args"] = sorted(set(result["bios_pointer_args"]))
	result["bios_ram_pointer_reads"] = sorted(set(result["bios_ram_pointer_reads"]))
	result["f012_descriptors"] = sorted(set(result["f012_descriptors"]))
	result["bios_data_uses"] = sorted(result["bios_data_uses"])
	result["nested_pointer_candidates"] = nested_pointer_table_candidates(
		banks, result["reachable_code"], addresses, is_four_in_one)
	if explain_site is not None:
		path_states = []
		cursor = explanation_state
		while cursor is not None:
			parent, edge = parents[cursor]
			bank, pc, lower, upper, a, x, y, ptr_low, ptr_high, _ = cursor
			_, decoded = decode_at(banks, bank, pc)
			path_states.append((bank, pc, lower, upper, a, x, y, ptr_low, ptr_high, edge, decoded))
			cursor = parent
		result["explanation"] = list(reversed(path_states))
	result["states"] = len(visited)
	return result


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("listings", type=Path, help="directory of .asm listings")
	parser.add_argument("--range", action="append", type=ACCESS_REPORT.parse_address_range, dest="ranges",
		help="inclusive hexadecimal address or START-END; repeat for multiple ranges (default 0400-1FFF)")
	parser.add_argument("--trace", action="append", type=Path, default=[],
		help="completed gamate-mirror-trace observation; repeat for additional runs")
	parser.add_argument("--bios-annotations", type=Path, metavar="DIRECTORY",
		help="write copies of listings annotated with modeled BIOS descriptor data uses")
	parser.add_argument("--explain-site", metavar="BANK:PC",
		help="show one static path to a physical bank (decimal) and CPU PC (hex); requires one listing")
	parser.add_argument("--check-store-loop", action="append", default=[], metavar="POINTER:COUNT:TARGET[:Y]",
		help="check an indirect-store/INY loop (hex pointer, target and optional Y; decimal count)")
	args = parser.parse_args()
	store_loops = []
	for item in args.check_store_loop:
		try:
			parts = item.split(":")
			if len(parts) not in (3, 4):
				raise ValueError
			pointer, count, target = parts[:3]
			pointer, count, target = int(pointer.removeprefix("$"), 16), int(count, 10), int(target.removeprefix("$"), 16)
			initial_y = int(parts[3].removeprefix("$"), 16) if len(parts) == 4 else None
			if not (0 <= pointer <= 0xffff and 1 <= count <= 256 and 0 <= target <= 0xffff and
				(initial_y is None or 0 <= initial_y <= 0xff)):
				raise ValueError
			store_loops.append((pointer, count, target, initial_y))
		except ValueError:
			parser.error("--check-store-loop requires POINTER:COUNT:TARGET[:Y], with a count from 1 to 256")
	if args.bios_annotations and args.bios_annotations.resolve() == args.listings.resolve():
		parser.error("BIOS annotations require an output directory distinct from the input listings")
	addresses = ACCESS_REPORT.selected_addresses(args.ranges) if args.ranges else ACCESS_REPORT.DEFAULT_ADDRESSES
	try:
		traces = [read_runtime_trace(path) for path in args.trace]
	except (OSError, UnicodeError, ValueError) as exc:
		parser.error(f"cannot read runtime trace: {exc}")
	paths = sorted(args.listings.glob("*.asm"), key=lambda path: path.name.casefold())
	if not paths:
		print("no .asm listings found", file=sys.stderr)
		return 1
	explain_site = None
	if args.explain_site:
		try:
			bank_text, pc_text = args.explain_site.split(":")
			explain_site = int(bank_text, 10), int(pc_text.removeprefix("$").removeprefix("0x"), 16)
			if len(paths) != 1 or explain_site[0] < 0 or not 0x6000 <= explain_site[1] <= 0xdfff:
				raise ValueError
		except ValueError:
			parser.error("--explain-site requires one listing and BANK:PC (decimal bank, hex PC)")
	range_digest = hashlib.sha256(bytes(address in addresses for address in range(0x10000))).hexdigest()[:16]
	cache_dir = (Path(tempfile.gettempdir()) / "gamate-rom-mirror-reachability" /
		f"v{CACHE_VERSION}-{range_digest}")
	cache_dir.mkdir(parents=True, exist_ok=True)
	results = []
	for index, path in enumerate(paths, start=1):
		input_digest = hashlib.sha256(path.read_bytes()).hexdigest()
		cache_name = hashlib.sha256(path.name.encode("utf-8")).hexdigest() + ".json"
		cache_path = cache_dir / cache_name
		result = None
		if explain_site is None and cache_path.exists():
			try:
				with cache_path.open(encoding="utf-8") as cache_file:
					cached_digest, result = cache_decode(json.load(cache_file))
				if cached_digest != input_digest:
					result = None
			except (OSError, ValueError, TypeError, KeyError):
				result = None
		if result is None:
			print(f"scanning {index}/{len(paths)}: {path.name}", file=sys.stderr, flush=True)
			try:
				result = scan_game(path, addresses=addresses, explain_site=explain_site)
			except ScratchStateLimit:
				print(f"  scratch-state budget reached; widening scratch values and retrying {path.name}",
					file=sys.stderr, flush=True)
				result = scan_game(path, track_scratch=False, addresses=addresses, explain_site=explain_site)
			if explain_site is None:
				temporary_path = cache_path.with_suffix(f".tmp-{os.getpid()}")
				with temporary_path.open("w", encoding="utf-8") as cache_file:
					json.dump(cache_encode((input_digest, result)), cache_file, separators=(",", ":"))
					cache_file.flush()
					os.fsync(cache_file.fileno())
				os.replace(temporary_path, cache_path)
		else:
			print(f"loaded {index}/{len(paths)}: {path.name}", file=sys.stderr, flush=True)
		if args.bios_annotations:
			try:
				count = annotate_bios_data(path, args.bios_annotations, result["bios_data_uses"],
					result["reachable_code"])
			except (OSError, ValueError) as exc:
				parser.error(f"cannot write BIOS annotations: {exc}")
			print(f"  wrote {count} BIOS data-use spans", file=sys.stderr, flush=True)
		results.append(result)
	known_titles = {result["title"] for result in results}
	titles = ACCESS_REPORT.display_titles(results)
	for trace in traces:
		if trace["title"] not in known_titles:
			parser.error(f"runtime trace cartridge has no matching listing: {trace['title']}")
	all_direct_read = set().union(*(result["direct_read"] for result in results))
	all_direct_write = set().union(*(result["direct_write"] for result in results))
	all_indexed_read = set().union(*(result["indexed_read"] for result in results))
	all_indexed_write = set().union(*(result["indexed_write"] for result in results))
	print("# Reachable-code candidates for mirrored RAM accesses\n" if addresses == ACCESS_REPORT.DEFAULT_ADDRESSES
		else "# Reachable-code candidates for selected address accesses\n")
	print(f"Selected CPU addresses: {ACCESS_REPORT.format_ranges(addresses)}.\n")
	print("Range selection and limitations are described in [ROM_ADDRESS_ACCESS_ANALYSIS.md]"
		"(ROM_ADDRESS_ACCESS_ANALYSIS.md).\n")
	print("The scan starts at the three cartridge header stubs and follows ordinary fall-through,")
	print("conditional branches, JSR/RTS, and direct JMP. Upper-window targets conservatively explore")
	print("available cartridge banks; writes to bank-select registers fork subsequent execution across")
	print("possible banks. This is an over-approximation, not a full CPU or bank-state emulator.\n")
	print("Only instructions reached by this control-flow walk are counted. Indirect jumps terminate that")
	print("path; runtime indirect data targets are counted separately. Embedded data reached by a bad or")
	print("computed control-flow edge can still be decoded as code.\n")
	print("Indexed candidates use recognized counted loops and exact register values. Small helper")
	print("summaries follow register values through stack saves/restores and propagate a loop bound only")
	print("when every reachable call site to that helper is covered by a recognized bounded context.")
	print("Selected scratch counters and finite byte-table indexes are also followed when all reachable")
	print("writers establish a bounded source range.\n")
	if any(result["scratch_widened"] for result in results):
		widened = sum(result["scratch_widened"] for result in results)
		print(f"Scratch values were conservatively widened to unknown for {widened} game(s) after the")
		print("per-game abstract-state budget was reached; these games retain broader index candidates.\n")
	print("The BIOS pointer summary follows exact values stored in `$00-$01` at reached")
	print("calls to pointer-taking graphics services. It does not model secondary pointers such as the")
	print("second `$F015` source at `$02-$03`. A resolved pointer identifies only an input start;")
	print("service-readable envelopes are never treated as exclusive data blocks. Optional annotated")
	print("listings label modeled `$F012` descriptors and `$F015` first-plane source starts.\n")
	print("| Game | Decoded instruction states / visited abstract states | Direct read sites / addresses | Direct write sites / addresses | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Indirect JMPs | Bank-select sites |")
	print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
	for result in results:
		print(f"| {titles[result['title']]} | {result['instructions']} / {result['states']} | "
			f"{len(result['direct_read_sites'])} / {ACCESS_REPORT.format_ranges(result['direct_read'])} | "
			f"{len(result['direct_write_sites'])} / {ACCESS_REPORT.format_ranges(result['direct_write'])} | "
			f"{len(result['indexed_read_sites'])} / {len(result['indexed_read'])} | "
			f"{len(result['indexed_write_sites'])} / {len(result['indexed_write'])} | "
			f"{len(result['indirect_read_sites'])} / {len(result['indirect_write_sites'])} | "
			f"{len(result['indirect_jumps'])} | {len(result['bank_forks'])} |")
	loop_proofs = [(result["title"], *loop) for result in results for loop in result["proven_mapper_loops"]]
	if loop_proofs:
		print("\n## Conditional mapper-loop exclusions\n")
		print("These recognized loops cannot write a mapper register under their reached entry states,")
		print("even if the stores modify the pointer through RAM mirrors. The walk is repeated without")
		print("those forks. This assumes the modeled loop entries and uninterrupted execution; missed")
		print("indirect control flow, interrupts, and other unmodeled effects remain limitations.\n")
		print("| Game | Bank | Entry | Store | Iterations | Entry pointers |")
		print("| --- | ---: | ---: | ---: | ---: | --- |")
		for title, bank, entry, store, count, pointers in loop_proofs:
			values = ", ".join(f"${pointer:04X}" for pointer in pointers)
			print(f"| {titles[title]} | {bank} | ${entry:04X} | ${store:04X} | {count} | {values} |")
	if explain_site is not None:
		print("\n## One abstract path to the requested site\n")
		print("This is a control-flow witness, not proof of execution: branch conditions, call returns,")
		print("interrupts, and computed control flow are not fully modeled. `?` denotes an unknown value.\n")
		print("| Bank | PC | Lower / upper bank | A / X / Y | $00 / $01 | Incoming edge | Instruction |")
		print("| ---: | ---: | --- | --- | --- | --- | --- |")
		def value(item):
			return "?" if item is None else f"${item:02X}"
		for bank, pc, lower, upper, a, x, y, ptr_low, ptr_high, edge, decoded in results[0]["explanation"]:
			print(f"| {bank} | ${pc:04X} | {value(lower)} / {value(upper)} | "
				f"{value(a)} / {value(x)} / {value(y)} | {value(ptr_low)} / {value(ptr_high)} | "
				f"{edge} | `{decoded}` |")
		if not results[0]["explanation"]:
			print("\nThe requested bank and PC were not reached by this walk.")
		else:
			contradiction = check_abstract_path(results[0]["explanation"])
			print("\n### Witness branch check\n")
			print("This lightweight register replay assumes uninterrupted execution and widens unknown effects.")
			if contradiction:
				bank, pc, reason = contradiction
				print(f"The displayed path is inconsistent at bank {bank} ${pc:04X}: {reason}.")
				print("This rejects only this witness under those assumptions, not every path to the site.")
			else:
				print("No contradiction was found by this partial check; the path is not proven executable.")
	if store_loops:
		print("\n## Conditional indirect-store loop checks\n")
		print("These checks assume the supplied pointer at loop entry, the specified or arbitrary initial Y,")
		print("arbitrary stored bytes, exactly the supplied count of `STA ($00),Y` / `INY` iterations, and no")
		print("other pointer writes or interrupts. They do not establish those assumptions or loop entry.\n")
		for pointer, count, target, initial_y in store_loops:
			outcome = check_indirect_store_loop(pointer, count, target,
				initial_y_values=None if initial_y is None else (initial_y,))
			if outcome is False:
				status = "excluded under these assumptions"
			elif outcome is None:
				status = "unknown: state limit reached"
			else:
				iteration, current, y = outcome
				status = f"possible at iteration {iteration} with pointer ${current:04X} and Y=${y:02X}"
			y_text = "" if initial_y is None else f", initial Y=${initial_y:02X}"
			print(f"- Pointer ${pointer:04X}, {count} stores, target ${target:04X}{y_text}: {status}.")
	print("\n## Corpus union\n")
	print(f"- Direct read addresses observed: {len(all_direct_read)} / {len(addresses)}: "
		f"{ACCESS_REPORT.format_ranges(all_direct_read)}")
	print(f"- Direct write addresses observed: {len(all_direct_write)} / {len(addresses)}: "
		f"{ACCESS_REPORT.format_ranges(all_direct_write)}")
	print(f"- Indexed read candidate addresses: {len(all_indexed_read)} / {len(addresses)}.")
	print(f"- Indexed write candidate addresses: {len(all_indexed_write)} / {len(addresses)}.")
	unreferenced = addresses - all_direct_read - all_direct_write - all_indexed_read - all_indexed_write
	print(f"- Addresses without a reached direct or indexed candidate: {len(unreferenced)} / {len(addresses)}: "
		f"{ACCESS_REPORT.format_ranges(unreferenced)}")
	print("  This excludes indirect targets, BIOS effects and paths the walk does not reach; it is not a safety result.")
	indirect_sites = [(result, site, targets) for result in results
		for site, targets in result["indirect_targets"].items()]
	fully_resolved = [(result, site, targets) for result, site, targets in indirect_sites
		if targets and None not in targets]
	print(f"- Indirect data sites with a finite target set for every walked state: "
		f"{len(fully_resolved)} / {len(indirect_sites)}. Resolution covers known `($00),Y` pointers")
	print("  and certified copy loops, including pointer changes through mirrors. Other targets remain unknown.")
	print(f"- Fully resolved indirect sites whose target sets include selected addresses: "
		f"{sum(any(target in addresses for target in targets) for _, _, targets in fully_resolved)}.")
	nested_chains = [(result["title"], *chain) for result in results
		for chain in result["nested_pointer_candidates"]]
	structural_addresses = set().union(*(set(chain[-1]) for chain in nested_chains))
	if nested_chains:
		print("\n## Structural candidates from banked nested pointer tables\n")
		print("The analyzer recognized a bank table, a ROM pointer table and a subsequent pointer-table")
		print("dereference leading to an indirect read. It enumerated selector bytes, even table offsets")
		print("and all 256 final Y offsets, retaining correlated bank choices. These are structural candidates, not")
		print("proof that the selector, offset, bank, or complete call path occurs at runtime. Intervening")
		print("calls and other writes are not modeled, so this evidence does not close unknown targets.\n")
		print(f"Selected structural candidate addresses: {len(structural_addresses)} / {len(addresses)}: "
			f"{ACCESS_REPORT.format_ranges(structural_addresses)}.\n")
		print("| Game | Initializer PC | Caller PC | Pointer lookup PC | Read PC | Selected possible addresses | Example selector / bank / source / table / offset / base / Y / address |")
		print("| --- | ---: | ---: | ---: | ---: | --- | --- |")
		for title, initializer, caller, lookup, consumer, witnesses in sorted(nested_chains, key=lambda row: row[:5]):
			observed = {address for trace in traces if trace["title"] == title
				for _, pc, address, kind, dummy, _ in trace["events"]
				if pc == consumer and kind == "R" and not dummy}
			target = min(observed & witnesses.keys()) if observed & witnesses.keys() else min(witnesses)
			selector, selected_bank, pointer, table, offset, base, y = witnesses[target]
			print(f"| {titles[title]} | ${initializer:04X} | ${caller:04X} | ${lookup:04X} | ${consumer:04X} | "
				f"{ACCESS_REPORT.format_ranges(witnesses)} | "
				f"${selector:02X} / {selected_bank} / ${pointer:04X} / ${table:04X} / ${offset:03X} / ${base:04X} / ${y:02X} / ${target:04X} |")
	if traces:
		observed_reads = {address for trace in traces for _, _, address, kind, _, _ in trace["events"]
			if kind == "R" and address in addresses}
		observed_writes = {address for trace in traces for _, _, address, kind, _, _ in trace["events"]
			if kind == "W" and address in addresses}
		print("\n## Runtime-observed accesses to selected addresses\n")
		print("These are supplied emulator observations, including dummy bus cycles where marked.")
		print("They establish accesses for the recorded runs; absence of an event does not rule out")
		print("other paths, inputs, BIOSes, pre-entry activity, or physical-hardware differences.")
		print("Cartridges are matched to listings by basename, not by a content fingerprint.\n")
		print(f"Observed read addresses: {len(observed_reads)}: {ACCESS_REPORT.format_ranges(observed_reads)}.")
		print(f"Observed write addresses: {len(observed_writes)}: {ACCESS_REPORT.format_ranges(observed_writes)}.\n")
		observed_unreferenced = (observed_reads | observed_writes) & unreferenced
		print(f"Observed addresses absent from the direct/indexed candidate union: "
			f"{len(observed_unreferenced)}: {ACCESS_REPORT.format_ranges(observed_unreferenced)}.")
		print("These addresses have observed bus activity and should not be reclaimed without handling it.")
		structurally_matched = {address for title, _, _, _, consumer, witnesses in nested_chains
			for trace in traces if trace["title"] == title
			for _, pc, address, kind, dummy, _ in trace["events"]
			if pc == consumer and kind == "R" and not dummy and address in witnesses}
		print(f"Observed non-dummy reads also found by a structural chain at the same PC: "
			f"{len(structurally_matched)}: {ACCESS_REPORT.format_ranges(structurally_matched)}.")
		remaining = unreferenced - observed_reads - observed_writes
		print(f"Addresses without a direct/indexed candidate or supplied observation: "
			f"{len(remaining)} / {len(addresses)}: {ACCESS_REPORT.format_ranges(remaining)}.")
		print("Structural candidates, unresolved indirect accesses, BIOS effects, and unvisited paths still apply.\n")
		print("| Game | BIOS label | Post-entry frames | Inputs | First frame | CPU PC | Address | Access | Dummy | Count |")
		print("| --- | --- | ---: | --- | ---: | ---: | ---: | --- | ---: | ---: |")
		for trace in traces:
			for frame, pc, address, kind, dummy, count in trace["events"]:
				if address in addresses:
					game = titles[trace['title']].replace('|', '\\|')
					bios = trace['bios'].replace('|', '\\|')
					print(f"| {game} | {bios} | {trace['frames']} | {trace['inputs']} | "
						f"{frame} | ${pc:04X} | ${address:04X} | {'read' if kind == 'R' else 'write'} | "
						f"{dummy} | {count} |")
		if any(trace["omitted"] for trace in traces):
			print("\nSome supplied traces report omitted events; their observations are incomplete.")
	print("\n## Indirect data target coverage\n")
	print("A resolved site has a finite target set for every visited state. An unresolved site may")
	print("still access selected addresses. These counts are per instruction site, not execution counts.\n")
	print("| Game | Read sites resolved / total | Write sites resolved / total | Resolved sites with selected targets |")
	print("| --- | ---: | ---: | ---: |")
	for result in results:
		resolved_sites = {site for site, targets in result["indirect_targets"].items()
			if targets and None not in targets}
		mirror_sites = sum(any(target in addresses for target in targets)
			for site, targets in result["indirect_targets"].items() if site in resolved_sites)
		reads = result["indirect_read_sites"]
		writes = result["indirect_write_sites"]
		print(f"| {titles[result['title']]} | {len(reads & resolved_sites)} / {len(reads)} | "
			f"{len(writes & resolved_sites)} / {len(writes)} | {mirror_sites} |")
	selected_indirect = [(result, site, targets & addresses) for result, site, targets in fully_resolved
		if targets & addresses]
	if selected_indirect:
		print("\n### Resolved indirect sites with selected possible targets\n")
		print("These are conservative possible targets, not confirmed executions. Loop-derived ranges")
		print("include arbitrary starting Y and written bytes and assume the modeled uninterrupted entry.\n")
		print("| Game | Bank | CPU PC | Access | Possible selected addresses |")
		print("| --- | ---: | ---: | --- | --- |")
		for result, site, selected in sorted(selected_indirect, key=lambda row: (row[0]["title"], row[1])):
			access = "/".join(kind for kind in ("read", "write") if site in result[f"indirect_{kind}_sites"])
			print(f"| {titles[result['title']]} | {site[0]} | ${site[2]:04X} | {access} | "
				f"{format_indirect_targets(selected)} |")
	print("\n## Graphics service pointers\n")
	pointer_refs = [
		(result["title"], slot, pointer, bank, offset, pc)
		for result in results for slot, pointer, bank, offset, pc in result["bios_ram_pointer_reads"]]
	all_pointer_args = [
		(slot, pointer) for result in results
		for slot, pointer, _, _, _ in result["bios_pointer_args"]]
	f012_descriptors = [
		(result["title"], *entry) for result in results for entry in result["f012_descriptors"]]
	f012_overlaps = [entry for entry in f012_descriptors if entry[-1] > 0]
	print(f"- Exact `$00-$01` graphics-service pointers resolved: {len(all_pointer_args)} call-site/pointer pairs")
	print(f"- Resolved `$00-$01` pointers targeting selected addresses: {len(pointer_refs)} pairs")
	print("  (requires exact immediate-byte flow into both `$00` and `$01`; unknown pointers are not counted).")
	print("- Resolved pointer targets by region: " + ", ".join((
		f"cartridge ROM={sum(0x6000 <= p <= 0xDFFF for _, p in all_pointer_args)}",
		f"mirrored RAM={sum(RAM_SIZE <= p <= RAM_END for _, p in all_pointer_args)}",
		f"canonical RAM={sum(p < RAM_SIZE for _, p in all_pointer_args)}",
		f"other={sum(not (p < RAM_SIZE or RAM_SIZE <= p <= RAM_END or 0x6000 <= p <= 0xDFFF) for _, p in all_pointer_args)}")))
	print(f"- `$F012` ROM descriptors resolved from their width byte: {len(f012_descriptors)} call-site/pointer pairs")
	print(f"- Resolved `$F012` descriptor spans intersecting reachable code: {len(f012_overlaps)}")
	print(f"\nIndexed candidates cover {len(all_indexed_read)} read and "
		f"{len(all_indexed_write)} write addresses. Remaining uncertainty comes from unknown index")
	print("values, computed indirect targets, and mapper values that cannot be resolved statically.")
	print("These results still need runtime trace confirmation before any address can be considered")
	print("available for special use.")
	if f012_overlaps:
		print("\n## `$F012` descriptor spans that also contain reachable code\n")
		print("For each resolved ROM pointer, the first byte gives the tile count. Selector offsets are")
		print("eight-bit values added to the full pointer, so the address can cross a page or mapping window.")
		print("Width zero reads 256 selectors and rereads the width byte. The table shows only spans with")
		print("at least one byte also decoded")
		print("on a reached code path; it demonstrates why a service-readable span cannot be blanket-ruled")
		print("out as data. It does not prove runtime execution order or exclude other kinds of overlap.\n")
		print("| Game | Call ROM bank | Call CPU PC | Descriptor ROM bank | Pointer | Width | Reached code bytes in descriptor |")
		print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
		for title, call_bank, pc, source_bank, pointer, width, overlap in sorted(f012_overlaps):
			print(f"| {titles[title]} | {call_bank} | ${pc:04X} | {source_bank} | ${pointer:04X} | "
				f"{width} | {overlap} |")
	if pointer_refs:
		print("\n## Resolved graphics-service pointer arguments in selected addresses\n")
		print("These rows identify a service pointer, not the complete read extent. The source formats and")
		print("length controls differ by service; callers may also use the same span for code or other data.")
		print("A resolved pointer therefore establishes a possible read at that address, while an unresolved")
		print("pointer remains unknown. No span is excluded from code discovery by this evidence.\n")
		print("| Game | BIOS service | Pointer | ROM bank | ROM offset | CPU PC |")
		print("| --- | ---: | ---: | ---: | ---: | ---: |")
		for title, slot, pointer, bank, offset, pc in sorted(pointer_refs):
			print(f"| {titles[title]} | ${slot:04X} | ${pointer:04X} | {bank} | ${offset:06X} | ${pc:04X} |")
	print("\n## Direct reference sites\n")
	print("The rows below record every reached instruction that directly names a selected address.")
	print("ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.\n")
	print("| Game | Access | Address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |")
	print("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")
	for result in results:
		for access, key in (("read", "direct_read_refs"), ("write", "direct_write_refs")):
			unique_refs = {}
			for bank, offset, pc, opcode, text, address, parent in result[key]:
				unique_refs.setdefault((bank, offset, pc, opcode, text, address), parent)
			for (bank, offset, pc, opcode, text, address), parent in unique_refs.items():
				parent_state, edge = parent
				origin = "entry seed" if parent_state is None else f"${parent_state[1]:04X} ({edge})"
				print(f"| {titles[result['title']]} | {access} | ${address:04X} | {bank} | "
					f"${offset:06X} | ${pc:04X} | ${opcode:02X} | `{text}` | {origin} |")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
