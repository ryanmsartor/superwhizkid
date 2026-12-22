# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative stack analysis for generated banked code."""

import re

BIOS_STACK_BYTES = 32
INTERRUPT_FRAME_BYTES = 3
CALLBACK_RETURN_BYTES = 2


def stack_peaks(assembly, bios_call_bytes=BIOS_STACK_BYTES):
	"""Compute maximum stack bytes used by each directly callable region.

	BIOS calls use a conservative caller-supplied allowance. Unknown transfers,
	stack-pointer edits, inconsistent stack depths, and recursion are rejected.
	"""
	owner_pattern = re.compile(r'^(wl_entry|wl_irq|wl_nmi|wl_fn_s\d+|wl_bank_call_s\d+)$', re.I)
	label_pattern = re.compile(r'^(?:([a-z_][\w.]*)\s*:|(:))', re.I)
	instruction_pattern = re.compile(r'^([a-z]{3})(?:\s+(.+))?$', re.I)
	branches = {'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs'}
	regions, labels, anonymous = {}, {}, {}
	owner = None
	for raw in assembly.splitlines():
		code = raw.split(';', 1)[0].strip().lower()
		if not code: continue
		if code.startswith('.segment'):
			owner = None
			continue
		while match := label_pattern.match(code):
			name = match.group(1) or ':'
			if name in branches | {'jmp'} and code[match.end():].startswith(('+', '-')): break
			if owner_pattern.fullmatch(name):
				owner = name
				if owner in regions: raise ValueError(f'duplicate stack analysis region {owner}')
				regions[owner] = []
			if owner:
				position = len(regions[owner])
				if name == ':': anonymous.setdefault(owner, []).append(position)
				else: labels[name] = (owner, position)
			code = code[match.end():].strip()
			if not code: break
		if not code or code.startswith('.'): continue
		if owner is None: continue
		parsed = instruction_pattern.fullmatch(code)
		if not parsed: raise ValueError(f'unknown instruction in stack analysis: {code}')
		op, operand = parsed.group(1), (parsed.group(2) or '').strip()
		regions[owner].append((op, operand))
		if owner in ('wl_irq', 'wl_nmi') and op == 'rts': owner = None
	peaks, visiting = {}, set()
	def peak(name):
		if name in peaks: return peaks[name]
		if name in visiting: raise ValueError('recursive generated call in stack analysis')
		if len(visiting) >= 129: raise ValueError('generated call depth exceeds CPU stack capacity')
		if name not in regions: raise ValueError(f'unknown call target {name}')
		visiting.add(name)
		instructions = regions[name]
		depths, pending, maximum = {0: 0}, [0], 0
		while pending:
			index = pending.pop()
			if index >= len(instructions): raise ValueError(f'fallthrough out of {name}')
			op, operand = instructions[index]
			depth = depths[index]
			if op in ('tsx', 'txs') and not name.startswith('wl_bank_call_'):
				raise ValueError('stack-pointer access in banked program')
			if op in ('pha', 'php'): depth += 1
			if op in ('pla', 'plp'): depth -= 1
			if depth < 0: raise ValueError(f'unbalanced stack in {name}')
			maximum = max(maximum, depth)
			if op == 'jsr':
				if re.fullmatch(r'\$f0(?:00|03|06|09|0c|0f|12|15|1b|24|27|2a|2d|30|33)', operand): child = bios_call_bytes
				else: child = peak(operand)
				maximum = max(maximum, depth + 2 + child)
			if op == 'rts':
				if depth: raise ValueError(f'unbalanced return in {name}')
				continue
			if op in ('rti', 'brk'): raise ValueError(f'unsupported control flow in {name}')
			successors = [] if op == 'jmp' else [index + 1]
			if op in branches | {'jmp'}:
				if re.fullmatch(r':\++|:-+', operand):
					forward = operand[1] == '+'
					matches = [p for p in anonymous.get(name, ()) if p > index] if forward else [p for p in anonymous.get(name, ()) if p <= index]
					if not forward: matches.reverse()
					count = len(operand) - 1
					if len(matches) < count: raise ValueError(f'unknown local branch in {name}')
					successors.append(matches[count - 1])
				else:
					target = labels.get(operand)
					if target is None or target[0] != name: raise ValueError(f'unknown branch target in {name}: {operand}')
					successors.append(target[1])
			for successor in successors:
				if successor in depths and depths[successor] != depth: raise ValueError(f'inconsistent stack depth in {name}')
				if successor not in depths:
					depths[successor] = depth
					pending.append(successor)
		visiting.remove(name)
		peaks[name] = maximum
		return maximum
	for name in regions: peak(name)
	return peaks


def validate_banked_stack(assembly):
	"""Reject overflow within the conservative BIOS and interrupt budget."""
	peaks = stack_peaks(assembly, bios_call_bytes=BIOS_STACK_BYTES)
	# The cartridge runtime calls wl_entry with JSR, consuming two more bytes.
	foreground = CALLBACK_RETURN_BYTES + peaks.get('wl_entry', 0)
	callback = CALLBACK_RETURN_BYTES + BIOS_STACK_BYTES + INTERRUPT_FRAME_BYTES
	irq = callback + peaks.get('wl_irq', 0)
	nmi = callback + peaks.get('wl_nmi', 0)
	if max(foreground, foreground + irq, foreground + nmi, foreground + irq + nmi) >= 256:
		raise ValueError('banked calls exceed the CPU stack capacity with interrupts')
	return peaks
