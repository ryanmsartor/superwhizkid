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
UNIQUE_CELL_WIDTH = 160
MARGIN = 8
GRID_TOP = 50
BACKGROUND = (250, 250, 250)
INK = (104, 104, 104)  # LCD shade 2: F012's first plane is plane 1.
TEXT = (24, 24, 24)
RULE = (160, 160, 160)
MATRIX_START_ADDRESS = 0x6029
MATRIX_END_ADDRESS = 0x6249
MATRIX_EXCLUDED_TITLE_PREFIXES = ("quizfighter", "the golden pyramid")
MATRIX_KEEP_END_BY_TITLE = {
	"baseball": 0x6219,
	"bomb blaster": 0x6159,
	"boom": 0x6149,
	"brick blaster": 0x6159,
	"cosmic fighter": 0x6159,
	"cube up": 0x61B1,
	"devil castle": 0x61C9,
	"dino ball": 0x6149,
	"enchanted bricks": 0x6151,
	"famous 7": 0x61C9,
	"fantasy travel": 0x61B1,
	"flying goblin": 0x61D1,
	"galaxy invaders": 0x6169,
	"kung-fu fighter": 0x6161,
	"legend of dragon knight": 0x6149,
	"marauder": 0x6159,
	"mars voyage": 0x61C9,
	"money maze": 0x6149,
	"mighty tank": 0x6149,
	"mini golf": 0x6159,
	"monster pitfall": 0x6149,
	"myth of asamia": 0x6149,
	"nightmare of santa claus": 0x6149,
	"pharaoh revenger": 0x6169,
	"tennis": 0x6149,
	"time warrior": 0x6149,
	"tornado": 0x6139,
	"treasure hunter": 0x6149,
	"vindicators": 0x6149,
	"volcano panic": 0x61A9,
	"witty apee": 0x6149,
	"world cup soccer": 0x6151,
}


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


def text_height(draw, text):
	_, top, _, bottom = draw.textbbox((0, 0), text, font=FONT)
	return bottom - top


def glyph_bytes(data, selector, bank):
	address = f012_glyph_address(selector)
	return address, glyph_at_address(data, address, bank)


def glyph_at_address(data, address, bank):
	offset = rom_offset(address, len(data), bank)
	if offset + 8 > len(data):
		raise ValueError(
			f"glyph at CPU ${address:04X} maps outside ROM (offset ${offset:X})")
	return data[offset:offset + 8]


def matrix_keeps_address(title, address):
	key = title.casefold()
	if key == "bomb blaster alternate dump":
		key = "bomb blaster"
	keep_end = MATRIX_KEEP_END_BY_TITLE.get(key, MATRIX_END_ADDRESS)
	return MATRIX_START_ADDRESS <= address <= keep_end


def selector_ranges(selectors):
	parts = []
	start = previous = selectors[0]
	for selector in selectors[1:] + [None]:
		if selector is not None and selector == previous + 1:
			previous = selector
			continue
		if previous - start >= 2:
			parts.append(f"{start:02X}-{previous:02X}")
		elif previous == start:
			parts.append(f"{start:02X}")
		else:
			parts.extend((f"{start:02X}", f"{previous:02X}"))
		if selector is not None:
			start = previous = selector
	return ", ".join(parts)


def glyph_address_ranges(addresses):
	addresses = sorted(addresses)
	parts = []
	start = previous = addresses[0]
	for address in addresses[1:] + [None]:
		if address is not None and address == previous + 8:
			previous = address
			continue
		if previous == start:
			parts.append(f"${start:04X}")
		else:
			parts.append(f"${start:04X}-${previous:04X}/08")
		if address is not None:
			start = previous = address
	return ", ".join(parts)


def lowest_selector_by_glyph_address():
	selectors = {}
	for selector in range(256):
		selectors.setdefault(f012_glyph_address(selector), selector)
	# Use the end of the initial alias run to keep the displayed sequence contiguous.
	selectors[MATRIX_START_ADDRESS] = 0x20
	return selectors


def wrap_label(text, width=15):
	lines = []
	line = ""
	for part in text.split(", "):
		candidate = part if not line else f"{line}, {part}"
		if len(candidate) > width and line:
			lines.append(line)
			line = part
		else:
			line = candidate
	if line:
		lines.append(line)
	return lines


def draw_glyph(draw, glyph, x, y):
	for glyph_row, value in enumerate(glyph):
		for bit in range(8):
			if value & (0x80 >> bit):
				x0 = x + bit * SCALE
				y0 = y + glyph_row * SCALE
				draw.rectangle((x0, y0, x0 + SCALE - 1, y0 + SCALE - 1), fill=INK)


def render_unique_atlas(data, title, mapper, bank, groups):
	columns = min(8, max(4, len(groups)))
	labels = []
	for group in groups:
		selector_label = wrap_label(f"S: {selector_ranges(group['selectors'])}", 22)
		address_label = wrap_label(f"A: {glyph_address_ranges(group['addresses'])}", 22)
		labels.append(selector_label + address_label)
	rows = (len(groups) + columns - 1) // columns
	row_heights = [0] * rows
	for index, lines in enumerate(labels):
		row = index // columns
		row_heights[row] = max(row_heights[row], 36 + 11 * len(lines))
	width = MARGIN * 2 + columns * UNIQUE_CELL_WIDTH
	height = GRID_TOP + sum(row_heights) + MARGIN
	image = Image.new("RGB", (width, height), BACKGROUND)
	draw = ImageDraw.Draw(image)
	mapping = "fixed $6000 window" if bank is None else (
		f"4-in-1 lower bank {bank} ($6000-$9FFF)")
	kept_selectors = sum(len(group["selectors"]) for group in groups)
	header = (f"{len(groups)} unique glyph bitmaps from {kept_selectors} kept selectors | "
		f"{mapper} | {mapping}")
	draw.text((MARGIN, 6), title, fill=TEXT, font=FONT)
	draw.text((MARGIN, 22), header, fill=TEXT, font=FONT)
	draw.line((MARGIN, 40, width - MARGIN, 40), fill=RULE)

	y_positions = [GRID_TOP]
	for row_height in row_heights[:-1]:
		y_positions.append(y_positions[-1] + row_height)
	for index, group in enumerate(groups):
		row, column = divmod(index, columns)
		cell_x = MARGIN + column * UNIQUE_CELL_WIDTH
		cell_y = y_positions[row]
		glyph_x = cell_x + (UNIQUE_CELL_WIDTH - 8 * SCALE) // 2
		draw_glyph(draw, group["glyph"], glyph_x, cell_y)
		for line_number, line in enumerate(labels[index]):
			draw.text((cell_x + (UNIQUE_CELL_WIDTH - text_width(draw, line)) // 2,
				cell_y + 34 + line_number * 11), line, fill=TEXT, font=FONT)
	return image


def render_atlas(data, title, mapper, bank=None, unique=False):
	policy_title = matrix_title(Path(title))
	if unique:
		groups_by_glyph = {}
		for selector in range(256):
			address = f012_glyph_address(selector)
			if not matrix_keeps_address(policy_title, address):
				continue
			_, glyph = glyph_bytes(data, selector, bank)
			group = groups_by_glyph.setdefault(glyph, {
				"glyph": glyph, "selectors": [], "addresses": set()})
			group["selectors"].append(selector)
			group["addresses"].add(address)
		groups = sorted(groups_by_glyph.values(), key=lambda group: (
			min(group["addresses"]), group["selectors"][0]))
		return render_unique_atlas(data, title, mapper, bank, groups)

	width = MARGIN * 2 + COLUMNS * CELL_WIDTH
	height = GRID_TOP + 16 * CELL_HEIGHT + MARGIN
	image = Image.new("RGB", (width, height), BACKGROUND)
	draw = ImageDraw.Draw(image)
	mapping = "fixed $6000 window" if bank is None else (
		f"4-in-1 lower bank {bank} ($6000-$9FFF)")
	header = f"F012 glyph selectors | {mapper} | {mapping}"
	draw.text((MARGIN, 6), title, fill=TEXT, font=FONT)
	draw.text((MARGIN, 22), header, fill=TEXT, font=FONT)
	draw.line((MARGIN, 40, width - MARGIN, 40), fill=RULE)
	for selector in range(256):
		address = f012_glyph_address(selector)
		col, row = selector % COLUMNS, selector // COLUMNS
		cell_x = MARGIN + col * CELL_WIDTH
		cell_y = GRID_TOP + row * CELL_HEIGHT
		glyph_x = cell_x + (CELL_WIDTH - 8 * SCALE) // 2
		if matrix_keeps_address(policy_title, address):
			glyph = glyph_at_address(data, address, bank)
			draw_glyph(draw, glyph, glyph_x, cell_y)
		else:
			draw.rectangle((glyph_x, cell_y, glyph_x + 8 * SCALE - 1,
				cell_y + 8 * SCALE - 1), fill=(0, 0, 0))
		selector_label = f"{selector:02X}"
		address_label = f"${address:04X}"
		draw.text((cell_x + (CELL_WIDTH - text_width(draw, selector_label)) // 2,
			cell_y + 34), selector_label, fill=TEXT, font=FONT)
		draw.text((cell_x + (CELL_WIDTH - text_width(draw, address_label)) // 2,
			cell_y + 45), address_label, fill=TEXT, font=FONT)
	return image


def render_address_matrix(rows, scale=3):
	addresses = range(MATRIX_START_ADDRESS, MATRIX_END_ADDRESS + 1, 8)
	rows.sort(key=lambda row: (glyph_at_address(row[1], 0x6031, row[2]),
		row[0].casefold()))
	move_row_before(rows, "Boom", "Monster Pitfall")
	move_row_before(rows, "Time Warrior", "Boom")
	move_row_before(rows, "Pharaoh Revenger", "Time Warrior")
	move_row_after(rows, "Enchanted Bricks", "Brick Blaster")
	move_row_before(rows, "Marauder", "Nightmare of Santa Claus")
	move_row_after(rows, "Treasure Hunter", "Nightmare of Santa Claus")
	move_row_after(rows, "Tennis", "Treasure Hunter")
	move_row_after(rows, "Basketball", "Pipemania")
	move_row_after(rows, "Dinosaur Park", "Basketball")
	move_row_after(rows, "Dino Bibo", "Tough Guy")
	move_row_after(rows, "Incantational Couple", "Dino Bibo")
	move_row_after(rows, "Dino Ball", "Money Maze")
	move_row_after(rows, "Jewelriss", "Dino Ball")
	move_row_after(rows, "Flipuzzle", "Jewelriss")
	swap_row_positions(rows, "Devil Castle", "Galaxy Invaders")
	move_row_up(rows, "Flying Goblin")
	move_row_before(rows, "Mars Voyage", "Flying Goblin")
	move_row_before(rows, "Devil Castle", "Mars Voyage")
	move_row_before(rows, "Famous 7", "Devil Castle")
	move_row_before(rows, "Riddle of the Ancient Tomb", "Kung-Fu Fighter")
	move_row_before(rows, "Mighty Boxer", "Fortune 'n Luck")
	move_row_before(rows, "Punk Boy", "Mighty Boxer")
	move_row_to_end(rows, "Robin Hood")
	unique_counts = {
		address: len({glyph_at_address(data, address, bank)
			for title, data, bank in rows if matrix_keeps_address(title, address)})
		for address in addresses
	}
	tile_size = 8 * scale
	padding = scale + 1
	cell_size = tile_size + 2 * padding
	probe = Image.new("RGB", (1, 1), BACKGROUND)
	probe_draw = ImageDraw.Draw(probe)
	font_height = text_height(probe_draw, "Ag")
	label_width = max(text_width(probe_draw, label) for label, _, _ in rows)
	grid_x = MARGIN + label_width + MARGIN
	grid_top = 134
	row_height = max(cell_size, font_height + 2)
	width = grid_x + len(addresses) * cell_size + MARGIN
	height = grid_top + len(rows) * row_height + MARGIN
	image = Image.new("RGB", (width, height), BACKGROUND)
	draw = ImageDraw.Draw(image)
	draw.text((MARGIN, 5), "F012 glyph bytes by cartridge mapping", fill=TEXT, font=FONT)
	draw.text((MARGIN, 21),
		"Columns are glyph start addresses; each tile is 8 rows, bit 7 leftmost.",
		fill=TEXT, font=FONT)
	draw.text((MARGIN, 37),
		f"$6029 through $6249, step $08; final glyph bytes end at $6250. "
		"Black tiles are excluded; U labels count kept glyphs.",
		fill=TEXT, font=FONT)
	draw.line((MARGIN, 54, width - MARGIN, 54), fill=RULE)
	resampling = getattr(Image, "Resampling", Image).NEAREST
	lowest_selectors = lowest_selector_by_glyph_address()
	for column, address in enumerate(addresses):
		label = Image.new("RGB", (40, font_height + 2), BACKGROUND)
		ImageDraw.Draw(label).text((1, 1), f"${address:04X}", fill=TEXT, font=FONT)
		label = label.rotate(90, expand=True, resample=resampling)
		label_x = grid_x + column * cell_size + (cell_size - label.width) // 2
		image.paste(label, (label_x, 58))
		selector_label = f"${lowest_selectors[address]:02X}"
		selector_x = grid_x + column * cell_size + (
			cell_size - text_width(draw, selector_label)) // 2
		draw.text((selector_x, 102), selector_label, fill=TEXT, font=FONT)
		count_label = f"U{unique_counts[address]}"
		count_x = grid_x + column * cell_size + (
			cell_size - text_width(draw, count_label)) // 2
		draw.text((count_x, 116), count_label, fill=TEXT, font=FONT)

	for row_index, (label, data, bank) in enumerate(rows):
		y = grid_top + row_index * row_height
		label_x = MARGIN + label_width - text_width(draw, label)
		draw.text((label_x, y + (row_height - font_height) // 2), label,
			fill=TEXT, font=FONT)
		for column, address in enumerate(addresses):
			glyph_x = grid_x + column * cell_size + padding - scale
			glyph_y = y + padding - scale
			if matrix_keeps_address(label, address):
				glyph = glyph_at_address(data, address, bank)
				draw_glyph(draw, glyph, glyph_x, glyph_y)
			else:
				draw.rectangle((glyph_x, glyph_y, glyph_x + tile_size - 1,
					glyph_y + tile_size - 1), fill=(0, 0, 0))

	grid_right = grid_x + len(addresses) * cell_size
	grid_bottom = grid_top + len(rows) * cell_size
	for column in range(len(addresses) + 1):
		x = grid_x + column * cell_size
		draw.line((x, grid_top, x, grid_bottom), fill=(0, 0, 0), width=1)
	for row in range(len(rows) + 1):
		y = grid_top + row * cell_size
		draw.line((grid_x, y, grid_right, y), fill=(0, 0, 0), width=1)
	return image


def move_row_before(rows, source_prefix, target_prefix):
	source_index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(source_prefix.casefold()))
	row = rows.pop(source_index)
	target_index = next(index for index, candidate in enumerate(rows)
		if candidate[0].casefold().startswith(target_prefix.casefold()))
	rows.insert(target_index, row)


def move_row_to_end(rows, source_prefix):
	source_index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(source_prefix.casefold()))
	rows.append(rows.pop(source_index))


def move_row_after(rows, source_prefix, target_prefix):
	source_index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(source_prefix.casefold()))
	row = rows.pop(source_index)
	target_index = next(index for index, candidate in enumerate(rows)
		if candidate[0].casefold().startswith(target_prefix.casefold()))
	rows.insert(target_index + 1, row)


def swap_row_positions(rows, first_prefix, second_prefix):
	first_index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(first_prefix.casefold()))
	second_index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(second_prefix.casefold()))
	rows[first_index], rows[second_index] = rows[second_index], rows[first_index]


def move_row_up(rows, title_prefix):
	index = next(index for index, row in enumerate(rows)
		if row[0].casefold().startswith(title_prefix.casefold()))
	if index > 0:
		rows[index - 1], rows[index] = rows[index], rows[index - 1]


def cartridge_files(directory):
	return sorted((path for path in directory.iterdir()
		if path.is_file() and path.suffix.lower() == ".bin"),
		key=lambda path: path.name.casefold())


def matrix_title(path):
	title = re.sub(r"\s*\([^)]*\)", "", path.stem).strip()
	title = " ".join(title.split())
	if "(alt)" in path.stem.casefold():
		title += " alternate dump"
	return title


def main():
	parser = argparse.ArgumentParser(description=(
		"Render all 256 selector values using the measured Gamate BIOS $F012 glyph lookup."))
	parser.add_argument("rom_directory", type=Path,
		help="directory containing cartridge .bin files")
	parser.add_argument("output_directory", type=Path,
		help="directory for per-cartridge PNG selector atlases")
	parser.add_argument("--unique", action="store_true",
		help="collapse byte-identical glyph output and list all matching selectors")
	parser.add_argument("--matrix", action="store_true",
		help="render all ROM mappings on one address-by-ROM page instead of per-ROM atlases")
	parser.add_argument("--matrix-scale", type=int, default=3,
		help="nearest-neighbor tile scale for --matrix (default: 3; range: 1-8)")
	args = parser.parse_args()
	if not args.rom_directory.is_dir():
		parser.error(f"ROM directory does not exist: {args.rom_directory}")
	if args.matrix and args.unique:
		parser.error("--unique cannot be combined with --matrix; the matrix preserves address columns")
	if not 1 <= args.matrix_scale <= 8:
		parser.error("--matrix-scale must be between 1 and 8")

	args.output_directory.mkdir(parents=True, exist_ok=True)
	if args.matrix:
		rows = []
		for path in cartridge_files(args.rom_directory):
			data = path.read_bytes()
			if not is_cartridge(data):
				continue
			if path.stem.casefold().startswith(MATRIX_EXCLUDED_TITLE_PREFIXES):
				continue
			title = matrix_title(path)
			if title.casefold() == "bomb blaster alternate dump":
				continue
			if is_four_in_one(data):
				continue
			rows.append((title, data, None))
		if not rows:
			print("no cartridge ROMs found", file=sys.stderr)
			return 1
		image = render_address_matrix(rows, args.matrix_scale)
		output = args.output_directory / "f012-rom-address-matrix.png"
		image.save(output, "PNG")
		print(f"{output}: {image.width}x{image.height}; {len(rows)} ROM mappings, "
			f"{MATRIX_START_ADDRESS:04X}-{MATRIX_END_ADDRESS:04X} glyph starts")
		return 0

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
			image = render_atlas(data, path.name, mapper, bank, args.unique)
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
