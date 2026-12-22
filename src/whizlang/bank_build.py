# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative automatic banked build for generated code without inline assembly."""

from pathlib import Path
import subprocess

try:
	from .codegen import Generator
	from .rom_calls import rewrite_bank_calls
	from .rom_inventory import direct_call_graph, function_spans, reachable_functions
	from .rom_layout import banked_linker_assertions, banked_linker_config, plan_banked_sections
	from .rom_sections import segment_functions
except ImportError:
	from codegen import Generator
	from rom_calls import rewrite_bank_calls
	from rom_inventory import direct_call_graph, function_spans, reachable_functions
	from rom_layout import banked_linker_assertions, banked_linker_config, plan_banked_sections
	from rom_sections import segment_functions


def _contains_asm(node):
	if isinstance(node, dict): return node.get('kind') == 'asm' or any(_contains_asm(value) for value in node.values())
	if isinstance(node, list): return any(_contains_asm(value) for value in node)
	return False


def build_banked(tree, directory, cartridge_object, optimize_assembly_output, reserve_full_font_space):
	"""Build a banked image when fixed code fits after moving whole functions.

	Inline assembly is rejected until bank and memory effects can be modeled.
	Interrupt-reachable functions and all generated data remain in fixed ROM.
	"""
	if _contains_asm(tree):
		raise ValueError('automatic banked builds do not yet support inline assembly')
	root = Path(directory)
	generator = Generator(tree)
	entry = {'name': 'ROM bank shadow', 'symbol': 'rom_bank_shadow', 'modifiers': [],
		'location': {'line': 1, 'column': 1}}
	shadow = generator.allocator.place(entry, 1, 'internal')['address']
	assembly = generator.generate(optimize_assembly_output=optimize_assembly_output,
		reserve_full_font_space=reserve_full_font_space)
	marker = 'wl_entry:\n\tcld\n'
	if marker not in assembly: raise ValueError('banked entry point missing')
	assembly = assembly.replace(marker, marker + f'\tlda #$00\n\tsta ${shadow:04X}\n', 1)
	(root / 'bank-source.s').write_text(assembly, encoding='ascii')
	subprocess.run(['ca65', '-l', str(root / 'bank-source.lst'), str(root / 'bank-source.s'),
		'-o', str(root / 'bank-source.o')], check=True)
	graph = direct_call_graph(assembly)
	fixed = reachable_functions(graph, 'wl_irq') | reachable_functions(graph, 'wl_nmi')
	candidates = sorted((span for span in function_spans((root / 'bank-source.lst').read_text())
		if span.name not in fixed and 128 < span.size <= 0x4000), key=lambda span: (-span.size, span.name))
	selected = []
	for candidate in candidates:
		selected.append(candidate)
		try:
			plan = plan_banked_sections(0, [(span.name.upper(), span.size) for span in selected])
			banks = {p.name.lower(): p.bank for p in plan.placements}
			transformed = rewrite_bank_calls(segment_functions(assembly, banks), banks, shadow)
		except ValueError:
			selected.pop()
			continue
		(root / 'bank-program.s').write_text(transformed, encoding='ascii')
		(root / 'bank-checks.s').write_text(banked_linker_assertions(plan), encoding='ascii')
		(root / 'bank.cfg').write_text(banked_linker_config(plan), encoding='ascii')
		for name in ('bank-program', 'bank-checks'):
			subprocess.run(['ca65', str(root / (name + '.s')), '-o', str(root / (name + '.o'))], check=True)
		image = root / 'bank.bin'
		link = subprocess.run(['ld65', '-C', str(root / 'bank.cfg'), str(root / 'bank-program.o'),
			str(root / 'bank-checks.o'), str(cartridge_object), '-o', str(image)], capture_output=True, text=True)
		if link.returncode == 0: return image.read_bytes()
		if 'overflows memory area' not in link.stderr: raise ValueError(link.stderr.strip())
	raise ValueError('program cannot yet be placed safely into a banked cartridge')
