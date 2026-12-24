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
INLINE_STORES = {'sta', 'stx', 'sty'}


def instruction(line):
	"""Return an ordinary instruction and operand, or None at an opaque boundary."""
	code = line.split(';', 1)[0].strip()
	match = re.fullmatch(r'([A-Za-z]{3})(?:\s+([^\s]+))?', code)
	if not match: return None
	return match.group(1).lower(), (match.group(2) or '').lower()


def inline_may_observe_stack(lines, opaque):
	"""Decline optimization when inline assembly could inspect stack storage."""
	blocks = {}
	for index in sorted(opaque):
		if index - 1 not in opaque: block = index
		blocks.setdefault(block, []).append(index)
	labels = {}
	for block, indexes in blocks.items():
		for index in indexes:
			code = lines[index].split(';', 1)[0].strip()
			if code == ':': labels.setdefault((block, ':'), []).append(index)
			elif re.fullmatch(r'[A-Za-z_@.][\w@.]*:', code): labels.setdefault((block, code[:-1].lower()), []).append(index)
	owners = {index: block for block, indexes in blocks.items() for index in indexes}
	for index in opaque:
		line = lines[index]
		code = line.split(';', 1)[0].strip()
		if not code or code == ':' or re.fullmatch(r'[A-Za-z_@.][\w@.]*:', code): continue
		parsed = instruction(line)
		if not parsed: return True
		op, operand = parsed
		if op not in INLINE_OPS or op in {'tsx', 'txs', 'pha', 'pla', 'php', 'plp', 'rti', 'brk'}:
			return True
		if op == 'jsr':
			if operand not in BIOS: return True
			continue
		if op in CONTROL:
			if op in {'bcc', 'bcs', 'beq', 'bne', 'bmi', 'bpl', 'bvc', 'bvs', 'jmp'}:
				if (owners[index], operand) in labels: continue
				if re.fullmatch(r':(?:\++|-+)', operand):
					targets = labels.get((owners[index], ':'), [])
					forward = operand[1] == '+'
					if sum(target > index if forward else target < index for target in targets) >= len(operand) - 1: continue
			return True
		if not operand or operand == 'a' or operand.startswith('#'): continue
		match = re.fullmatch(r'(\$[0-9a-f]+|[0-9]+)(?:,([xy]))?', operand)
		if not match: return True
		address_text, register = match.groups()
		address = int(address_text[1:], 16) if address_text.startswith('$') else int(address_text, 10)
		if not 0 <= address <= 0xffff: return True
		# ca65 selects zero-page indexed addressing for these instruction forms
		# even when a byte-sized numeric address is written with four digits.
		# Their effective and dummy reads wrap within zero page.
		zero_page_x = {'lda', 'sta', 'adc', 'sbc', 'and', 'ora', 'eor', 'cmp', 'asl', 'lsr', 'rol', 'ror', 'inc', 'dec', 'ldy', 'sty'}
		if address <= 0xff and ((register == 'x' and op in zero_page_x) or
			(register == 'y' and op in {'ldx', 'stx'})):
			continue
		# Check every possible index, including 16-bit wraparound. Checking the
		# whole base page also covers indexed 6502 dummy reads. For zero-page
		# addressing, the actual wrapped addresses are a subset of this check.
		for offset in range(256 if register else 1):
			target = (address + offset) & 0xffff
			if target < 0x2000 and target & 0x300 == 0x100: return True
	return False


def inline_single_call_functions(lines, opaque, candidates):
	"""Move eligible generated function bodies to their unique call sites."""
	lines = list(lines)
	opaque = set(opaque)
	if inline_may_observe_stack(lines, opaque): return lines, opaque
	marks = [i in opaque for i in range(len(lines))]
	for entry, exit_label in candidates:
		try:
			start = lines.index(entry + ':')
			end = lines.index(exit_label + ':', start) + 2
		except ValueError:
			continue
		if end > len(lines) or instruction(lines[end - 1]) != ('rts', ''): continue
		# Named inline labels can change binding or collide outside the
		# function. Cheap-local ':' labels move together with their block.
		if any(marks[i] and re.fullmatch(r'[A-Za-z_@.][\w.@]*\s*:',
			lines[i].split(';', 1)[0].strip()) for i in range(start, end)):
			continue
		# Any non-call reference could be a code pointer or assembly transfer.
		pattern = re.compile(r'(?<![\w.])' + re.escape(entry) + r'(?![\w.])', re.IGNORECASE)
		references = [i for i, line in enumerate(lines) if pattern.search(line.split(';', 1)[0])]
		calls = [i for i in references if instruction(lines[i]) == ('jsr', entry.lower())]
		if len(calls) != 1 or len(references) != 2 or start not in references: continue
		call = calls[0]
		if marks[call] or start <= call < end: continue
		# No other code may jump to one of the function's internal labels.
		body_code = [line.split(';', 1)[0].strip() for line in lines[start + 1:end - 1]]
		internal = [line[:-1] for line in body_code if re.fullmatch(r'[A-Za-z_][\w.]*:', line)]
		outside = '\n'.join(lines[:start] + lines[end:])
		if any(re.search(r'(?<![\w.])' + re.escape(label) + r'(?![\w.])', outside) for label in internal): continue
		body = lines[start + 1:end - 1]
		body_marks = marks[start + 1:end - 1]
		del lines[start:end]
		del marks[start:end]
		if call > start: call -= end - start
		lines[call:call + 1] = body
		marks[call:call + 1] = body_marks

	# Small label-free generated bodies can be repeated at multiple call
	# sites. This excludes inline assembly, branches, calls and directives.
	for entry, exit_label in candidates:
		try:
			start = lines.index(entry + ':')
			end = lines.index(exit_label + ':', start) + 2
		except ValueError:
			continue
		if end > len(lines) or instruction(lines[end - 1]) != ('rts', ''): continue
		body = lines[start + 1:end - 2]
		if not 1 <= len(body) <= 3: continue
		if any(i in opaque for i in range(start + 1, end - 1)): continue
		if any(instruction(line) is None for line in body): continue
		if any(instruction(line)[0] in CONTROL for line in body): continue
		pattern = re.compile(r'(?<![\w.])' + re.escape(entry) + r'(?![\w.])', re.IGNORECASE)
		references = [i for i, line in enumerate(lines) if pattern.search(line.split(';', 1)[0])]
		calls = [i for i in references if instruction(lines[i]) == ('jsr', entry.lower())]
		if len(calls) < 2 or len(references) != len(calls) + 1 or start not in references: continue
		if any(start <= call < end for call in calls): continue
		if any(marks[call] for call in calls): continue
		del lines[start:end]
		del marks[start:end]
		for call in reversed(calls):
			adjusted = call - (end - start) if call > start else call
			lines[adjusted:adjusted + 1] = body
			marks[adjusted:adjusted + 1] = [False] * len(body)
	return lines, {i for i, marked in enumerate(marks) if marked}


BRANCH_INVERSES = {
	'bcc': 'bcs',
	'bcs': 'bcc',
	'beq': 'bne',
	'bne': 'beq',
	'bmi': 'bpl',
	'bpl': 'bmi',
	'bvc': 'bvs',
	'bvs': 'bvc',
}


def expand_overlong_branches(lines, opaque=()):
	"""Replace distant conditional branches with inverse branches plus jumps."""
	labels = {}
	for index, line in enumerate(lines):
		code = line.split(';', 1)[0].strip()
		match = re.fullmatch(r'([A-Za-z_][\w.]*):', code)
		if match: labels[match.group(1).lower()] = index

	replacements = set()
	sequence = 0
	for index, line in enumerate(lines):
		parsed = instruction(line)
		if parsed is None or parsed[0] not in BRANCH_INVERSES or parsed[1] not in labels:
			continue
		target = labels[parsed[1]]
		if abs(target - index) <= 40:
			continue
		replacements.add(index)

	expanded = []
	expanded_marks = []
	for index, line in enumerate(lines):
		if index not in replacements:
			expanded.append(line)
			expanded_marks.append(index in opaque)
			continue
		sequence += 1
		skip = f'wl_branch_done_{sequence}'
		parsed = instruction(line)
		expanded.append(f'\t{BRANCH_INVERSES[parsed[0]]} {skip}')
		expanded_marks.append(False)
		expanded.append(f'\tjmp {parsed[1]}')
		expanded_marks.append(False)
		expanded.append(f'{skip}:')
		expanded_marks.append(False)
	return expanded, {index for index, marked in enumerate(expanded_marks) if marked}


def optimize_assembly(lines, opaque=(), protected=()):
	"""Simplify generated register transfers, stack staging and immediate words.

	Inline assembly is opaque; labels, calls, branches, directives and unknown instructions
	stop the local liveness scan. Stack-inspecting inline assembly disables the pass.
	"""
	opaque = set(opaque)
	protected = set(protected)
	remove = set()
	replacements = {}
	def finish():
		result, marked = [], []
		for index, original in enumerate(lines):
			if index in remove: continue
			generated = replacements.get(index, [original])
			for line in generated:
				result.append(line)
				marked.append(index in opaque and line == original)
		# A_FLAG operations already set N/Z from A; ORA #0 leaves A and all
		# other flags unchanged. Apply after other rewrites that can create it.
		filtered, filtered_marks = [], []
		# A call can also establish A's N/Z flags when its single generated
		# return path ends with an A-flag-writing instruction. Require one RTS,
		# a generated return label with no incoming branches, and no opaque body.
		returns_with_a_flags = set()
		function_starts = [i for i, line in enumerate(result)
			if re.fullmatch(r'wl_fn_[a-z0-9_]+:', line.strip().lower())]
		for position, start in enumerate(function_starts):
			end = function_starts[position + 1] if position + 1 < len(function_starts) else len(result)
			returns = [i for i in range(start + 1, end) if instruction(result[i]) == ('rts', '')]
			if len(returns) != 1: continue
			rts = returns[0]
			if any(marked[start:end]): continue
			if rts == start + 1 or not re.fullmatch(r'wl_return_[a-z0-9_]+:', result[rts - 1].strip().lower()): continue
			return_label = result[rts - 1].strip()[:-1].lower()
			if any(result[i].strip() == ':' for i in range(start + 1, end)): continue
			if any((parsed := instruction(result[i])) and parsed[0] in CONTROL and parsed[1] == return_label
				for i in range(start + 1, end)): continue
			if any((parsed := instruction(result[i])) and parsed[0] in CONTROL
				and re.fullmatch(r':(?:\++|-+)', parsed[1]) for i in range(start + 1, end)): continue
			last = next((instruction(result[i]) for i in range(rts - 2, start, -1)
				if instruction(result[i]) is not None), None)
			if last and last[0] in A_FLAGS:
				returns_with_a_flags.add(result[start].strip()[:-1].lower())
		for index in range(len(result) - 1):
			call = instruction(result[index])
			if (call and call[0] == 'jsr' and call[1] in returns_with_a_flags
				and instruction(result[index + 1]) == ('ora', '#$00')
				and not marked[index] and not marked[index + 1]):
				result[index + 1] = ''
				marked[index + 1] = True
		index = 0
		while index < len(result):
			if not result[index]:
				index += 1
				continue
			if index + 10 < len(result) and not any(marked[index:index + 11]):
				ops = [instruction(line) for line in result[index:index + 11]]
				if (ops[0] and ops[0][0] == 'lsr' and ops[1] and ops[1][0] == 'ror'
					and ops[2] == ops[0] and ops[3] == ops[1]
					and ops[4] == ('ldx', ops[0][1]) and ops[5] == ('lda', ops[1][1])
					and ops[6] == ('stx', ops[0][1]) and ops[7] == ('asl', ops[1][1])
					and ops[8] == ('rol', ops[0][1]) and ops[9] == ('ldx', ops[0][1])
					and ops[10] == ('lda', ops[1][1])
					and re.fullmatch(r'\$[0-9a-f]+', ops[0][1])
					and re.fullmatch(r'\$[0-9a-f]+', ops[1][1])):
					high = int(ops[0][1][1:], 16)
					low = int(ops[1][1][1:], 16)
					if (high in protected and low in protected and high <= 0xff and low <= 0xff):
						filtered.extend((f'\tlsr {ops[0][1]}', f'\tror {ops[1][1]}',
							f'\tlda {ops[1][1]}', '\tand #$FE', f'\tsta {ops[1][1]}',
							'\tclc', f'\tldx {ops[0][1]}', f'\tlda {ops[1][1]}'))
						filtered_marks.extend((False,) * 8)
						index += 11
						continue
			previous = instruction(result[index])
			if (index + 1 < len(result) and not marked[index] and not marked[index + 1]
				and previous and previous[0] in A_FLAGS
				and instruction(result[index + 1]) == ('ora', '#$00')):
				filtered.append(result[index]); filtered_marks.append(False)
				index += 2
			else:
				filtered.append(result[index]); filtered_marks.append(marked[index])
				index += 1
		return filtered
	# A generated jump immediately following another generated jump has no
	# fallthrough entry. Labels, directives and inline assembly are boundaries.
	for index in range(1, len(lines)):
		if index in opaque or index - 1 in opaque: continue
		first, second = instruction(lines[index - 1]), instruction(lines[index])
		# CMP #0 always sets carry, regardless of A or decimal mode.
		if (first == ('cmp', '#$00') and second and second[0] == 'bcc'
			and re.fullmatch(r'wl_[a-z0-9_]+', second[1])):
			remove.add(index)
		if (first and second and first[0] == second[0] == 'jmp'
			and re.fullmatch(r'wl_[a-z0-9_]+', first[1])
			and re.fullmatch(r'wl_[a-z0-9_]+', second[1])):
			remove.add(index)
	if inline_may_observe_stack(lines, opaque):
		return finish()
	# Inline assembly remains opaque except for local immediate reloads:
	# stores do not change their register or flags, so the same immediate load
	# repeats its register value and N/Z flags.
	# Keep the scan within one marked block and retain every store.
	for index in sorted(opaque):
		if index in remove: continue
		first = instruction(lines[index])
		if not first or first[0] not in ('lda', 'ldx', 'ldy') or not re.fullmatch(r'#\$[0-9a-f]{1,2}', first[1]): continue
		cursor = index + 1
		while cursor in opaque:
			store_start = cursor
			while cursor in opaque and cursor not in remove:
				parsed = instruction(lines[cursor])
				if not parsed or parsed[0] not in INLINE_STORES or not parsed[1]: break
				cursor += 1
			if cursor == store_start or cursor not in opaque or cursor in remove: break
			if instruction(lines[cursor]) != first: break
			remove.add(cursor)
			cursor += 1
	# A constant condition with its taken target immediately after the
	# generated false-path jump can fall through. Preserve CMP's carry and
	# the N/Z state already established by LDA.
	for index in range(len(lines) - 4):
		if any(i in opaque or i in remove or i in replacements for i in range(index, index + 5)): continue
		load, compare, branch, jump = (instruction(lines[i]) for i in range(index, index + 4))
		if not load or load[0] != 'lda' or not re.fullmatch(r'#\$[0-9a-f]{1,2}', load[1]): continue
		if compare != ('cmp', '#$00') or not branch or branch[0] not in ('beq', 'bne'): continue
		if not re.fullmatch(r'wl_[a-z0-9_]+', branch[1]): continue
		if not jump or jump[0] != 'jmp' or not re.fullmatch(r'wl_[a-z0-9_]+', jump[1]): continue
		if lines[index + 4].strip().lower() != branch[1] + ':': continue
		if bool(int(load[1][2:], 16)) != (branch[0] == 'bne'): continue
		replacements[index + 1] = ['\tsec']
		remove.update((index + 2, index + 3))
	# Compiler workspace is preserved across interrupts. A store and immediate
	# reload there are redundant when the preceding instruction set N/Z from A.
	for index in range(1, len(lines) - 1):
		if any(i in opaque or i in remove for i in (index - 1, index, index + 1)): continue
		previous, store, load = (instruction(lines[i]) for i in (index - 1, index, index + 1))
		if not previous or previous[0] not in A_FLAGS | {'adc', 'sbc'} or not store or store[0] != 'sta' or not load or load[0] != 'lda': continue
		if store[1] != load[1] or not re.fullmatch(r'\$[0-9a-f]+', store[1]): continue
		if int(store[1][1:], 16) not in protected: continue
		if previous[0] in ('adc', 'sbc'):
			# Decimal-mode arithmetic may leave N/Z different from the result.
			# Only remove the reload if another instruction overwrites them first.
			for later in range(index + 2, len(lines)):
				if later in opaque or later in remove: break
				parsed = instruction(lines[later])
				if parsed is None: break
				op = parsed[0]
				if op in NZ_READS or op in CONTROL: break
				if op in NZ_WRITES:
					remove.add(index + 1)
					break
				if op not in NEUTRAL: break
		else:
			remove.add(index + 1)
	# A jump to the immediately following generated label changes no state.
	for index in range(len(lines) - 1):
		if index in opaque or index + 1 in opaque: continue
		parsed = instruction(lines[index])
		if parsed and parsed[0] == 'jmp' and re.fullmatch(r'wl_[a-z0-9_]+', parsed[1]) and lines[index + 1].strip().lower() == parsed[1] + ':':
			remove.add(index)
	# Loading X and A from protected scratch and storing X straight back is
	# redundant; STX does not alter flags or the stored scratch value.
	for index in range(len(lines) - 2):
		if any(i in opaque or i in remove or i in replacements for i in range(index, index + 3)):
			continue
		load_x, load_a, store_x = (instruction(lines[i]) for i in range(index, index + 3))
		if not load_x or load_x[0] != 'ldx': continue
		if not load_a or load_a[0] != 'lda': continue
		if not store_x or store_x[0] != 'stx': continue
		if not re.fullmatch(r'\$[0-9a-f]+', load_x[1]): continue
		if not re.fullmatch(r'\$[0-9a-f]+', load_a[1]): continue
		if not re.fullmatch(r'\$[0-9a-f]+', store_x[1]): continue
		high = int(load_x[1][1:], 16)
		low = int(load_a[1][1:], 16)
		store = int(store_x[1][1:], 16)
		if high != store or high not in protected or low not in protected:
			continue
		if index >= 4:
			ops = [instruction(lines[i]) for i in range(index - 4, index + 7)]
			special = (len(ops) == 11
				and ops[0] == ('lsr', ops[0][1] if ops[0] else None)
				and ops[1] and ops[1][0] == 'ror'
				and ops[2] == ops[0] and ops[3] == ops[1]
				and ops[4] == ('ldx', ops[0][1]) and ops[5] == ('lda', ops[1][1])
				and ops[6] == ('stx', ops[0][1]) and ops[7] == ('asl', ops[1][1])
				and ops[8] == ('rol', ops[0][1]) and ops[9] == ('ldx', ops[0][1])
				and ops[10] == ('lda', ops[1][1]))
			if special:
				continue
		remove.add(index + 2)
	# Storing an accumulator value straight back to the zero-page byte just
	# loaded is redundant. Zero page is RAM, and STA does not alter flags.
	for index in range(len(lines) - 1):
		if index in opaque or index + 1 in opaque or index in remove or index + 1 in remove: continue
		load, store = instruction(lines[index]), instruction(lines[index + 1])
		if not load or load[0] != 'lda' or not store or store[0] != 'sta' or load[1] != store[1]: continue
		if not re.fullmatch(r'\$[0-9a-f]+', load[1]) or int(load[1][1:], 16) > 0xff: continue
		remove.add(index + 1)
	# An immediate load following stores of the same A value repeats its N/Z
	# flags as well. Keep all stores and stop at opaque or non-store lines.
	for index in range(len(lines)):
		if index in opaque or index in remove or index in replacements: continue
		first = instruction(lines[index])
		if not first or first[0] != 'lda' or not re.fullmatch(r'#\$[0-9a-f]{1,2}', first[1]): continue
		cursor = index + 1
		while cursor < len(lines):
			store_start = cursor
			while cursor < len(lines) and cursor not in opaque and cursor not in remove and cursor not in replacements:
				parsed = instruction(lines[cursor])
				if not parsed or parsed[0] != 'sta' or not parsed[1]: break
				cursor += 1
			if cursor == store_start or cursor >= len(lines) or cursor in opaque or cursor in remove or cursor in replacements: break
			if instruction(lines[cursor]) != first: break
			remove.add(cursor)
			cursor += 1
	# Stage runs of literal arguments directly, retaining the original reverse
	# store order and final A/X/N/Z state. All operand evaluations are immediate.
	def immediate(item):
		return bool(item and item[0] in ('lda', 'ldx') and re.fullmatch(r'#(?:\$[0-9a-f]+|[<>][a-z_][\w.]*)', item[1]))
	for index in range(len(lines)):
		if index in opaque or index in remove or index in replacements: continue
		cursor, values, groups, last_x = index, [], 0, None
		while cursor < len(lines):
			if cursor in opaque or cursor in remove: break
			first = instruction(lines[cursor])
			if not immediate(first) or first[0] != 'lda': break
			window = [instruction(line) for line in lines[cursor:cursor + 8]]
			if (len(window) == 8 and not any(i in opaque or i in remove for i in range(cursor, cursor + 8))
				and window[1] == ('pha', '') and immediate(window[2]) and window[2][0] == 'lda'
				and window[3:] == [('tax', ''), ('pla', ''), ('pha', ''), ('txa', ''), ('pha', '')]):
				values.extend((first[1], window[2][1])); last_x = window[2][1]; cursor += 8
			elif cursor + 1 < len(lines) and cursor + 1 not in opaque and cursor + 1 not in remove and instruction(lines[cursor + 1]) == ('pha', ''):
				values.append(first[1]); cursor += 2
			else: break
			groups += 1
		if groups < 2: continue
		stores = []
		for _ in values:
			if cursor >= len(lines) or cursor in opaque or cursor in remove or instruction(lines[cursor]) != ('pla', ''): break
			cursor += 1
			target = instruction(lines[cursor]) if cursor < len(lines) and cursor not in opaque and cursor not in remove else None
			if target and target[0] == 'sta' and re.fullmatch(r'\$[0-9a-f]+', target[1]):
				address = int(target[1][1:], 16)
				if address < 0x2000 and address & 0x300 == 0x100: break
				stores.append(target[1]); cursor += 1
			else: stores.append(None)
		if len(stores) != len(values): continue
		output = [f'\tldx {last_x}'] if last_x is not None else []
		loaded = None
		for value, target in zip(reversed(values), stores):
			if value != loaded:
				output.append(f'\tlda {value}'); loaded = value
			if target: output.append(f'\tsta {target}')
		replacements[index] = output
		remove.update(range(index + 1, cursor))
	# Word staging through the stack can be replaced when both bytes come from
	# work RAM. Preserve load and store order, A, X, and low-byte N/Z state.
	# 1. Low loaded, pushed, high loaded and copied through X, then both restored.
	for index in range(len(lines) - 6):
		if any(i in remove or i in replacements or i in opaque for i in range(index, index + 7)):
			continue
		sequence = [instruction(line) for line in lines[index:index + 7]]
		if sequence[0] is None or sequence[0][0] != 'lda': continue
		if sequence[1:] and sequence[1] != ('pha', ''): continue
		if sequence[2] is None or sequence[2][0] != 'lda': continue
		if sequence[3:] and sequence[3] != ('tax', ''): continue
		if sequence[4:] and sequence[4] != ('pla', ''): continue
		if sequence[5] is None or sequence[5][0] != 'sta': continue
		if sequence[6] is None or sequence[6][0] != 'stx': continue
		def memory_address(parsed):
			if parsed is None: return None
			match = re.fullmatch(r'\$([0-9a-f]+)', parsed[1])
			if not match: return None
			address = int(match.group(1), 16)
			return address if address < 0x2000 else None
		low_source = memory_address(sequence[0])
		high_source = memory_address(sequence[2])
		low_dest = memory_address(sequence[5])
		high_dest = memory_address(sequence[6])
		if None in (low_source, high_source, low_dest, high_dest): continue
		if len({low_source, high_source, low_dest, high_dest}) != 4: continue
		replacements[index] = [
			f'\tlda {sequence[0][1]}',
			f'\tldx {sequence[2][1]}',
			f'\tsta {sequence[5][1]}',
			f'\tstx {sequence[6][1]}',
			f'\tlda {sequence[0][1]}',
		]
		remove.update(range(index + 1, index + 7))

	# 2. Low/high already in A/X, staged with TXA/PLA/PHA/PLA/TXA, then stored.
	for index in range(len(lines) - 8):
		if any(i in remove or i in replacements or i in opaque for i in range(index, index + 9)):
			continue
		sequence = [instruction(line) for line in lines[index:index + 9]]
		if sequence[0] is None or sequence[0][0] != 'lda': continue
		if sequence[1] is None or sequence[1][0] != 'ldx': continue
		if sequence[2:] and sequence[2] != ('pha', ''): continue
		if sequence[3:] and sequence[3] != ('txa', ''): continue
		if sequence[4:] and sequence[4] != ('pha', ''): continue
		if sequence[5:] and sequence[5] != ('pla', ''): continue
		if sequence[6] is None or sequence[6][0] != 'sta': continue
		if sequence[7:] and sequence[7] != ('pla', ''): continue
		if sequence[8] is None or sequence[8][0] != 'sta': continue
		def memory_address(parsed):
			if parsed is None: return None
			match = re.fullmatch(r'\$([0-9a-f]+)', parsed[1])
			if not match: return None
			address = int(match.group(1), 16)
			return address if address < 0x2000 else None
		low_source = memory_address(sequence[0])
		high_source = memory_address(sequence[1])
		high_dest = memory_address(sequence[6])
		low_dest = memory_address(sequence[8])
		if None in (low_source, high_source, low_dest, high_dest): continue
		if len({low_source, high_source, low_dest, high_dest}) != 4: continue
		replacements[index] = [
			f'\tlda {sequence[0][1]}',
			f'\tldx {sequence[1][1]}',
			f'\tstx {sequence[6][1]}',
			f'\tlda {sequence[0][1]}',
			f'\tsta {sequence[8][1]}',
		]
		remove.update(range(index + 1, index + 9))

	# Loading two immediate bytes has no memory-read side effects, so load the
	# high byte into X first and the low byte into A last, preserving N/Z.
	for index in range(len(lines) - 4):
		if any(i in remove or i in replacements for i in range(index, index + 5)): continue
		if any(i in opaque for i in range(index, index + 5)): continue
		sequence = [instruction(line) for line in lines[index:index + 5]]
		if not sequence[0] or sequence[0][0] != 'lda' or not re.fullmatch(r'#(?:\$[0-9a-f]+|[<>][a-z_][\w.]*)', sequence[0][1]): continue
		if sequence[1] != ('pha', '') or not sequence[2] or sequence[2][0] != 'lda' or not re.fullmatch(r'#(?:\$[0-9a-f]+|[<>][a-z_][\w.]*)', sequence[2][1]): continue
		if sequence[3:] != [('tax', ''), ('pla', '')]: continue
		replacements[index] = ['\tldx ' + sequence[2][1], lines[index]]
		remove.update(range(index + 1, index + 5))
	# A word argument is in A (low) and X (high). The generated stack staging
	# can be replaced after evaluation, preserving A, X, flags and store order.
	for index in range(len(lines) - 6):
		if any(i in remove or i in replacements for i in range(index, index + 7)): continue
		if any(i in opaque for i in range(index, index + 7)): continue
		sequence = [instruction(line) for line in lines[index:index + 7]]
		if sequence[:4] != [('pha', ''), ('txa', ''), ('pha', ''), ('pla', '')]: continue
		if not sequence[4] or sequence[4][0] != 'sta' or sequence[5] != ('pla', '') or not sequence[6] or sequence[6][0] != 'sta': continue
		if not all(re.fullmatch(r'\$[0-9a-f]+', sequence[i][1]) for i in (4, 6)): continue
		if any((address := int(sequence[i][1][1:], 16)) < 0x2000 and address & 0x300 == 0x100 for i in (4, 6)): continue
		replacements[index] = ['\tora #$00', '\tstx ' + sequence[4][1], lines[index + 6]]
		remove.update(range(index + 1, index + 7))
	for index in range(len(lines) - 1):
		if index in remove or index + 1 in remove or index in replacements: continue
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
	# CMP #0 sets carry and copies A's sign/zero state into N/Z. When the
	# preceding instruction already set N/Z from A, SEC has the same result
	# without changing A, V, or the other flags, and is one byte shorter.
	for index in range(1, len(lines)):
		if any(i in opaque or i in remove or i in replacements for i in (index - 1, index)): continue
		previous = instruction(lines[index - 1])
		if previous and previous[0] in A_FLAGS and instruction(lines[index]) == ('cmp', '#$00'):
			replacements[index] = ['\tsec']
	return finish()
