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
BIOS_SERVICE_SLOTS = {0xF000 + index * 3 for index in range(18)}
BIOS_GRAPHICS_SLOTS = {0xF012, 0xF015, 0xF018, 0xF01B, 0xF01E, 0xF021, 0xF027}
BIOS_POINTER_SLOTS = {0xF012, 0xF015, 0xF018, 0xF01B, 0xF01E, 0xF021}
ZERO_PAGE = re.compile(r"\$([0-9A-F]{2})(?:,([XY]))?$")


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


def scan_game(path):
	banks, data_offsets = load_banks(path)
	bank_count = max(banks, default=-1) + 1
	is_four_in_one = "4-in-1" in path.name.casefold()
	result = {
		"title": path.read_text(encoding="utf-8").splitlines()[0][2:].removesuffix(".bin"),
		"instructions": 0, "direct_read": set(), "direct_write": set(),
		"indexed_read": set(), "indexed_write": set(),
		"direct_read_sites": set(), "direct_write_sites": set(),
		"direct_read_refs": [], "direct_write_refs": [],
		"indexed_read_sites": set(), "indexed_write_sites": set(),
		"indirect_read_sites": set(), "indirect_write_sites": set(),
		"indirect_jumps": set(), "bank_forks": set(),
		"bios_calls": {}, "bios_ram_pointer_reads": [], "bios_pointer_args": [],
		"f012_descriptors": [], "reachable_code": set(),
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

	queue = deque()
	parents = {}
	for address in (0x6020, 0x6023, 0x6026):
		state = (0, address, 0, 0, None, None, None, None, None)
		queue.append(state)
		parents[state] = (None, "header stub seed")

	def enqueue(targets, source, edge):
		for state in targets:
			parents.setdefault(state, (source, edge))
			queue.append(state)

	visited = set()
	while queue:
		(bank, pc, lower_bank, upper_bank, accumulator, x_value, y_value,
		 pointer_low, pointer_high) = queue.popleft()
		state = (bank, pc, lower_bank, upper_bank, accumulator, x_value, y_value,
			pointer_low, pointer_high)
		if state in visited:
			continue
		visited.add(state)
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
			elif absolute:
				base = int(absolute.group(1), 16)
				index = absolute.group(2)
				if index:
					index_value = x_value if index == "X" else y_value
					if index_value is None:
						candidates = indexed_candidates(base)
					else:
						effective = (base + index_value) & 0xFFFF
						candidates = {effective} if RAM_SIZE <= effective <= RAM_END else set()
					for kind, enabled in (("read", reads), ("write", writes)):
						if enabled:
							result[f"indexed_{kind}"].update(candidates)
							result[f"indexed_{kind}_sites"].add(
								(bank, bank * 0x4000 + local, pc, code[local]))
				elif RAM_SIZE <= base <= RAM_END:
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
		elif mnemonic in {"PLA", "ADC", "SBC", "AND", "ORA", "EOR"} or (
			mnemonic in {"ASL", "LSR", "ROL", "ROR"} and operand == "A"):
			next_a = None
		if mnemonic in {"INX", "DEX"}:
			# Loop counters create many path-specific values but rarely establish a
			# useful bank constant; treating them as unknown keeps the analysis finite.
			next_x = None
		elif mnemonic == "TSX":
			next_x = None
		if mnemonic in {"INY", "DEY"}:
			next_y = None
		next_pointer_low, next_pointer_high = pointer_low, pointer_high
		zero_page = ZERO_PAGE.fullmatch(operand)
		if writes and (zero_page or (absolute and not absolute.group(2))):
			zp = int(zero_page.group(1), 16) if zero_page else int(absolute.group(1), 16)
			if zero_page and zero_page.group(2):
				next_pointer_low = next_pointer_high = None
			elif zp == 0:
				next_pointer_low = next_a if mnemonic == "STA" else None
			elif zp == 1:
				next_pointer_high = next_a if mnemonic == "STA" else None

		if mnemonic == "JMP" and operand.startswith("("):
			result["indirect_jumps"].add((bank, bank * 0x4000 + local, pc, code[local]))
			continue
		if mnemonic == "JMP" and absolute:
			target = int(absolute.group(1), 16)
			preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high) for mapped in
				map_target(target, lower_bank, upper_bank, preferred)], state, "JMP target")
			continue
		if mnemonic == "JSR" and absolute:
			target = int(absolute.group(1), 16)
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
								(bank, pc, source_bank, pointer, width))
					if RAM_SIZE <= pointer <= RAM_END:
						result["bios_ram_pointer_reads"].append(
							(target, pointer, bank, bank * 0x4000 + local, pc))
			preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
			enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high) for mapped in
				map_target(target, lower_bank, upper_bank, preferred)], state, "JSR target")
			# JSR returns to the instruction after the call.
		elif mnemonic in BRANCHES:
			target = int(operand[1:], 16) if operand.startswith("$") else None
			if target is not None:
				preferred = bank if (pc <= 0x9FFF) == (target <= 0x9FFF) else None
				enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high) for mapped in
					map_target(target, lower_bank, upper_bank, preferred)], state, "conditional branch")

		next_pc = (pc + size) & 0xFFFF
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
			bank_select_lower |= is_four_in_one
			bank_select_upper |= is_four_in_one or bank_count >= 4
		if bank_select_lower or bank_select_upper:
			register_value = (next_a if mnemonic == "STA" else
				next_x if mnemonic == "STX" else next_y if mnemonic == "STY" else None)
			selected = None if register_value is None else register_value % bank_count
			if bank_select_lower:
				lower_bank = selected
			if bank_select_upper:
				upper_bank = selected
			result["bank_forks"].add((bank, bank * 0x4000 + local, pc, code[local]))
			preferred = None if (bank_select_lower or bank_select_upper) else (
				bank if (pc <= 0x9FFF) == (next_pc <= 0x9FFF) else None)
		mapped_next = map_target(next_pc, lower_bank, upper_bank, preferred)
		if mnemonic == "JSR":
			next_a = next_x = next_y = None
			next_pointer_low = next_pointer_high = None
		enqueue([(*mapped, next_a, next_x, next_y, next_pointer_low, next_pointer_high)
			for mapped in mapped_next], state,
			"bank-select write" if (bank_select_lower or bank_select_upper) else
			"JSR return" if mnemonic == "JSR" else "fall-through")

	descriptor_results = []
	for bank, pc, source_bank, pointer, width in result["f012_descriptors"]:
		page = pointer & 0xFF00
		selector_count = width if width else 256
		descriptor_offsets = {0}
		descriptor_offsets.update((1 + index) & 0xFF for index in range(selector_count))
		base = 0x6000 if pointer <= 0x9FFF else 0xA000
		positions = {(source_bank, (page | ((pointer + offset) & 0xFF)) - base)
			for offset in descriptor_offsets}
		descriptor_results.append((bank, pc, source_bank, pointer, width,
			len(positions & result["reachable_code"])))
	result["f012_descriptors"] = descriptor_results
	result["bios_pointer_args"] = sorted(set(result["bios_pointer_args"]))
	result["bios_ram_pointer_reads"] = sorted(set(result["bios_ram_pointer_reads"]))
	result["f012_descriptors"] = sorted(set(result["f012_descriptors"]))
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
	print("The BIOS pointer summary follows exact immediate-byte values stored in `$00-$01` at reached")
	print("calls to pointer-taking graphics services. It does not model secondary pointers such as the")
	print("second `$F015` source at `$02-$03`. A resolved pointer identifies only an input start;")
	print("service-readable envelopes are never treated as exclusive data blocks.\n")
	print("| Game | Decoded instruction states / visited abstract states | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Graphics BIOS call sites | Indirect JMPs | Bank-select sites |")
	print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |")
	for result in results:
		graphics_calls = ", ".join(f"${slot:04X}×{len(result['bios_calls'][slot])}"
			for slot in sorted(BIOS_GRAPHICS_SLOTS) if slot in result["bios_calls"]) or "—"
		print(f"| {result['title']} | {result['instructions']} / {result['states']} | "
			f"{len(result['direct_read_sites'])} / {ACCESS_REPORT.format_ranges(result['direct_read'])} | "
			f"{len(result['direct_write_sites'])} / {ACCESS_REPORT.format_ranges(result['direct_write'])} | "
			f"{len(result['indexed_read_sites'])} / {len(result['indexed_read'])} | "
			f"{len(result['indexed_write_sites'])} / {len(result['indexed_write'])} | "
			f"{len(result['indirect_read_sites'])} / {len(result['indirect_write_sites'])} | "
			f"{graphics_calls} | {len(result['indirect_jumps'])} | {len(result['bank_forks'])} |")
	print("\n## Corpus union\n")
	print(f"- Direct read aliases observed: {len(all_direct_read)} / 7168: "
		f"{ACCESS_REPORT.format_ranges(all_direct_read)}")
	print(f"- Direct write aliases observed: {len(all_direct_write)} / 7168: "
		f"{ACCESS_REPORT.format_ranges(all_direct_write)}")
	print(f"- Indexed read candidate aliases: {len(all_indexed_read)} / 7168.")
	print(f"- Indexed write candidate aliases: {len(all_indexed_write)} / 7168.")
	graphics_call_counts = {slot: sum(len(result["bios_calls"].get(slot, ())) for result in results)
		for slot in sorted(BIOS_GRAPHICS_SLOTS)}
	print("- Reachable graphics-service call sites: " + ", ".join(
		f"${slot:04X}={count}" for slot, count in graphics_call_counts.items()))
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
	print(f"- Resolved `$00-$01` pointers targeting mirrored RAM: {len(pointer_refs)} pairs")
	print("  (requires exact immediate-byte flow into both `$00` and `$01`; unknown pointers are not counted).")
	print("- Resolved pointer targets by region: " + ", ".join((
		f"cartridge ROM={sum(0x6000 <= p <= 0xDFFF for _, p in all_pointer_args)}",
		f"mirrored RAM={sum(RAM_SIZE <= p <= RAM_END for _, p in all_pointer_args)}",
		f"canonical RAM={sum(p < RAM_SIZE for _, p in all_pointer_args)}",
		f"other={sum(not (p < RAM_SIZE or RAM_SIZE <= p <= RAM_END or 0x6000 <= p <= 0xDFFF) for _, p in all_pointer_args)}")))
	print(f"- `$F012` ROM descriptors resolved from their width byte: {len(f012_descriptors)} call-site/pointer pairs")
	print(f"- Resolved `$F012` descriptor spans intersecting reachable code: {len(f012_overlaps)}")
	print(f"\nIndexed candidates cover {len(all_indexed_read)} read and "
		f"{len(all_indexed_write)} write aliases. Remaining uncertainty comes from unknown index")
	print("values, computed indirect targets, and mapper values that cannot be resolved statically.")
	print("These results still need runtime trace confirmation before any mirror can be considered")
	print("available for special use.")
	if f012_overlaps:
		print("\n## `$F012` descriptor spans that also contain reachable code\n")
		print("For each resolved ROM pointer, the first byte gives the tile count and the following")
		print("selector bytes use the service's 8-bit pointer indexing. Width zero reads 256 selectors")
		print("and wraps to the width byte. The table shows only spans with at least one byte also decoded")
		print("on a reached code path; it demonstrates why a service-readable span cannot be blanket-ruled")
		print("out as data. It does not prove runtime execution order or exclude other kinds of overlap.\n")
		print("| Game | Call ROM bank | Call CPU PC | Descriptor ROM bank | Pointer | Width | Reached code bytes in descriptor |")
		print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
		for title, call_bank, pc, source_bank, pointer, width, overlap in sorted(f012_overlaps):
			print(f"| {title} | {call_bank} | ${pc:04X} | {source_bank} | ${pointer:04X} | "
				f"{width} | {overlap} |")
	if pointer_refs:
		print("\n## Resolved graphics-service pointer arguments in mirrored RAM\n")
		print("These rows identify a service pointer, not the complete read extent. The source formats and")
		print("length controls differ by service; callers may also use the same span for code or other data.")
		print("A resolved pointer therefore establishes a possible read at that address, while an unresolved")
		print("pointer remains unknown. No span is excluded from code discovery by this evidence.\n")
		print("| Game | BIOS service | Pointer | ROM bank | ROM offset | CPU PC |")
		print("| --- | ---: | ---: | ---: | ---: | ---: |")
		for title, slot, pointer, bank, offset, pc in sorted(pointer_refs):
			print(f"| {title} | ${slot:04X} | ${pointer:04X} | {bank} | ${offset:06X} | ${pc:04X} |")
	print("\n## Direct absolute reference sites\n")
	print("The rows below record every reached instruction that directly names a mirror address.")
	print("ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.\n")
	print("| Game | Access | Mirror address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |")
	print("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")
	for result in results:
		for access, key in (("read", "direct_read_refs"), ("write", "direct_write_refs")):
			unique_refs = {}
			for bank, offset, pc, opcode, text, address, parent in result[key]:
				unique_refs.setdefault((bank, offset, pc, opcode, text, address), parent)
			for (bank, offset, pc, opcode, text, address), parent in unique_refs.items():
				parent_state, edge = parent
				origin = "entry seed" if parent_state is None else f"${parent_state[1]:04X} ({edge})"
				print(f"| {result['title']} | {access} | ${address:04X} | {bank} | "
					f"${offset:06X} | ${pc:04X} | ${opcode:02X} | `{text}` | {origin} |")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
