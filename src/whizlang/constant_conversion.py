# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Constant primitive conversion rules shared by analysis and code generation."""


def constant_conversion(value, source, target):
	"""Apply the explicit scalar conversion rules to a constant bit pattern."""
	if source == 'bcd24' or target == 'bcd24':
		if source in ('c8', 'f8') or target in ('c8', 'f8'):
			raise ValueError(f'cannot convert {source} to {target}')
		if source == target:
			return value & 0xffffff
		if source == 'bcd24':
			value &= 0xffffff
			pairs = [(value >> (8 * i)) & 0xff for i in range(3)]
			if pairs[0] == 0xff: pairs = pairs[1:]
			if any(pair >> 4 > 9 or pair & 15 > 9 for pair in pairs):
				raise ValueError('invalid packed BCD value')
			number = sum(((pair >> 4) * 10 + (pair & 15)) * 100**i for i, pair in enumerate(pairs))
			if target in ('b8', 'b1'): return int(number != 0)
			if target == 'p8': return min(255, number * 16)
			if target == 'p16': return min(65535, number * 256)
			maximum = {'u8': 255, 's8': 127, 'u16': 65535, 's16': 32767}[target]
			return min(number, maximum)
		value &= 0xffff if source in ('u16', 's16', 'p16') else 0xff
		if source == 'b8': value = int(value != 0)
		if source == 'b1': value = int(value != 0)
		if source == 's8' and value & 0x80: value = 0x100 - value
		if source == 's16' and value & 0x8000: value = 0x10000 - value
		if source == 'p8': value //= 16
		if source == 'p16': value //= 256
		return sum((((value // 100**i // 10) % 10 << 4) | (value // 100**i % 10)) << (8 * i) for i in range(3))
	value &= 0xffff if source in ('u16', 's16', 'p16') else 0xff
	if source == 'b8': value = int(value != 0)
	if target in ('b8', 'b1'): return int(value != 0)
	if source == target or source in ('c8', 'f8') or target in ('c8', 'f8'): return value
	if source == 's8' and value & 0x80: value -= 0x100
	if source == 's16' and value & 0x8000: value -= 0x10000
	if source in ('s8', 's16') and target != 's16' and not (source == 's16' and target == 's8'): value = abs(value)
	scale = 16 if source == 'p8' else 256 if source == 'p16' else 1
	if target == 'p8': return min(255, value * 16 // scale)
	if target == 'p16': return min(65535, value * 256 // scale)
	value //= scale
	if target == 's8': return max(-128, min(127, value)) & 255
	if target == 'u8': return min(255, value)
	if target == 's16': return max(-32768, min(32767, value)) & 65535
	return value & 65535

