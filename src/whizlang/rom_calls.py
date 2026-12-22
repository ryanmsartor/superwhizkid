# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate fixed-bank call stubs for selectable ROM functions."""

import re


def bank_call_stub(function, bank, shadow):
	"""Return a stub preserving the target's incoming and outgoing CPU state.

	The shadow byte must track the mapper bank and be initialized at startup.
	Interrupt paths must remain fixed and must not change the selected bank.
	The stub must itself reside in fixed ROM. Nested stubs are supported.
	"""
	if not re.fullmatch(r'wl_fn_s\d+', function): raise ValueError('invalid function name')
	if not isinstance(bank, int) or isinstance(bank, bool) or not 1 <= bank <= 255:
		raise ValueError('invalid bank')
	if not isinstance(shadow, int) or isinstance(shadow, bool) or not 0 <= shadow < 0x400 or 0x100 <= shadow < 0x200:
		raise ValueError('bank shadow must be a non-stack RAM address')
	stub = 'wl_bank_call_' + function[6:]
	lines = [stub + ':', '\tphp', '\tpha', '\ttxa', '\tpha', '\ttya', '\tpha',
		f'\tlda ${shadow:04X}', '\tpha', f'\tlda #${bank:02X}', '\tsta $C000', f'\tsta ${shadow:04X}',
		'\ttsx', '\tlda $0102,x', '\ttay', '\tlda $0105,x', '\tpha',
		'\tlda $0104,x', '\tpha', '\tlda $0103,x', '\ttax', '\tpla', '\tplp', f'\tjsr {function}',
		'\tphp', '\tpha', '\ttxa', '\tpha', '\ttya', '\tpha', '\ttsx',
		'\tlda $0105,x', '\tsta $C000', f'\tsta ${shadow:04X}']
	# Relocate the returned Y, X, A, P over the five saved entry bytes, then
	# discard the originals without changing the return address underneath.
	for source, destination in ((1, 6), (2, 7), (3, 8), (4, 9)):
		lines.extend((f'\tlda ${0x100 + source:04X},x', f'\tsta ${0x100 + destination:04X},x'))
	lines.extend(['\tpla'] * 5 + ['\tpla', '\ttay', '\tpla', '\ttax', '\tpla', '\tplp', '\trts'])
	return '\n'.join(lines) + '\n'


def rewrite_bank_calls(assembly, banks, shadow):
	"""Redirect direct calls to selected functions through fixed-bank stubs.

	Reject other references: code addresses, branches and computed expressions
	require separate analysis before their target can safely move.
	"""
	stubs = {name: bank_call_stub(name, bank, shadow) for name, bank in banks.items()}
	pattern = re.compile(r'(?<![\w.])(wl_fn_s\d+)(?![\w.])', re.I)
	call = re.compile(r'^(\s*)jsr\s+(wl_fn_s\d+)\s*$', re.I)
	lines = []
	definitions = set()
	for line in assembly.splitlines():
		code, separator, comment = line.partition(';')
		if re.fullmatch(r'\s*\.segment\s+"WL_FN_S\d+"\s*', code, re.I):
			lines.append(line)
			continue
		references = {m.group(1).lower() for m in pattern.finditer(code)} & banks.keys()
		if references:
			label = code.strip().lower()
			match = call.fullmatch(code.rstrip())
			if len(references) == 1 and label == next(iter(references)) + ':':
				name = next(iter(references))
				if name in definitions: raise ValueError(f'duplicate definition of {name}')
				definitions.add(name)
			elif match and match.group(2).lower() in references:
				code = match.group(1) + 'jsr wl_bank_call_' + match.group(2).lower()[6:]
			else:
				raise ValueError('banked function has a non-call reference')
		lines.append(code + (separator + comment if separator else ''))
	if definitions != banks.keys(): raise ValueError('banked function definition missing')
	if stubs:
		lines.append('.segment "CODE"')
		for name in sorted(stubs): lines.extend(stubs[name].splitlines())
	return '\n'.join(lines) + '\n'
