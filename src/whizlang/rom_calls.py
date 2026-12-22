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
	if not isinstance(shadow, int) or isinstance(shadow, bool) or not 0 <= shadow < 0x2000 or 0x100 <= shadow < 0x200:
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
