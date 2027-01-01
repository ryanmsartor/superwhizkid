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
ZERO_PAGE = re.compile(r"\$([0-9A-F]{2})(?:,([XY]))?$")
DEFAULT_ADDRESSES = frozenset(range(RAM_SIZE, RAM_END + 1))


def parse_address_range(text):
	"""Parse a hexadecimal address or inclusive START-END range."""
	try:
		parts = text.split("-")
		if len(parts) not in (1, 2):
			raise ValueError
		values = [int(part.removeprefix("$").removeprefix("0x"), 16) for part in parts]
		start, end = values[0], values[-1]
		if not 0 <= start <= end <= 0xffff:
			raise ValueError
		return start, end
	except ValueError:
		raise argparse.ArgumentTypeError("expected hex address or inclusive START-END within 0000-FFFF")


def selected_addresses(ranges):
	return frozenset(address for start, end in ranges for address in range(start, end + 1))


def display_titles(results):
	"""Drop catalog metadata while retaining Alt and any needed disambiguation."""
	def shorten(title):
		return re.sub(r"\s*\(([^()]*)\)",
			lambda match: " (Alt)" if match.group(1).casefold() == "alt" else "", title).strip()
	short = {result["title"]: shorten(result["title"]) for result in results}
	counts = {}
	for title in short.values():
		counts[title.casefold()] = counts.get(title.casefold(), 0) + 1
	return {title: value if value and counts[value.casefold()] == 1 else title
		for title, value in short.items()}


def access_kinds(mnemonic):
	return (mnemonic in READS or mnemonic in READ_WRITES,
		mnemonic in WRITES or mnemonic in READ_WRITES)


def mirrored(address):
	return RAM_SIZE <= address <= RAM_END


def indexed_candidates(base, addresses=DEFAULT_ADDRESSES, zero_page=False):
	mask = 0xff if zero_page else 0xffff
	return {(base + offset) & mask for offset in range(256)} & addresses


def parse_listing(path, addresses=DEFAULT_ADDRESSES):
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
		address = ABSOLUTE.fullmatch(operand) or ZERO_PAGE.fullmatch(operand)
		if not address:
			continue
		base = int(address.group(1), 16)
		index = address.group(2)
		if index:
			candidates = indexed_candidates(base, addresses, bool(ZERO_PAGE.fullmatch(operand)))
			for kind, enabled in (("read", reads), ("write", writes)):
				if enabled:
					result[f"indexed_{kind}"].update(candidates)
					result[f"indexed_{kind}_sites"] += 1
		elif base in addresses:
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
	parser.add_argument("--range", action="append", type=parse_address_range, dest="ranges",
		help="inclusive hexadecimal address or START-END; repeat for multiple ranges (default 0400-1FFF)")
	args = parser.parse_args()
	addresses = selected_addresses(args.ranges) if args.ranges else DEFAULT_ADDRESSES
	try:
		paths = sorted(args.listings.glob("*.asm"), key=lambda path: path.name.casefold())
		if not paths:
			parser.error(f"no .asm listings in {args.listings}")
		results = [parse_listing(path, addresses) for path in paths]
		titles = display_titles(results)
		all_direct_read = set().union(*(result["direct_read"] for result in results))
		all_direct_write = set().union(*(result["direct_write"] for result in results))
		all_indexed_read = set().union(*(result["indexed_read"] for result in results))
		all_indexed_write = set().union(*(result["indexed_write"] for result in results))
		all_candidate = all_direct_read | all_direct_write | all_indexed_read | all_indexed_write
		unseen = addresses - all_candidate

		print("# Possible cartridge accesses to mirrored RAM" if addresses == DEFAULT_ADDRESSES
			else "# Possible cartridge accesses to selected addresses")
		print("\nRange selection and limitations are described in [ROM_ADDRESS_ACCESS_ANALYSIS.md]"
			"(ROM_ADDRESS_ACCESS_ANALYSIS.md).")
		print("\nStatic linear-sweep scan of the generated cartridge disassemblies. A row records operand-level")
		print("candidates; it does not establish code reachability, actual index values, or indirect pointer")
		print(f"targets. Selected CPU addresses: {format_ranges(addresses)}.\n")
		print("`Direct` reports memory-access instruction sites and distinct selected addresses. `Indexed")
		print("candidates` is the union of possible effective addresses for 8-bit X/Y over absolute and")
		print("zero-page indexed sites. `Indirect` reports pointer accesses whose targets are not resolved.\n")
		print("| Game | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidate aliases | Indexed write sites / candidate aliases | Indirect reads / writes |")
		print("| --- | ---: | ---: | ---: | ---: | ---: |")
		for result in results:
			print(f"| {titles[result['title']]} | {result['direct_read_sites']} / {len(result['direct_read'])} | "
				f"{result['direct_write_sites']} / {len(result['direct_write'])} | "
				f"{result['indexed_read_sites']} / {len(result['indexed_read'])} | "
				f"{result['indexed_write_sites']} / {len(result['indexed_write'])} | "
				f"{result['indirect_read_sites']} / {result['indirect_write_sites']} |")
		print("\n## Corpus union\n")
		print(f"- Direct read addresses: {len(all_direct_read)} of {len(addresses)}.")
		print(f"- Direct write addresses: {len(all_direct_write)} of {len(addresses)}.")
		print(f"- Indexed read candidate addresses: {len(all_indexed_read)} of {len(addresses)}.")
		print(f"- Indexed write candidate addresses: {len(all_indexed_write)} of {len(addresses)}.")
		print(f"- Addresses with no direct or indexed operand candidate in these listings: {len(unseen)}.")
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
