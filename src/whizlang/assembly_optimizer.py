# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Conservative peephole optimization of generated 6502 assembly."""

import re

# These instructions set both N and Z from their resulting accumulator value.
A_FLAGS = {'lda', 'and', 'ora', 'eor', 'txa', 'tya', 'pla'}
# These instructions overwrite both flags without first reading either one.
NZ_WRITES = A_FLAGS | {'adc', 'sbc', 'ldx', 'ldy', 'tax', 'tay', 'tsx', 'inx', 'iny', 'dex', 'dey',
	'inc', 'dec', 'cmp', 'cpx', 'cpy', 'bit', 'asl', 'lsr', 'rol', 'ror'}
NZ_READS = {'beq', 'bne', 'bmi', 'bpl', 'php'}
CONTROL = {'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs', 'jmp', 'jsr', 'rts', 'rti', 'brk'}
NEUTRAL = {'sta', 'stx', 'sty', 'pha', 'clc', 'sec', 'cld', 'sed', 'cli', 'sei', 'clv', 'nop'}
INLINE_OPS = A_FLAGS | NZ_WRITES | NEUTRAL | CONTROL | {'plp', 'txs'}
BIOS = {f'${addr:04x}' for addr in range(0xF000, 0xF034, 3)}
TRANSFER_ROUND_TRIPS = {('tax', 'txa'), ('txa', 'tax'), ('tay', 'tya'), ('tya', 'tay')}


def instruction(line):
	"""Return an ordinary instruction and operand, or None at an opaque boundary."""
	code = line.split(';', 1)[0].strip()
	match = re.fullmatch(r'([A-Za-z]{3})(?:\s+([^\s]+))?', code)
	if not match: return None
	return match.group(1).lower(), (match.group(2) or '').lower()


def inline_may_observe_stack(lines, opaque):
	"""Decline optimization when inline assembly could inspect stack storage."""
	for index in opaque:
		line = lines[index]
		if not line.split(';', 1)[0].strip(): continue
		parsed = instruction(line)
		if not parsed: return True
		op, operand = parsed
		if op not in INLINE_OPS or op in {'tsx', 'txs', 'pha', 'pla', 'php', 'plp', 'rti', 'brk'}:
			return True
		if op == 'jsr':
			if operand not in BIOS: return True
			continue
		if op in CONTROL: return True
		if not operand or operand == 'a' or operand.startswith('#'): continue
		if '(' in operand or ',' in operand: return True
		try:
			address = int(operand[1:], 16) if operand.startswith('$') else int(operand, 10)
		except ValueError:
			return True
		if 0 <= address < 0x2000 and address & 0x300 == 0x100: return True
	return False


def optimize_assembly(lines, opaque=()):
	"""Remove redundant generated register transfers and safe PHA/PLA pairs.

	Inline assembly is opaque; labels, calls, branches, directives and unknown instructions
	stop the local liveness scan. Stack-inspecting inline assembly disables the pass.
	"""
	opaque = set(opaque)
	if inline_may_observe_stack(lines, opaque): return list(lines)
	remove = set()
	for index in range(len(lines) - 1):
		if index in opaque or index + 1 in opaque: continue
		first = instruction(lines[index])
		second = instruction(lines[index + 1])
		if first and second and not first[1] and not second[1] and (first[0], second[0]) in TRANSFER_ROUND_TRIPS:
			remove.add(index + 1)
		if first != ('pha', '') or second != ('pla', ''): continue
		previous = instruction(lines[index - 1]) if index and index - 1 not in opaque else None
		same_flags = previous is not None and (previous[0] in A_FLAGS or
			previous[0] in {'asl', 'lsr', 'rol', 'ror'} and previous[1] == 'a')
		dead = False
		if not same_flags:
			for later in range(index + 2, len(lines)):
				if later in opaque: break
				parsed = instruction(lines[later])
				if parsed is None: break
				op, _ = parsed
				if op in NZ_READS or op in CONTROL: break
				if op in NZ_WRITES:
					dead = True
					break
				if op not in NEUTRAL: break
		if same_flags or dead: remove.update((index, index + 1))
	return [line for index, line in enumerate(lines) if index not in remove]
