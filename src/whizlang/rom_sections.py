# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create separately linkable segments for selected generated functions."""

import re


def split_straight_functions(assembly, oversized, max_instructions=3500):
	"""Split oversized straight-line functions into callable continuations.

	Functions with branches, internal labels, directives or early returns are
	left untouched. 3500 ordinary 6502 instructions occupy at most 10500 bytes.
	"""
	if not isinstance(max_instructions, int) or max_instructions < 1:
		raise ValueError('invalid continuation size')
	lines = assembly.splitlines()
	entry = re.compile(r'^wl_fn_s(\d+):$', re.I)
	boundary = re.compile(r'^(?:wl_fn_s\d+:|wl_irq:|\.export\s+wl_irq)$', re.I)
	return_label = re.compile(r'^wl_return_\w+:$', re.I)
	inst = re.compile(r'^([a-z]{3})(?:\s+.*)?$', re.I)
	blocked = {'jmp', 'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs', 'brk', 'rti', 'tsx', 'txs'}
	ids = [int(m.group(1)) for line in lines if (m := entry.fullmatch(line.strip()))]
	next_id = max(ids, default=0) + 1
	result = []
	i = 0
	while i < len(lines):
		match = entry.fullmatch(lines[i].strip())
		if not match or ('wl_fn_s' + match.group(1)).lower() not in oversized:
			result.append(lines[i]); i += 1; continue
		end = i + 1
		while end < len(lines) and not boundary.fullmatch(lines[end].strip()): end += 1
		body = lines[i + 1:end]
		instructions = []
		valid = True
		depth = 0
		for index, line in enumerate(body):
			code = line.split(';', 1)[0].strip()
			if not code or return_label.fullmatch(code): continue
			parsed = inst.fullmatch(code)
			if not parsed or parsed.group(1).lower() in blocked:
				valid = False; break
			op = parsed.group(1).lower()
			if op in ('pha', 'php'): depth += 1
			if op in ('pla', 'plp'): depth -= 1
			if depth < 0: valid = False; break
			instructions.append((index, op))
		if depth or not instructions or instructions[-1][1] != 'rts' or any(op == 'rts' for _, op in instructions[:-1]): valid = False
		if not valid:
			result.extend(lines[i:end]); i = end; continue
		result.append(lines[i])
		count = 0
		depth = 0
		for line in body:
			code = line.split(';', 1)[0].strip()
			parsed = inst.fullmatch(code)
			if parsed:
				if count >= max_instructions and depth == 0:
					name = f'wl_fn_s{next_id}'
					next_id += 1
					result.extend((f'\tjsr {name}', '\trts', name + ':'))
					count = 0
				count += 1
				op = parsed.group(1).lower()
				if op in ('pha', 'php'): depth += 1
				if op in ('pla', 'plp'): depth -= 1
			result.append(line)
		i = end
	return '\n'.join(result) + '\n'


def segment_functions(assembly, functions):
	"""Place selected generated functions into named ca65 segments.

	This only changes section boundaries. Callers must arrange bank switching,
	check dependencies, and verify the linked sizes before executing the result.
	"""
	requested = set(functions)
	if any(not re.fullmatch(r'wl_fn_s\d+', name) for name in requested):
		raise ValueError('invalid generated function name')
	entry = re.compile(r'^(wl_fn_s\d+):$', re.I)
	irq = re.compile(r'^wl_irq:$', re.I)
	segment = re.compile(r'^\.segment\b', re.I)
	lines, active, seen = [], False, set()
	for line in assembly.splitlines():
		code = line.split(';', 1)[0].strip()
		match = entry.fullmatch(code)
		if match or irq.fullmatch(code):
			if active:
				lines.append('.segment "CODE"')
				active = False
			if match and match.group(1).lower() in requested:
				name = match.group(1).lower()
				if name in seen: raise ValueError(f'duplicate function {name}')
				seen.add(name)
				lines.append(f'.segment "{name.upper()}"')
				active = True
		elif active and segment.match(code):
			raise ValueError('segment change inside movable function')
		lines.append(line)
	if active: raise ValueError('generated IRQ wrapper missing')
	if seen != requested: raise ValueError('requested function missing from assembly')
	return '\n'.join(lines) + '\n'
