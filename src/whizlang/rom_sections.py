# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create separately linkable segments for selected generated functions."""

import re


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
