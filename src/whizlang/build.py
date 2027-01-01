# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a bootable 32 KiB Gamate cartridge from WhizLang source."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

try:
	from .codegen import generate
	from .parser import parse_file
	from .typecheck import analyze_tree
	from .font import positioned_glyphs
	from .rom_layout import AUTHENTIC_ROM_SIZES, FLAT_ROM_SIZE
	from .rom_inventory import direct_call_graph, function_spans, reachable_functions, region_references
except ImportError:
	from codegen import generate
	from parser import parse_file
	from typecheck import analyze_tree
	from font import positioned_glyphs
	from rom_layout import AUTHENTIC_ROM_SIZES, FLAT_ROM_SIZE
	from rom_inventory import direct_call_graph, function_spans, reachable_functions, region_references

RUNTIME = Path(__file__).resolve().parent / 'runtime'
DEFAULT_FONT = Path(__file__).resolve().parent / 'lib' / 'default_font.wl'
ROM_SIZE = FLAT_ROM_SIZE
SIGNATURE = b'COPYRIGHT BIT CORPORATION'


def finalize(image):
	"""Validate the linked layout and install the BIOS checksum."""
	if len(image) not in AUTHENTIC_ROM_SIZES:
		raise ValueError(f'expected a supported cartridge ROM size, got {len(image)} bytes')
	if image[2] != 1 or image[5:0x1e] != SIGNATURE:
		raise ValueError('linked cartridge header is invalid')
	if any(image[offset] != 0x4c for offset in (0x20, 0x23, 0x26)):
		raise ValueError('linked cartridge entry stubs are invalid')
	result = bytearray(image)
	checksum = sum(result[0x1000:0x2000]) & 0xffff
	result[0:2] = checksum.to_bytes(2, 'little')
	return bytes(result)


def build(source, output, optimize_assembly_output=True, reserve_full_font_space=False, report_rom_inventory=False):
	for tool in ('ca65', 'ld65'):
		if not shutil.which(tool): raise ValueError(f'{tool} is required; install cc65')
	tree = parse_file(source)
	implicit_font = not positioned_glyphs(tree)
	if implicit_font:
		default_font = parse_file(DEFAULT_FONT)
		tree['body'] = default_font['body'] + tree['body']
	tree, warnings = analyze_tree(tree)
	assembly = generate(tree, optimize_assembly_output=optimize_assembly_output,
		reserve_full_font_space=reserve_full_font_space or implicit_font)
	with tempfile.TemporaryDirectory(prefix='whizlang-build-') as directory:
		temp = Path(directory)
		program = temp / 'program.s'
		program.write_text(assembly, encoding='ascii')
		objects = []
		for name, source_path in (('program', program), ('cartridge', RUNTIME / 'cartridge.s')):
			object_path = temp / (name + '.o')
			args = ['ca65', str(source_path), '-o', str(object_path)]
			if name == 'program' and report_rom_inventory:
				listing = temp / 'program.lst'
				args += ['-l', str(listing)]
			subprocess.run(args, check=True)
			objects.append(object_path)
		if report_rom_inventory:
			graph = direct_call_graph(assembly)
			references = region_references(assembly)
			irq = reachable_functions(graph, 'wl_irq')
			nmi = reachable_functions(graph, 'wl_nmi')
			for span in function_spans(listing.read_text(encoding='utf-8')):
				paths = ', '.join(kind for kind, reachable in (('IRQ', irq), ('NMI', nmi)) if span.name in reachable)
				suffix = f' [direct {paths} path]' if paths else ''
				print(f'{span.name}: {span.size} bytes (CODE offset ${span.offset:04X}){suffix}', file=sys.stderr)
			for name, refs in sorted(references.items()):
				if refs.data: print(f'  {name} ROM labels: {", ".join(refs.data)}', file=sys.stderr)
				if refs.unresolved_transfers:
					print(f'  {name} unresolved transfers: {", ".join(refs.unresolved_transfers)}', file=sys.stderr)
		image = temp / 'cartridge.bin'
		link = subprocess.run(['ld65', '-C', str(RUNTIME / 'cartridge.cfg'),
			*[str(path) for path in objects], '-o', str(image)], capture_output=True, text=True)
		if link.returncode:
			if 'overflows memory area' not in link.stderr or 'CONTENT_ROM' not in link.stderr:
				raise ValueError(link.stderr.strip())
			try:
				from .bank_build import build_banked
			except ImportError:
				from bank_build import build_banked
			banked_image, plan = build_banked(tree, temp, objects[1], optimize_assembly_output,
				reserve_full_font_space or implicit_font)
			if report_rom_inventory:
				print('Inventory offsets above describe pre-banking assembly; bank placements follow:', file=sys.stderr)
				for placement in sorted(plan.placements, key=lambda item: (item.bank, item.address)):
					print(f'  {placement.name.lower()}: bank {placement.bank}, ${placement.address:04X}, {placement.size} bytes', file=sys.stderr)
			result = finalize(banked_image)
		else:
			result = finalize(image.read_bytes())
	output = Path(output)
	# Replace only after every compile and validation step succeeds.
	fd, temp_name = tempfile.mkstemp(prefix='.whizlang-', dir=output.parent)
	try:
		with os.fdopen(fd, 'wb') as target:
			target.write(result)
		os.replace(temp_name, output)
	except BaseException:
		try: os.unlink(temp_name)
		except OSError: pass
		raise
	return warnings


def main():
	cli = argparse.ArgumentParser(description='Build a Gamate cartridge from WhizLang source.')
	cli.add_argument('source', type=Path)
	cli.add_argument('-o', '--output', type=Path, required=True)
	cli.add_argument('--no-assembly-optimization', action='store_true', help='disable generated assembly optimization')
	cli.add_argument('--reserve-full-font-space', action='store_true', help='reserve the entire F012 font address range')
	cli.add_argument('--rom-inventory', action='store_true', help='report generated function sizes for ROM placement analysis')
	args = cli.parse_args()
	try:
		for warning in build(args.source, args.output, optimize_assembly_output=not args.no_assembly_optimization,
				reserve_full_font_space=args.reserve_full_font_space, report_rom_inventory=args.rom_inventory): print(f'warning: {warning}', file=sys.stderr)
	except (OSError, UnicodeError, ValueError, subprocess.CalledProcessError) as error:
		cli.exit(1, f'{cli.prog}: {error}\n')


if __name__ == '__main__': main()
