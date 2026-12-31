#!/usr/bin/env python3
# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Write linear 65CX02/6502-style listings for Gamate cartridge images.

This is a byte-oriented first pass: it does not infer code/data boundaries or
bank-switch state. Each 16 KiB ROM bank is listed with its physical ROM offset
and the corresponding lower ($6000) or upper ($A000) bank window address.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys


BANK_SIZE = 0x4000
HEADER = b"COPYRIGHT BIT CORPORATION"
KNOWN_DATA_BLOCKS = [
	(0x0000, 0x001F, "cartridge header"),
]

# mnemonic, addressing mode; None denotes an unsupported/undefined opcode.
OPS = [None] * 256


def define(codes, mnemonic, mode="imp"):
	for code in codes.split():
		OPS[int(code, 16)] = (mnemonic, mode)


define("00", "BRK")
for mnemonic, codes, mode in [
	("ORA", "01 05 09 0D 11 15 19 1D", "mixed"),
	("ASL", "06 0A 0E 16 1E", "mixed"),
	("BPL", "10", "rel"), ("CLC", "18", "imp"),
	("AND", "21 25 29 2D 31 35 39 3D", "mixed"),
	("BIT", "24 2C", "mixed"), ("ROL", "26 2A 2E 36 3E", "mixed"),
	("BMI", "30", "rel"), ("SEC", "38", "imp"),
	("EOR", "41 45 49 4D 51 55 59 5D", "mixed"),
	("LSR", "46 4A 4E 56 5E", "mixed"),
	("BVC", "50", "rel"), ("CLI", "58", "imp"),
	("ADC", "61 65 69 6D 71 75 79 7D", "mixed"),
	("ROR", "66 6A 6E 76 7E", "mixed"),
	("BVS", "70", "rel"), ("SEI", "78", "imp"),
	("STA", "81 85 8D 91 95 99 9D", "mixed"),
	("STY", "84 8C 94", "mixed"), ("STX", "86 8E 96", "mixed"),
	("DEY", "88", "imp"), ("TXA", "8A", "imp"),
	("BCC", "90", "rel"), ("TYA", "98", "imp"), ("TXS", "9A", "imp"),
	("LDY", "A0 A4 AC B4 BC", "mixed"),
	("LDA", "A1 A5 A9 AD B1 B5 B9 BD", "mixed"),
	("LDX", "A2 A6 AE B6 BE", "mixed"),
	("TAY", "A8", "imp"), ("TAX", "AA", "imp"),
	("BCS", "B0", "rel"), ("CLV", "B8", "imp"), ("TSX", "BA", "imp"),
	("CPY", "C0 C4 CC", "mixed"),
	("CMP", "C1 C5 C9 CD D1 D5 D9 DD", "mixed"),
	("DEC", "C6 CE D6 DE", "mixed"), ("INY", "C8", "imp"),
	("DEX", "CA", "imp"), ("BNE", "D0", "rel"), ("CLD", "D8", "imp"),
	("CPX", "E0 E4 EC", "mixed"),
	("SBC", "E1 E5 E9 ED F1 F5 F9 FD", "mixed"),
	("INC", "E6 EE F6 FE", "mixed"), ("INX", "E8", "imp"),
	("NOP", "EA", "imp"), ("BEQ", "F0", "rel"), ("SED", "F8", "imp"),
]:
	define(codes, mnemonic, mode)
for code, mnemonic in [(0x08, "PHP"), (0x28, "PLP"), (0x40, "RTI"),
		(0x48, "PHA"), (0x60, "RTS"), (0x68, "PLA")]:
	OPS[code] = (mnemonic, "imp")
OPS[0x20] = ("JSR", "abs")
OPS[0x4C] = ("JMP", "abs")
OPS[0x6C] = ("JMP", "ind")

THREE_BYTE = {0x0D, 0x0E, 0x19, 0x1D, 0x1E, 0x2C, 0x2D, 0x2E, 0x39,
	0x3D, 0x3E, 0x4C, 0x4D, 0x4E, 0x59, 0x5D, 0x5E, 0x6C, 0x6D,
	0x6E, 0x79, 0x7D, 0x7E, 0x8C, 0x8D, 0x8E, 0x99, 0x9D, 0xAC,
	0xAD, 0xAE, 0xB9, 0xBC, 0xBD, 0xBE, 0xCC, 0xCD, 0xCE, 0xD9,
	0xDD, 0xDE, 0xEC, 0xED, 0xEE, 0xF9, 0xFD, 0xFE, 0x20}


def instruction(data, offset, cpu_address):
	opcode = data[offset]
	entry = OPS[opcode]
	if entry is None:
		return 1, f".byte ${opcode:02X} ; undefined"
	mnemonic, mode = entry
	if mode == "imp":
		return 1, mnemonic

	lo = data[offset + 1] if offset + 1 < len(data) else 0
	hi = data[offset + 2] if offset + 2 < len(data) else 0
	if opcode == 0x0A or opcode in (0x2A, 0x4A, 0x6A):
		return 1, f"{mnemonic} A"

	# Explicit opcode groups retain the familiar addressing notation.
	if opcode in (0x01, 0x21, 0x41, 0x61, 0x81, 0xA1, 0xC1, 0xE1):
		operand = f"(${lo:02X},X)"
	elif opcode in (0x11, 0x31, 0x51, 0x71, 0x91, 0xB1, 0xD1, 0xF1):
		operand = f"(${lo:02X}),Y"
	elif opcode in (0x09, 0x29, 0x49, 0x69, 0xA0, 0xA2, 0xA9, 0xC0, 0xC9, 0xE0, 0xE9):
		operand = f"#${lo:02X}"
	elif mode == "rel":
		operand = f"${(cpu_address + 2 + (lo if lo < 128 else lo - 256)) & 0xFFFF:04X}"
	elif opcode == 0x6C:
		operand = f"(${lo | (hi << 8):04X})"
	elif opcode in (0x0D, 0x2C, 0x2D, 0x4D, 0x6D, 0x8C, 0x8D, 0x8E, 0xAC, 0xAD, 0xAE, 0xCC, 0xCD, 0xEC, 0xED, 0x20, 0x4C):
		operand = f"${lo | (hi << 8):04X}"
	else:
		operand = f"${lo:02X}"
		if opcode in (0x15, 0x35, 0x55, 0x75, 0x95, 0xB5, 0xD5, 0xF5, 0x94, 0xB4, 0xD6, 0xF6):
			operand += ",X"
		elif opcode in (0x96, 0xB6):
			operand += ",Y"
		elif opcode in (0x19, 0x39, 0x59, 0x79, 0x99, 0xB9, 0xD9, 0xF9, 0xBE):
			operand = f"${lo | (hi << 8):04X},Y"
		elif opcode in (0x1D, 0x3D, 0x5D, 0x7D, 0x9D, 0xBD, 0xDD, 0xFD, 0xBC, 0x1E, 0x3E, 0x5E, 0x7E, 0xDE, 0xFE):
			operand = f"${lo | (hi << 8):04X},X"
		elif opcode in (0x0E, 0x2E, 0x4E, 0x6E, 0xCE, 0xEE):
			operand = f"${lo | (hi << 8):04X}"
	return (3 if opcode in THREE_BYTE else 2), f"{mnemonic} {operand}"


def safe_name(name):
	return re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._") or "cartridge"


@dataclass(frozen=True)
class DataBlock:
	start: int
	end: int
	label: str


def parse_data_block(value):
	"""Parse an inclusive ROM range as START:END[:LABEL]."""
	parts = value.split(":", 2)
	if len(parts) < 2:
		raise argparse.ArgumentTypeError("expected START:END[:LABEL]")
	try:
		start, end = (int(part, 0) for part in parts[:2])
	except ValueError as error:
		raise argparse.ArgumentTypeError("START and END must be integers (use 0x for hex)") from error
	if start < 0 or end < start:
		raise argparse.ArgumentTypeError("data block must have a nonnegative START <= END")
	label = parts[2] if len(parts) == 3 and parts[2] else "known data"
	return DataBlock(start, end, label)


def data_block_at(blocks, offset):
	return next((block for block in blocks if block.start <= offset <= block.end), None)


def main():
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("input", type=Path, help="cartridge file or directory")
	parser.add_argument("output", type=Path, help="shared output directory")
	parser.add_argument("--data-block", action="append", type=parse_data_block, default=[],
		metavar="START:END[:LABEL]",
		help="render an inclusive ROM offset range as bytes; may be repeated")
	args = parser.parse_args()
	paths = sorted((p for p in (args.input.iterdir() if args.input.is_dir() else [args.input])
			if p.is_file() and p.suffix.lower() == ".bin"), key=lambda p: p.name.casefold())
	args.output.mkdir(parents=True, exist_ok=True)
	count = 0
	try:
		for path in paths:
			data = path.read_bytes()
			if len(data) < 0x1000 or data[5:30] != HEADER:
				continue
			blocks = [DataBlock(*block) for block in KNOWN_DATA_BLOCKS] + args.data_block
			component_bases = [base for base in (0, 0x8000, 0x10000, 0x18000)
				if data[base + 5:base + 30] == HEADER and base + 0x20 < len(data)]
			if len(component_bases) == 4:
				for base in component_bases[1:]:
					blocks.append(DataBlock(base, base + 0x1F, "4-in-1 component header"))
			blocks.sort(key=lambda block: block.start)
			for previous, current in zip(blocks, blocks[1:]):
				if current.start <= previous.end:
					parser.error(f"overlapping data blocks in {path.name}: "
						f"{previous.label} and {current.label}")
			output = args.output / f"{safe_name(path.name)}.asm"
			with output.open("w", encoding="utf-8", newline="\n") as stream:
				stream.write(f"; {path.name}\n; Size: {len(data)} bytes\n")
				stream.write("; Linear sweep only; code/data and bank-switch state are not inferred.\n")
				stream.write("; Each 16 KiB bank is shown in its physical lower ($6000) or upper ($A000) window.\n\n")
				for bank_start in range(0, len(data), BANK_SIZE):
					bank = data[bank_start:bank_start + BANK_SIZE]
					window = 0x6000 if (bank_start // BANK_SIZE) % 2 == 0 else 0xA000
					stream.write(f"; ROM bank {bank_start // BANK_SIZE}, offset ${bank_start:06X}-${bank_start + len(bank) - 1:06X}\n")
					i = 0
					while i < len(bank):
						absolute_offset = bank_start + i
						block = data_block_at(blocks, absolute_offset)
						if block:
							stream.write(f"; DATA: {block.label}\n")
							while i < len(bank) and bank_start + i <= block.end:
								line_start = i
								line_end = min(i + 8, len(bank), block.end - bank_start + 1)
								values = bank[line_start:line_end]
								byte_list = ", ".join(f"${value:02X}" for value in values)
								stream.write(f"{bank_start + line_start:06X}  {window + line_start:04X}  {' '.join(f'{x:02X}' for x in values):<23}  .byte {byte_list}\n")
								i = line_end
							continue
						addr = window + i
						size, text = instruction(data, bank_start + i, addr)
						size = min(size, len(bank) - i)
						raw = " ".join(f"{x:02X}" for x in bank[i:i + size])
						stream.write(f"{bank_start + i:06X}  {addr:04X}  {raw:<8}  {text}\n")
						i += size
			count += 1
		print(f"Wrote {count} cartridge listings to {args.output}")
		return 0
	except OSError as error:
		print(error, file=sys.stderr)
		return 1


if __name__ == "__main__":
	raise SystemExit(main())
