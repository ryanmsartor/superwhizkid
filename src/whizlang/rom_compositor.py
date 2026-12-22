# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bounds checks for F027 graphics reads in banked cartridges."""


def compositor_selectors(*, small_objects=(), large_objects=(), background=()):
	"""Return selectors read by the supplied possible record and map values.

	This models the documented binary-mode behavior. A current-object selector
	of $FF disables that object; a background-map
	selector of $FF remains drawable. Large objects advance through four
	selectors using eight-bit wrapping.
	"""
	small_objects = tuple(small_objects)
	large_objects = tuple(large_objects)
	background = tuple(background)
	for selector in small_objects + large_objects + background:
		if not isinstance(selector, int) or isinstance(selector, bool) or not 0 <= selector <= 255:
			raise ValueError('compositor selectors must be bytes')
	result = set(background)
	result.update(selector for selector in small_objects if selector != 0xff)
	for selector in large_objects:
		if selector != 0xff:
			result.update((selector + offset) & 0xff for offset in range(4))
	return frozenset(result)


def fixed_rom_planes_contain(selectors, planes):
	"""Check that every eight-byte selector read stays inside both ROM planes.

	``planes`` is an iterable of exactly two ``(base, size)`` pairs. The caller
	must independently prove binary mode, the bases, sizes, and complete selector set.
	"""
	selectors = tuple(selectors)
	planes = tuple(planes)
	if len(planes) != 2: raise ValueError('the compositor requires two planes')
	for selector in selectors:
		if not isinstance(selector, int) or isinstance(selector, bool) or not 0 <= selector <= 255:
			raise ValueError('compositor selectors must be bytes')
	for base, size in planes:
		if (not isinstance(base, int) or isinstance(base, bool) or not isinstance(size, int) or isinstance(size, bool)
			or size < 0 or not 0x6000 <= base < 0xa000 or base + size > 0xa000):
			return False
		if any(selector * 8 + 8 > size for selector in selectors): return False
	return True
