# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Measure generated function spans from a ca65 listing.

These spans are candidates for banking analysis, not proof that they can move.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class FunctionSpan:
	name: str
	offset: int
	size: int


def function_spans(listing):
	"""Measure generated CODE functions up to the generated IRQ wrapper.

	Reject segment changes inside the function region: offsets in different
	segments are not comparable, and inline assembly can change segments.
	"""
	line_pattern = re.compile(r'^([0-9A-Fa-f]{6})r\s+\d+\s+(.*)$')
	function_pattern = re.compile(r'^\s*(wl_fn_s\d+):\s*(?:;.*)?$', re.I)
	irq_pattern = re.compile(r'^\s*wl_irq:\s*(?:;.*)?$', re.I)
	segment_pattern = re.compile(r'^\s*\.segment\b', re.I)
	spans = []
	previous = None
	seen = set()
	for line in listing.splitlines():
		match = line_pattern.match(line)
		if not match: continue
		offset, text = int(match.group(1), 16), match.group(2)
		function = function_pattern.match(text)
		if previous and segment_pattern.match(text):
			raise ValueError('segment change within generated function region')
		if function or irq_pattern.match(text):
			if previous:
				if offset < previous[1]: raise ValueError('function offsets are not ordered')
				spans.append(FunctionSpan(previous[0], previous[1], offset - previous[1]))
			if not function: return tuple(spans)
			name = function.group(1).lower()
			if name in seen: raise ValueError('duplicate generated function label')
			seen.add(name)
			previous = (name, offset)
	if previous: raise ValueError('generated IRQ wrapper missing from listing')
	return ()


def direct_call_graph(assembly):
	"""Collect direct symbolic transfers to generated functions.

	Computed addresses, numeric transfers and references to internal labels are
	not resolved, so this graph alone cannot establish that a path is safe.
	"""
	owner = None
	graph = {}
	owners = re.compile(r'^(wl_entry|wl_irq|wl_nmi|wl_fn_s\d+):$', re.I)
	transfer = re.compile(r'^(?:jsr|jmp|bcc|bcs|beq|bne|bmi|bpl|bvc|bvs)\s+(wl_fn_s\d+)$', re.I)
	for line in assembly.splitlines():
		code = line.split(';', 1)[0].strip()
		label = owners.fullmatch(code)
		if label:
			owner = label.group(1).lower()
			graph.setdefault(owner, set())
			continue
		if owner:
			call = transfer.fullmatch(code)
			if call: graph[owner].add(call.group(1).lower())
			# Generated wrappers end at RTS. This also prevents subsequent ROM
			# data from being attributed to the NMI wrapper.
			if owner in ('wl_irq', 'wl_nmi') and code.lower() == 'rts': owner = None
	return graph


def reachable_functions(graph, root):
	"""Return functions reachable through the graph's direct transfers."""
	reachable, pending = set(), list(graph.get(root, ()))
	while pending:
		name = pending.pop()
		if name in reachable: continue
		reachable.add(name)
		pending.extend(graph.get(name, ()))
	return frozenset(reachable)
