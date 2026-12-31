#!/usr/bin/env python3
# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Conservatively follow cartridge control flow and report mirrored-RAM uses."""

from collections import deque
import importlib.util
from pathlib import Path
import re
import sys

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


def load_banks(path):
	banks = {}
	for line in path.read_text(encoding="utf-8").splitlines():
		parts = re.split(r" {2,}", line.rstrip())
		if len(parts) < 3 or not re.fullmatch(r"[0-9A-F]{6}", parts[0]):
			continue
		offset = int(parts[0], 16)
		bank, local = divmod(offset, 0x4000)
		if bank not in banks:
			banks[bank] = bytearray([0xFF] * 0x4000)
		data = banks[bank]
		for index, byte in enumerate(parts[2].split()):
			if re.fullmatch(r"[0-9A-F]{2}", byte) and local + index < len(data):
				data[local + index] = int(byte, 16)
	return banks


def scan_game(path):
	banks = load_banks(path)
	bank_count = max(banks, default=-1) + 1
	is_four_in_one = "4-in-1" in path.name.casefold()
	result = {
		"title": path.read_text(encoding="utf-8").splitlines()[0][2:].removesuffix(".bin"),
		"instructions": 0, "direct_read": set(), "direct_write": set(),
		"indexed_read": set(), "indexed_write": set(),
		"direct_read_sites": 0, "direct_write_sites": 0,
		"direct_read_refs": [], "direct_write_refs": [],
		"indexed_read_sites": 0, "indexed_write_sites": 0,
		"indirect_read_sites": 0, "indirect_write_sites": 0,
		"indirect_jumps": 0, "bank_forks": 0,
	}

	def map_target(address, preferred=None):
		if 0x6000 <= address <= 0x9FFF:
			window = 0x6000
		elif 0xA000 <= address <= 0xDFFF:
			window = 0xA000
		else:
			return []
		if preferred is not None:
			mapped_banks = (preferred,)
		elif not is_four_in_one and bank_count <= 2:
			mapped_banks = (((address - 0x6000) // 0x4000) % bank_count,)
		elif is_four_in_one:
			mapped_banks = range(bank_count)
		elif bank_count == 1:
			mapped_banks = (0,)
		elif window == 0x6000:
			mapped_banks = (0,)
		elif preferred is not None:
			mapped_banks = (preferred,)
		else:
			mapped_banks = range(bank_count)
		return [(bank, address) for bank in mapped_banks if bank in banks]

	queue = deque()
	parents = {}
	for address in (0x6020, 0x6023, 0x6026):
		state = (0, address)
		queue.append(state)
		parents[state] = (None, "header stub seed")

	def enqueue(targets, source, edge):
		for state in targets:
			parents.setdefault(state, (source, edge))
			queue.append(state)

	visited = set()
	while queue:
		bank, pc = queue.popleft()
		state = bank, pc
		if state in visited:
			continue
		visited.add(state)
		if not (0x6000 <= pc <= 0x9FFF or 0xA000 <= pc <= 0xDFFF):
			continue
		local = pc - (0x6000 if pc <= 0x9FFF else 0xA000)
		# Bank zero contains the cartridge header and three aligned JMP stubs.
		# Do not accept paths into header bytes or into another stub's operands.
		if bank == 0 and (local < 0x20 or
			(0x20 <= local <= 0x28 and local not in (0x20, 0x23, 0x26))):
			continue
		code = banks[bank]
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
				result["indirect_read_sites"] += int(reads)
				result["indirect_write_sites"] += int(writes)
			elif absolute:
				base = int(absolute.group(1), 16)
				index = absolute.group(2)
				if index:
					candidates = indexed_candidates(base)
					for kind, enabled in (("read", reads), ("write", writes)):
						if enabled:
							result[f"indexed_{kind}"].update(candidates)
							result[f"indexed_{kind}_sites"] += 1
				elif RAM_SIZE <= base <= RAM_END:
					for kind, enabled in (("read", reads), ("write", writes)):
						if enabled:
							result[f"direct_{kind}"].add(base)
							result[f"direct_{kind}_sites"] += 1
							result[f"direct_{kind}_refs"].append(
								(bank, bank * 0x4000 + local, pc, code[local], text, base,
								 parents.get(state)))

		if mnemonic in TERMINATORS:
			continue
		if mnemonic == "JMP" and operand.startswith("("):
			result["indirect_jumps"] += 1
			continue
		if mnemonic == "JMP" and absolute:
			target = int(absolute.group(1), 16)
			preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue(map_target(target, preferred), state, "JMP target")
			continue
		if mnemonic == "JSR" and absolute:
			target = int(absolute.group(1), 16)
			preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue(map_target(target, preferred), state, "JSR target")
			# JSR returns to the instruction after the call.
		elif mnemonic in BRANCHES:
			target = int(operand[1:], 16) if operand.startswith("$") else None
			if target is not None:
				preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
				enqueue(map_target(target, preferred), state, "conditional branch")

		next_pc = (pc + size) & 0xFFFF
		# Writes that may select a cartridge bank invalidate the current mapping for
		# following instructions. Explore every physical bank in that window.
		bank_targets = set()
		if writes and absolute:
			base = int(absolute.group(1), 16)
			bank_targets = ({(base + offset) & 0xFFFF for offset in range(256)}
				if absolute.group(2) else {base})
		bank_select = bool(is_four_in_one and writes and 0x8000 in bank_targets)
		bank_select |= bool(not is_four_in_one and bank_count >= 4 and
			writes and 0xC000 in bank_targets)
		if bank_select:
			result["bank_forks"] += 1
			enqueue(map_target(next_pc), state, "bank-select write")
		else:
			preferred = bank if (pc <= 0x9FFF) == (next_pc <= 0x9FFF) else None
			enqueue(map_target(next_pc, preferred), state,
				"JSR return" if mnemonic == "JSR" else "fall-through")

	result["states"] = len(visited)
	return result


def main():
	if len(sys.argv) != 2:
		print(f"usage: {Path(sys.argv[0]).name} DISASSEMBLY_DIRECTORY", file=sys.stderr)
		return 2
	paths = sorted(Path(sys.argv[1]).glob("*.asm"), key=lambda path: path.name.casefold())
	if not paths:
		print("no .asm listings found", file=sys.stderr)
		return 1
	results = [scan_game(path) for path in paths]
	all_direct_read = set().union(*(result["direct_read"] for result in results))
	all_direct_write = set().union(*(result["direct_write"] for result in results))
	all_indexed_read = set().union(*(result["indexed_read"] for result in results))
	all_indexed_write = set().union(*(result["indexed_write"] for result in results))
	print("# Reachable-code candidates for mirrored RAM accesses\n")
	print("The scan starts at the three cartridge header stubs and follows ordinary fall-through,")
	print("conditional branches, JSR/RTS, and direct JMP. Upper-window targets conservatively explore")
	print("available cartridge banks; writes to bank-select registers fork subsequent execution across")
	print("possible banks. This is an over-approximation, not a full CPU or bank-state emulator.\n")
	print("Only instructions reached by this control-flow walk are counted. Indirect jumps terminate that")
	print("path; runtime indirect data targets are counted separately. Embedded data reached by a bad or")
	print("computed control-flow edge can still be decoded as code.\n")
	print("| Game | Decoded instructions / visited bank-PC states | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Indirect JMPs | Bank-select sites |")
	print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
	for result in results:
		print(f"| {result['title']} | {result['instructions']} / {result['states']} | "
			f"{result['direct_read_sites']} / {ACCESS_REPORT.format_ranges(result['direct_read'])} | "
			f"{result['direct_write_sites']} / {ACCESS_REPORT.format_ranges(result['direct_write'])} | "
			f"{result['indexed_read_sites']} / {len(result['indexed_read'])} | "
			f"{result['indexed_write_sites']} / {len(result['indexed_write'])} | "
			f"{result['indirect_read_sites']} / {result['indirect_write_sites']} | "
			f"{result['indirect_jumps']} | {result['bank_forks']} |")
	print("\n## Corpus union\n")
	print(f"- Direct read aliases observed: {len(all_direct_read)} / 7168: "
		f"{ACCESS_REPORT.format_ranges(all_direct_read)}")
	print(f"- Direct write aliases observed: {len(all_direct_write)} / 7168: "
		f"{ACCESS_REPORT.format_ranges(all_direct_write)}")
	print(f"- Indexed read candidate aliases: {len(all_indexed_read)} / 7168.")
	print(f"- Indexed write candidate aliases: {len(all_indexed_write)} / 7168.")
	print("\nThe indexed union still covers all aliases because edges entering selectable upper banks are")
	print("expanded across possible bank contents; this does not mean every game accesses every address.")
	print("These results still need runtime trace confirmation before any mirror can be considered")
	print("available for special use.")
	print("\n## Direct absolute reference sites\n")
	print("The rows below record every reached instruction that directly names a mirror address.")
	print("ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.\n")
	print("| Game | Access | Mirror address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |")
	print("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")
	for result in results:
		for access, key in (("read", "direct_read_refs"), ("write", "direct_write_refs")):
			for bank, offset, pc, opcode, text, address, parent in result[key]:
				parent_state, edge = parent
				origin = "entry seed" if parent_state is None else f"${parent_state[1]:04X} ({edge})"
				print(f"| {result['title']} | {access} | ${address:04X} | {bank} | "
					f"${offset:06X} | ${pc:04X} | ${opcode:02X} | `{text}` | {origin} |")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
