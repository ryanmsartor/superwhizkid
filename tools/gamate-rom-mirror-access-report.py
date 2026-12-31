#!/usr/bin/env python3
# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Summarize possible cartridge accesses to mirrored Gamate RAM.

Input listings are linear sweeps from gamate-rom-disassemble.py. Results are
static operand candidates, not proof that an instruction executes or that a
candidate effective address is reached at runtime.
"""

import argparse
from pathlib import Path
import re
import sys


RAM_SIZE = 0x400
RAM_END = 0x1FFF
READS = {"ORA", "AND", "EOR", "ADC", "LDA", "CMP", "SBC", "LDY", "LDX", "CPY", "CPX", "BIT"}
WRITES = {"STA", "STX", "STY"}
READ_WRITES = {"ASL", "ROL", "LSR", "ROR", "INC", "DEC"}
ABSOLUTE = re.compile(r"\$([0-9A-F]{4})(?:,([XY]))?$")


def access_kinds(mnemonic):
	return (mnemonic in READS or mnemonic in READ_WRITES,
		mnemonic in WRITES or mnemonic in READ_WRITES)


def mirrored(address):
	return RAM_SIZE <= address <= RAM_END


def indexed_candidates(base):
	if base <= RAM_END:
		start = max(RAM_SIZE, base)
		end = min(RAM_END, base + 0xFF)
	elif base >= 0xFF00:
		start = RAM_SIZE
		end = min(RAM_END, (base + 0xFF) & 0xFFFF)
	else:
		return set()
	return set(range(start, end + 1)) if start <= end else set()


def parse_listing(path):
	lines = path.read_text(encoding="utf-8").splitlines()
	title = lines[0][2:] if lines and lines[0].startswith("; ") else path.stem
	result = {
		"title": title.removesuffix(".bin"),
		"direct_read": set(), "direct_write": set(),
		"indexed_read": set(), "indexed_write": set(),
		"direct_read_sites": 0, "direct_write_sites": 0,
		"indexed_read_sites": 0, "indexed_write_sites": 0,
		"indirect_read_sites": 0, "indirect_write_sites": 0,
	}
	for line in lines:
		if line.startswith(";"):
			continue
		parts = re.split(r" {2,}", line.rstrip())
		if len(parts) < 4 or not re.fullmatch(r"[0-9A-F]{6}", parts[0]):
			continue
		text = parts[-1]
		if text.startswith(".byte"):
			continue
		instruction = re.match(r"([A-Z]{2,3})\s*(.*)$", text)
		if not instruction:
			continue
		mnemonic, operand = instruction.groups()
		reads, writes = access_kinds(mnemonic)
		if not reads and not writes:
			continue
		operand = operand.strip()
		if operand.startswith("("):
			if reads:
				result["indirect_read_sites"] += 1
			if writes:
				result["indirect_write_sites"] += 1
			continue
		address = ABSOLUTE.fullmatch(operand)
		if not address:
			continue
		base = int(address.group(1), 16)
		index = address.group(2)
		if index:
			candidates = indexed_candidates(base)
			for kind, enabled in (("read", reads), ("write", writes)):
				if enabled:
					result[f"indexed_{kind}"].update(candidates)
					result[f"indexed_{kind}_sites"] += 1
		elif mirrored(base):
			for kind, enabled in (("read", reads), ("write", writes)):
				if enabled:
					result[f"direct_{kind}"].add(base)
					result[f"direct_{kind}_sites"] += 1
	return result


def format_addresses(addresses):
	if not addresses:
		return "—"
	return ", ".join(f"${address:04X}" for address in sorted(addresses))


def format_ranges(addresses):
	if not addresses:
		return "—"
	values = sorted(addresses)
	ranges = []
	start = previous = values[0]
	for address in values[1:]:
		if address == previous + 1:
			previous = address
			continue
		ranges.append((start, previous))
		start = previous = address
	ranges.append((start, previous))
	return ", ".join(f"${start:04X}" if start == end else f"${start:04X}-${end:04X}"
		for start, end in ranges)


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("listings", type=Path, help="directory of .asm listings")
	args = parser.parse_args()
	try:
		paths = sorted(args.listings.glob("*.asm"), key=lambda path: path.name.casefold())
		if not paths:
			parser.error(f"no .asm listings in {args.listings}")
		results = [parse_listing(path) for path in paths]
		all_direct_read = set().union(*(result["direct_read"] for result in results))
		all_direct_write = set().union(*(result["direct_write"] for result in results))
		all_indexed_read = set().union(*(result["indexed_read"] for result in results))
		all_indexed_write = set().union(*(result["indexed_write"] for result in results))
		all_candidate = all_direct_read | all_direct_write | all_indexed_read | all_indexed_write
		unseen = set(range(RAM_SIZE, RAM_END + 1)) - all_candidate

		print("# Possible cartridge accesses to mirrored RAM")
		print("\nStatic linear-sweep scan of the generated cartridge disassemblies. A row records operand-level")
		print("candidates; it does not establish code reachability, actual index values, or indirect pointer")
		print("targets. RAM is physically `$0000-$03FF`, mirrored through `$1FFF`; these are the seven")
		print("higher aliases `$0400-$1FFF`. Addresses in each row are CPU-visible alias addresses.\n")
		print("`Direct` reports memory-access instruction sites and distinct absolute alias addresses. `Indexed")
		print("candidate aliases` is the union of possible effective addresses for 8-bit X/Y over every absolute")
		print("indexed site. `Indirect` reports indexed-indirect/indirect-indexed accesses with runtime targets.\n")
		print("| Game | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidate aliases | Indexed write sites / candidate aliases | Indirect reads / writes |")
		print("| --- | ---: | ---: | ---: | ---: | ---: |")
		for result in results:
			print(f"| {result['title']} | {result['direct_read_sites']} / {len(result['direct_read'])} | "
				f"{result['direct_write_sites']} / {len(result['direct_write'])} | "
				f"{result['indexed_read_sites']} / {len(result['indexed_read'])} | "
				f"{result['indexed_write_sites']} / {len(result['indexed_write'])} | "
				f"{result['indirect_read_sites']} / {result['indirect_write_sites']} |")
		print("\n## Corpus union\n")
		print(f"- Direct absolute read aliases: {len(all_direct_read)} of {RAM_END + 1 - RAM_SIZE}.")
		print(f"- Direct absolute write aliases: {len(all_direct_write)} of {RAM_END + 1 - RAM_SIZE}.")
		print(f"- Indexed read candidate aliases: {len(all_indexed_read)} of {RAM_END + 1 - RAM_SIZE}.")
		print(f"- Indexed write candidate aliases: {len(all_indexed_write)} of {RAM_END + 1 - RAM_SIZE}.")
		print(f"- Aliases with no direct or indexed operand candidate in these listings: {len(unseen)}.")
		print("\nThese counts are useful for prioritizing trace checks, not for declaring addresses safe to")
		print("reclaim. Data bytes can decode as instructions in a linear sweep, indirect targets are unknown,")
		print("and unexecuted or dynamically constructed accesses remain possible.")
		print("\nA reachable-code follow-up, including caller-specific BIOS pointer and `$F012` descriptor")
		print("analysis, is in [ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md).")
		return 0
	except OSError as error:
		print(error, file=sys.stderr)
		return 1


if __name__ == "__main__":
	raise SystemExit(main())
