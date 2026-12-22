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
	"""Collect direct symbolic transfers between generated code regions.

	Named internal labels are mapped to their containing region. Computed and
	numeric transfers are not resolved, so the graph cannot establish safety.
	"""
	owner = None
	graph = {}
	labels = {}
	transfers = []
	owners = re.compile(r'^(wl_entry|wl_irq|wl_nmi|wl_fn_s\d+):$', re.I)
	label_pattern = re.compile(r'^([a-z_][\w.]*)\s*:$', re.I)
	transfer = re.compile(r'^(?:jsr|jmp|bcc|bcs|beq|bne|bmi|bpl|bvc|bvs)\s+([a-z_][\w.]*)$', re.I)
	for line in assembly.splitlines():
		code = line.split(';', 1)[0].strip()
		label = owners.fullmatch(code)
		if label:
			owner = label.group(1).lower()
			graph.setdefault(owner, set())
		if owner:
			label = label_pattern.fullmatch(code)
			if label: labels[label.group(1).lower()] = owner
			call = transfer.fullmatch(code)
			if call: transfers.append((owner, call.group(1).lower()))
			# Generated wrappers end at RTS. This also prevents subsequent ROM
			# data from being attributed to the NMI wrapper.
			if owner in ('wl_irq', 'wl_nmi') and code.lower() == 'rts': owner = None
	for source, target in transfers:
		destination = labels.get(target)
		if destination and destination != source: graph[source].add(destination)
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


@dataclass(frozen=True)
class RegionReferences:
	data: tuple[str, ...]
	unresolved_transfers: tuple[str, ...]


def region_references(assembly):
	"""Report named ROM data references and unresolved transfers per region.

	This is lexical analysis of generated assembly, not a complete alias or
	control-flow analysis. Numeric references and runtime pointers can also
	reach ROM data without naming its label.
	"""
	owners = re.compile(r'^(wl_entry|wl_irq|wl_nmi|wl_fn_s\d+):$', re.I)
	label = re.compile(r'^([a-z_][\w.]*)\s*:$', re.I)
	transfer = re.compile(r'^(?:jsr|jmp|bcc|bcs|beq|bne|bmi|bpl|bvc|bvs)\s+(.+)$', re.I)
	tokens = re.compile(r'(?<![\w.])([a-z_][\w.]*)(?![\w.])', re.I)
	owner = None
	labels, lines = {}, []
	for raw in assembly.splitlines():
		code = raw.split(';', 1)[0].strip()
		region = owners.fullmatch(code)
		if region: owner = region.group(1).lower()
		match = label.fullmatch(code)
		if match: labels[match.group(1).lower()] = owner
		if owner and not match: lines.append((owner, code))
		if owner in ('wl_irq', 'wl_nmi') and code.lower() == 'rts': owner = None
	data_labels = {name for name, region in labels.items() if region is None and name.startswith('wl_')}
	data, unresolved = {}, {}
	for region, code in lines:
		if not code or code.startswith('.'): continue
		parts = code.split(None, 1)
		operand = parts[1] if len(parts) > 1 else ''
		data.setdefault(region, set()).update(token.lower() for token in tokens.findall(operand) if token.lower() in data_labels)
		match = transfer.fullmatch(code)
		if match:
			target = match.group(1).strip().lower()
			if target not in labels or labels[target] is None:
				unresolved.setdefault(region, set()).add(code)
	return {region: RegionReferences(tuple(sorted(data.get(region, ()))), tuple(sorted(unresolved.get(region, ()))))
		for region in data.keys() | unresolved.keys()}
