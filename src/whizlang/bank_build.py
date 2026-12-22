# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative automatic banked build for generated code without inline assembly."""

from pathlib import Path
import re
import shutil
import subprocess

try:
	from .codegen import Generator
	from .rom_calls import bank_call_stub, rewrite_bank_calls
	from .rom_data import constant_array_owners, segment_local_data
	from .rom_inventory import direct_call_graph, function_spans, reachable_functions
	from .rom_layout import BankOption, banked_linker_assertions, banked_linker_config, select_banked_options
	from .rom_sections import segment_functions, split_straight_functions
	from .rom_stack import stack_peaks
	from .optimizer import unknown_assembly
except ImportError:
	from codegen import Generator
	from rom_calls import bank_call_stub, rewrite_bank_calls
	from rom_data import constant_array_owners, segment_local_data
	from rom_inventory import direct_call_graph, function_spans, reachable_functions
	from rom_layout import BankOption, banked_linker_assertions, banked_linker_config, select_banked_options
	from rom_sections import segment_functions, split_straight_functions
	from rom_stack import stack_peaks
	from optimizer import unknown_assembly


def _unsafe_asm(node, shadow=None, generator=None):
	"""Allow assembly whose direct memory accesses cannot affect bank state."""
	if isinstance(node, dict):
		if node.get('kind') == 'asm':
			if unknown_assembly(node['body']): return True
			register_ops = {'nop', 'clc', 'sec', 'cld', 'sed', 'clv', 'cli', 'sei',
				'inx', 'iny', 'dex', 'dey', 'tax', 'tay', 'txa', 'tya'}
			immediate_ops = {'lda', 'ldx', 'ldy', 'adc', 'sbc', 'and', 'ora', 'eor', 'cmp', 'cpx', 'cpy'}
			memory_ops = immediate_ops | {'sta', 'stx', 'sty', 'bit', 'inc', 'dec', 'asl', 'lsr', 'rol', 'ror'}
			writes = {'sta', 'stx', 'sty', 'inc', 'dec', 'asl', 'lsr', 'rol', 'ror'}
			# These services have measured contracts that do not change mapper
			# state or consume caller-supplied ROM pointers.
			safe_bios = {'$f003', '$f006', '$f009', '$f00c', '$f00f', '$f024', '$f02a', '$f02d', '$f030'}
			bindings = {k.lower(): v for k, v in node.get('bindings', {}).items()}
			def constant(operand):
				if generator is None: return None
				symbol = bindings.get(operand)
				decl = generator.symbols.get(symbol, {})
				if not decl.get('constant'): return None
				try: value = generator.assembly_constant(decl, node)
				except ValueError: return None
				return int(value[1:], 16) if re.fullmatch(r'\$[0-9a-f]+', value, re.I) else None
			for line in node['body'].splitlines():
				code = line.split(';', 1)[0].strip().lower()
				while match := re.match(r'^(?:[.@a-z_][\w.@]*\s*:|:)\s*', code):
					if re.match(r'^(?:jmp|bcc|bcs|beq|bne|bmi|bpl|bvc|bvs)\s+:[+-]', code): break
					if re.fullmatch(r'(?:wl_entry|wl_irq|wl_nmi|wl_fn_s\d+)\s*:\s*', match.group(0)): return True
					code = code[match.end():]
				if not code: continue
				parts = code.split(None, 1)
				if parts[0] in {'jmp', 'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs'}: continue
				if len(parts) == 2 and parts[0] == 'jsr' and parts[1] in safe_bios: continue
				if len(parts) == 1 and parts[0] in register_ops: continue
				if (len(parts) == 2 and parts[0] in immediate_ops and
					re.fullmatch(r'#(?:\$[0-9a-f]+|%[01]+|[0-9]+)', parts[1])): continue
				if len(parts) == 2 and parts[0] in immediate_ops and parts[1].startswith('#') and constant(parts[1][1:]) is not None: continue
				if len(parts) == 2 and parts[0] in ('asl', 'lsr', 'rol', 'ror') and parts[1] == 'a': continue
				if len(parts) == 2 and parts[0] in memory_ops and shadow is not None:
					operand = parts[1]
					indexed = re.fullmatch(r'(.+?)\s*,\s*([xy])', operand)
					if indexed: operand = indexed.group(1).strip()
					address = None
					if re.fullmatch(r'\$[0-9a-f]+|%[01]+|[0-9]+', operand):
						address = int(operand[1:], 16 if operand[0] == '$' else 2) if operand[0] in '$%' else int(operand)
					elif constant(operand) is not None:
						address = constant(operand)
					elif generator is not None:
						match = re.fullmatch(r'([a-z_][a-z_0-9]*)(?:\s*\[\s*(lo|mid|hi)\s*\])?', operand)
						if match:
							symbol = bindings.get(match.group(1))
							decl = generator.symbols.get(symbol, {})
							if decl.get('kind') == 'declaration' and not decl.get('constant') and symbol in generator.addresses:
								part = match.group(2)
								offset = 0 if not part or part == 'lo' else 2 if part == 'hi' and decl.get('type', '').lower() == 'bcd24' else 1
								address = generator.addresses[symbol] + offset
					if address is not None:
						if not 0 <= address <= 0xffff: return True
						for offset in range(256 if indexed else 1):
							targets = {(address + offset) & 0xffff}
							if indexed:
								# NMOS indexed operations can also read the uncorrected page.
								targets.add((address & 0xff00) | ((address + offset) & 0xff))
								if address <= 0xff: targets.add((address + offset) & 0xff)
							for target in targets:
								if target < 0x2000 and (0x100 <= (target & 0x3ff) < 0x200 or (target & 0x3ff) == shadow): return True
								if 0xa000 <= target < 0xe000 or parts[0] in writes and 0x6000 <= target < 0xe000: return True
						continue
				return True
			return False
		return any(_unsafe_asm(value, shadow, generator) for value in node.values())
	if isinstance(node, list): return any(_unsafe_asm(value, shadow, generator) for value in node)
	return False


def _segment_sizes(path):
	if not shutil.which('od65'): raise ValueError('od65 is required for automatic bank placement; install cc65')
	dump = subprocess.check_output(['od65', '--dump-segments', str(path)], text=True)
	return {name: int(size) for name, size in re.findall(
		r'Name:\s+"([^"]+)"\s+Flags:[^\n]*\n\s+Size:\s+(\d+)', dump)}


def build_banked(tree, directory, cartridge_object, optimize_assembly_output, reserve_full_font_space):
	"""Build a banked image when fixed code fits after moving whole functions.

	Only inline assembly with known, non-banked memory effects is accepted.
	Interrupt-reachable functions and all generated data remain in fixed ROM.
	"""
	root = Path(directory)
	generator = Generator(tree)
	entry = {'name': 'ROM bank shadow', 'symbol': 'rom_bank_shadow', 'modifiers': [],
		'location': {'line': 1, 'column': 1}}
	shadow = generator.allocator.place(entry, 1, 'internal')['address']
	if _unsafe_asm(generator.tree, shadow, generator):
		raise ValueError('automatic banked builds do not yet support this inline assembly')
	assembly = generator.generate(optimize_assembly_output=optimize_assembly_output,
		reserve_full_font_space=reserve_full_font_space)
	marker = 'wl_entry:\n\tcld\n'
	if marker not in assembly: raise ValueError('banked entry point missing')
	assembly = assembly.replace(marker, marker + f'\tlda #$00\n\tsta ${shadow:04X}\n', 1)
	(root / 'bank-source.s').write_text(assembly, encoding='ascii')
	subprocess.run(['ca65', '-l', str(root / 'bank-source.lst'), str(root / 'bank-source.s'),
		'-o', str(root / 'bank-source.o')], check=True)
	spans = function_spans((root / 'bank-source.lst').read_text())
	unsplit_functions = {span.name for span in spans if span.size <= 0x4000}
	split = split_straight_functions(assembly, {span.name for span in spans if span.size > 0x4000})
	if split != assembly:
		assembly = split
		(root / 'bank-source.s').write_text(assembly, encoding='ascii')
		subprocess.run(['ca65', '-l', str(root / 'bank-source.lst'), str(root / 'bank-source.s'),
			'-o', str(root / 'bank-source.o')], check=True)
	graph = direct_call_graph(assembly)
	fixed = reachable_functions(graph, 'wl_irq') | reachable_functions(graph, 'wl_nmi')
	array_owners = constant_array_owners(generator, assembly, unsplit_functions - fixed)
	candidates = []
	for span in function_spans((root / 'bank-source.lst').read_text()):
		if span.name in fixed or span.size > 0x4000: continue
		try: rewrite_bank_calls(assembly, {span.name: 1}, shadow)
		except ValueError: continue
		candidates.append(span)
	if not candidates: raise ValueError('program has no safely movable ROM functions')
	stub_source = '.segment "CODE"\n.import ' + candidates[0].name + '\n' + bank_call_stub(candidates[0].name, 1, shadow)
	(root / 'bank-stub.s').write_text(stub_source, encoding='ascii')
	subprocess.run(['ca65', str(root / 'bank-stub.s'), '-o', str(root / 'bank-stub.o')], check=True)
	stub_size = _segment_sizes(root / 'bank-stub.o')['CODE']
	program_sizes = _segment_sizes(root / 'bank-source.o')
	runtime_sizes = _segment_sizes(cartridge_object)
	fixed_size = sum(program_sizes.get(name, 0) for name in ('CODE', 'FONT')) + sum(
		runtime_sizes.get(name, 0) for name in ('HEADER', 'ENTRY', 'RUNTIME'))
	by_name = {span.name: span for span in candidates}
	options = [BankOption(span.name.upper(), span.size, 1, frozenset((span.name,))) for span in candidates]
	group_data = {}
	for label, (owners, size) in array_owners.items():
		if all(owner in by_name for owner in owners): group_data.setdefault(owners, []).append((label, size))
	option_details = {span.name.upper(): ((span.name,), ()) for span in candidates}
	for index, (owners, data) in enumerate(sorted(group_data.items())):
		name = f'WL_GROUP_{index}'
		members = frozenset(owners) | frozenset(label for label, _ in data)
		size = sum(by_name[owner].size for owner in owners) + sum(size for _, size in data)
		options.append(BankOption(name, size, len(owners), members))
		option_details[name] = (owners, tuple(sorted(data)))
	plan = select_banked_options(fixed_size, options, stub_size)
	banks, segments, selected_data = {}, {}, {}
	for placement in plan.placements:
		owners, data = option_details[placement.name]
		for owner in owners:
			banks[owner] = placement.bank
			segments[owner] = placement.name
		if data: selected_data[placement.name.lower()] = data
	transformed = segment_functions(assembly, segments)
	transformed = segment_local_data(transformed, selected_data)
	transformed = rewrite_bank_calls(transformed, banks, shadow)
	peaks = stack_peaks(transformed, bios_call_bytes=0)
	if peaks.get('wl_entry', 0) > 256:
		raise ValueError('banked foreground calls exceed the CPU stack capacity')
	(root / 'bank-program.s').write_text(transformed, encoding='ascii')
	(root / 'bank-checks.s').write_text(banked_linker_assertions(plan), encoding='ascii')
	(root / 'bank.cfg').write_text(banked_linker_config(plan), encoding='ascii')
	for name in ('bank-program', 'bank-checks'):
		subprocess.run(['ca65', str(root / (name + '.s')), '-o', str(root / (name + '.o'))], check=True)
	image = root / 'bank.bin'
	link = subprocess.run(['ld65', '-C', str(root / 'bank.cfg'), str(root / 'bank-program.o'),
		str(root / 'bank-checks.o'), str(cartridge_object), '-o', str(image)], capture_output=True, text=True)
	if link.returncode: raise ValueError(link.stderr.strip())
	return image.read_bytes(), plan
