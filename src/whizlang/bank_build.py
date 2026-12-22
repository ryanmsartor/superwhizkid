# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative automatic banked build for proven movable code and data."""

from pathlib import Path
import re
import shutil
import subprocess

try:
	from .codegen import Generator
	from .rom_calls import bank_call_stub, rewrite_bank_calls
	from .rom_bios import fixed_graphic_f015_blocks, fixed_row_stream_f01b_blocks, fixed_string_f012_blocks, reachable_source_functions
	from .rom_compositor import fixed_compositor_f027_blocks
	from .rom_data import constant_array_owners, fit_constant_arrays, group_constant_arrays, segment_local_data
	from .rom_inventory import direct_call_graph, function_spans, reachable_functions
	from .rom_layout import BankOption, banked_linker_assertions, banked_linker_config, select_banked_options
	from .rom_sections import segment_functions, split_straight_functions
	from .rom_stack import validate_banked_stack
	from .optimizer import unknown_assembly
except ImportError:
	from codegen import Generator
	from rom_calls import bank_call_stub, rewrite_bank_calls
	from rom_bios import fixed_graphic_f015_blocks, fixed_row_stream_f01b_blocks, fixed_string_f012_blocks, reachable_source_functions
	from rom_compositor import fixed_compositor_f027_blocks
	from rom_data import constant_array_owners, fit_constant_arrays, group_constant_arrays, segment_local_data
	from rom_inventory import direct_call_graph, function_spans, reachable_functions
	from rom_layout import BankOption, banked_linker_assertions, banked_linker_config, select_banked_options
	from rom_sections import segment_functions, split_straight_functions
	from rom_stack import validate_banked_stack
	from optimizer import unknown_assembly


def _unsafe_asm(node, shadow=None, generator=None, proven_pointer_blocks=()):
	"""Allow assembly whose direct memory accesses cannot affect bank state."""
	if isinstance(node, dict):
		if node.get('kind') == 'asm':
			if unknown_assembly(node['body']): return True
			all_values = frozenset(range(256))
			registers = {'a': all_values, 'x': all_values, 'y': all_values}
			# Branches can enter the middle of a block, so only track register
			# values for straight-line assembly.
			track = not any(re.search(r'\b(?:jmp|bcc|bcs|beq|bne|bmi|bpl|bvc|bvs)\b',
				line.split(';', 1)[0], re.I) for line in node['body'].splitlines())
			def update(op, immediate=None):
				if not track: return
				if op in ('lda', 'ldx', 'ldy'):
					registers[op[-1]] = frozenset((immediate & 255,)) if immediate is not None else all_values
				elif op in ('tax', 'tay', 'txa', 'tya'):
					registers[op[-1]] = registers[op[1]]
				elif op in ('inx', 'iny', 'dex', 'dey'):
					reg = op[-1]
					registers[reg] = frozenset((v + (1 if op[0] == 'i' else -1)) & 255 for v in registers[reg])
				elif op in ('asl', 'lsr', 'rol', 'ror'):
					values = registers['a']
					if op == 'asl': registers['a'] = frozenset((v << 1) & 255 for v in values)
					elif op == 'lsr': registers['a'] = frozenset(v >> 1 for v in values)
					elif op == 'rol': registers['a'] = frozenset(((v << 1) | c) & 255 for v in values for c in (0, 1))
					else: registers['a'] = frozenset((v >> 1) | (c << 7) for v in values for c in (0, 1))
				elif op in ('and', 'ora', 'eor'):
					if immediate is None: registers['a'] = all_values
					elif op == 'and': registers['a'] = frozenset(v & immediate for v in registers['a'])
					elif op == 'ora': registers['a'] = frozenset((v | immediate) & 255 for v in registers['a'])
					else: registers['a'] = frozenset((v ^ immediate) & 255 for v in registers['a'])
				elif op in ('adc', 'sbc'): registers['a'] = all_values
				elif op == 'jsr': registers.update(a=all_values, x=all_values, y=all_values)
			register_ops = {'nop', 'clc', 'sec', 'cld', 'sed', 'clv', 'cli', 'sei',
				'inx', 'iny', 'dex', 'dey', 'tax', 'tay', 'txa', 'tya'}
			immediate_ops = {'lda', 'ldx', 'ldy', 'adc', 'sbc', 'and', 'ora', 'eor', 'cmp', 'cpx', 'cpy'}
			memory_ops = immediate_ops | {'sta', 'stx', 'sty', 'bit', 'inc', 'dec', 'asl', 'lsr', 'rol', 'ror'}
			# These services have measured contracts that do not change mapper
			# state or consume caller-supplied ROM pointers.
			safe_bios = {'$f000', '$f003', '$f006', '$f009', '$f00c', '$f00f', '$f024', '$f02a', '$f02d', '$f030', '$f033'}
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
				if len(parts) == 2 and parts[0] == 'jsr' and (parts[1] in safe_bios or
					parts[1] in ('$f012', '$f015', '$f01b', '$f027') and id(node) in proven_pointer_blocks):
					update('jsr'); continue
				if len(parts) == 1 and parts[0] in register_ops:
					update(parts[0]); continue
				if len(parts) == 1 and parts[0] in ('asl', 'lsr', 'rol', 'ror'):
					update(parts[0]); continue
				if (len(parts) == 2 and parts[0] in immediate_ops and
					re.fullmatch(r'#(?:\$[0-9a-f]+|%[01]+|[0-9]+)', parts[1])):
					value = parts[1][1:]
					value = int(value[1:], 16 if value[0] == '$' else 2) if value[0] in '$%' else int(value)
					update(parts[0], value); continue
				if len(parts) == 2 and parts[0] in immediate_ops and parts[1].startswith('#') and constant(parts[1][1:]) is not None:
					update(parts[0], constant(parts[1][1:])); continue
				if len(parts) == 2 and parts[0] in ('asl', 'lsr', 'rol', 'ror') and parts[1] == 'a':
					update(parts[0]); continue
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
						offsets = registers[indexed.group(2)] if indexed and track else range(256) if indexed else (0,)
						zero_page_x = {'lda', 'sta', 'adc', 'sbc', 'and', 'ora', 'eor', 'cmp', 'asl', 'lsr', 'rol', 'ror', 'inc', 'dec', 'ldy', 'sty'}
						zero_page = bool(indexed and address <= 0xff and
							(indexed.group(2) == 'x' and parts[0] in zero_page_x or indexed.group(2) == 'y' and parts[0] in {'ldx', 'stx'}))
						for offset in offsets:
							targets = {(address + offset) & 0xffff}
							if zero_page:
								targets = {address, (address + offset) & 0xff}
							elif indexed:
								# NMOS indexed operations can also read the uncorrected page.
								targets.add((address & 0xff00) | ((address + offset) & 0xff))
								if address <= 0xff: targets.add((address + offset) & 0xff)
							for target in targets:
								if target < 0x2000 and (0x100 <= (target & 0x3ff) < 0x200 or (target & 0x3ff) == shadow): return True
								# Even the fixed window contains relocated bytes in a
								# banked image; an absolute ROM read has no stable target.
								if 0x6000 <= target < 0xe000: return True
						if parts[0] in ('lda', 'ldx', 'ldy', 'adc', 'sbc', 'and', 'ora', 'eor'):
							update(parts[0])
						continue
				return True
			return False
		return any(_unsafe_asm(value, shadow, generator, proven_pointer_blocks) for value in node.values())
	if isinstance(node, list): return any(_unsafe_asm(value, shadow, generator, proven_pointer_blocks) for value in node)
	return False


def _segment_sizes(path):
	if not shutil.which('od65'): raise ValueError('od65 is required for automatic bank placement; install cc65')
	dump = subprocess.check_output(['od65', '--dump-segments', str(path)], text=True)
	return {name: int(size) for name, size in re.findall(
		r'Name:\s+"([^"]+)"\s+Flags:[^\n]*\n\s+Size:\s+(\d+)', dump)}


def _first_unsafe_asm(node, shadow, generator, proven_pointer_blocks=(), reachable=None):
	if isinstance(node, dict):
		if node.get('kind') == 'function' and reachable is not None and node.get('symbol') not in reachable:
			return None
		if node.get('kind') == 'asm':
			return node if _unsafe_asm(node, shadow, generator, proven_pointer_blocks) else None
		for value in node.values():
			found = _first_unsafe_asm(value, shadow, generator, proven_pointer_blocks, reachable)
			if found is not None: return found
	elif isinstance(node, list):
		for value in node:
			found = _first_unsafe_asm(value, shadow, generator, proven_pointer_blocks, reachable)
			if found is not None: return found
	return None


def _prune_unreachable_functions(generator, reachable):
	"""Remove functions unreachable without unsupported assembly control flow."""
	generator.tree['body'] = [node for node in generator.tree['body']
		if node.get('kind') != 'function' or node.get('symbol') in reachable]


def build_banked(tree, directory, cartridge_object, optimize_assembly_output, reserve_full_font_space):
	"""Build a banked image after moving eligible functions and scalar arrays.

	Only inline assembly with known, non-banked memory effects is accepted.
	Interrupt-reachable functions and data without complete movement proofs
	remain in fixed ROM.
	"""
	root = Path(directory)
	generator = Generator(tree)
	entry = {'name': 'ROM bank shadow', 'symbol': 'rom_bank_shadow', 'modifiers': [],
		'location': {'line': 1, 'column': 1}}
	shadow = generator.allocator.place(entry, 1, 'internal')['address']
	reachable = reachable_source_functions(generator)
	row_streams = fixed_row_stream_f01b_blocks(generator)
	proven = (fixed_string_f012_blocks(generator) | fixed_graphic_f015_blocks(generator) | row_streams
		| fixed_compositor_f027_blocks(generator, reachable, row_streams))
	unsafe = _first_unsafe_asm(generator.tree, shadow, generator, proven, reachable)
	if unsafe is not None:
		location = unsafe.get('location', {})
		source = location.get('source')
		prefix = f'{source}:' if source else ''
		raise ValueError(f'automatic banked builds do not yet support this inline assembly at '
			f'{prefix}{location.get("line", "?")}:{location.get("column", "?")}')
	_prune_unreachable_functions(generator, reachable)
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
	group_data = group_constant_arrays(array_owners, set(by_name))
	option_details = {span.name.upper(): ((span.name,), ()) for span in candidates}
	for index, (owners, data) in enumerate(sorted(group_data.items())):
		code_size = sum(by_name[owner].size for owner in owners)
		if code_size >= 0x4000: continue
		if sum(size for _, size in data) > 0x4000 - code_size:
			data = fit_constant_arrays(data, 0x4000 - code_size)
		if not data: continue
		name = f'WL_GROUP_{index}'
		members = frozenset(owners) | frozenset(label for label, _ in data)
		size = code_size + sum(size for _, size in data)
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
	validate_banked_stack(transformed)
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
