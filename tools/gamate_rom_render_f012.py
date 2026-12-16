#!/usr/bin/env python3
# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""Render the cartridge glyphs addressable through Gamate BIOS service $F012."""

import argparse
from pathlib import Path
import re
import sys

try:
	from PIL import Image, ImageDraw, ImageFont
except ImportError:
	print("error: this tool requires Pillow (the PIL Python package)", file=sys.stderr)
	sys.exit(2)


BANK_SIZE = 0x4000
COMPONENT_SIZE = 0x8000
FOUR_IN_ONE_SIZE = 4 * COMPONENT_SIZE
COPYRIGHT = b"COPYRIGHT BIT CORPORATION"
FONT = ImageFont.load_default()

SCALE = 4
COLUMNS = 16
CELL_WIDTH = 64
CELL_HEIGHT = 58
MARGIN = 8
GRID_TOP = 50
BACKGROUND = (250, 250, 250)
INK = (104, 104, 104)  # LCD shade 2: F012's first plane is plane 1.
TEXT = (24, 24, 24)
RULE = (160, 160, 160)


def is_cartridge(data):
	return len(data) >= 0x2000 and data[5:0x1E] == COPYRIGHT


def is_four_in_one(data):
	"""Match the core's observed four-component 4-in-1 identification rule."""
	if len(data) != FOUR_IN_ONE_SIZE:
		return False
	for component in range(4):
		start = component * COMPONENT_SIZE
		if data[start + 5:start + 0x1E] != COPYRIGHT:
			return False
		stored = data[start] | (data[start + 1] << 8)
		checksum = sum(data[start + 0x1000:start + 0x2000]) & 0xFFFF
		if checksum != stored:
			return False
	return True


def f012_glyph_address(selector):
	"""Return the CPU address of the first byte of this selector's 8-row glyph."""
	if selector <= 0x20:
		base, index = 0x6021, 1
	elif selector <= 0x40:
		base = 0x6021
		index = ((selector - 0x2F) & 0x1F) + 1
	elif selector <= 0x60:
		base = 0x6079
		index = ((selector - 1) & 0x1F) + 1
	else:
		base = 0x6149
		index = ((selector - 1) & 0x1F) + 1
	return base + 8 * index


def rom_offset(cpu_address, rom_size, bank=None):
	"""Map F012's $6000-window read into a cartridge image offset."""
	window_offset = cpu_address - 0x6000
	if bank is not None:
		return bank * BANK_SIZE + window_offset
	# Plain images map at $6000; larger ordinary images fix bank zero there.
	return window_offset % rom_size


def safe_stem(name):
	stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._")
	return stem or "cartridge"


def text_width(draw, text):
	left, _, right, _ = draw.textbbox((0, 0), text, font=FONT)
	return right - left


def render_atlas(data, title, mapper, bank=None):
	width = MARGIN * 2 + COLUMNS * CELL_WIDTH
	height = GRID_TOP + 16 * CELL_HEIGHT + MARGIN
	image = Image.new("RGB", (width, height), BACKGROUND)
	draw = ImageDraw.Draw(image)

	if bank is None:
		mapping = "fixed $6000 window"
	else:
		mapping = f"4-in-1 lower bank {bank} ($6000-$9FFF)"
	header = f"F012 glyph selectors | {mapper} | {mapping}"
	draw.text((MARGIN, 6), title, fill=TEXT, font=FONT)
	draw.text((MARGIN, 22), header, fill=TEXT, font=FONT)
	draw.line((MARGIN, 40, width - MARGIN, 40), fill=RULE)

	for selector in range(256):
		address = f012_glyph_address(selector)
		offset = rom_offset(address, len(data), bank)
		if offset + 8 > len(data):
			raise ValueError(
				f"glyph at CPU ${address:04X} maps outside ROM (offset ${offset:X})")
		col, row = selector % COLUMNS, selector // COLUMNS
		cell_x = MARGIN + col * CELL_WIDTH
		cell_y = GRID_TOP + row * CELL_HEIGHT
		glyph_x = cell_x + (CELL_WIDTH - 8 * SCALE) // 2
		for glyph_row in range(8):
			value = data[offset + glyph_row]
			for bit in range(8):
				if value & (0x80 >> bit):
					x0 = glyph_x + bit * SCALE
					y0 = cell_y + glyph_row * SCALE
					draw.rectangle((x0, y0, x0 + SCALE - 1, y0 + SCALE - 1), fill=INK)

		selector_label = f"{selector:02X}"
		address_label = f"${address:04X}"
		draw.text((cell_x + (CELL_WIDTH - text_width(draw, selector_label)) // 2,
			cell_y + 34), selector_label, fill=TEXT, font=FONT)
		draw.text((cell_x + (CELL_WIDTH - text_width(draw, address_label)) // 2,
			cell_y + 45), address_label, fill=TEXT, font=FONT)
	return image


def cartridge_files(directory):
	return sorted((path for path in directory.iterdir()
		if path.is_file() and path.suffix.lower() == ".bin"),
		key=lambda path: path.name.casefold())


def main():
	parser = argparse.ArgumentParser(description=(
		"Render all 256 selector values using the measured Gamate BIOS $F012 glyph lookup."))
	parser.add_argument("rom_directory", type=Path,
		help="directory containing cartridge .bin files")
	parser.add_argument("output_directory", type=Path,
		help="directory for per-cartridge PNG selector atlases")
	args = parser.parse_args()
	if not args.rom_directory.is_dir():
		parser.error(f"ROM directory does not exist: {args.rom_directory}")

	args.output_directory.mkdir(parents=True, exist_ok=True)
	count = 0
	for path in cartridge_files(args.rom_directory):
		data = path.read_bytes()
		if not is_cartridge(data):
			continue
		four_in_one = is_four_in_one(data)
		mapper = "4-in-1" if four_in_one else (
			"banked" if len(data) > 0x8000 else "plain")
		stem = safe_stem(path.name)
		banks = range(len(data) // BANK_SIZE) if four_in_one else (None,)
		for bank in banks:
			image = render_atlas(data, path.name, mapper, bank)
			suffix = f"-lower-bank-{bank:02d}" if bank is not None else ""
			output = args.output_directory / f"{stem}-f012{suffix}.png"
			image.save(output, "PNG")
			print(f"{output}: {image.width}x{image.height}")
			count += 1
	if not count:
		print("no cartridge ROMs found", file=sys.stderr)
		return 1
	print(f"Rendered {count} F012 selector atlases")
	return 0


if __name__ == "__main__":
	sys.exit(main())
