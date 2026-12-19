# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build selector-indexed, two-plane graphics data from WhizLang images."""


class GraphicsBank:
	"""Collect F027 tile slots and return their starting selectors."""

	def __init__(self):
		self.planes = (bytearray(), bytearray())

	def add(self, kind, data):
		"""Append an F015-layout tile or sprite and return its first selector."""
		if kind not in ('tile', 'sprite'):
			raise ValueError('graphics banks accept tiles and sprites')
		size = 16 if kind == 'tile' else 64
		if len(data) != size:
			raise ValueError(f'{kind} must contain {size} bytes')
		slots = 1 if kind == 'tile' else 4
		selector = len(self.planes[0]) // 8
		if selector + slots > 256:
			raise ValueError('graphics bank exceeds 256 tile slots')
		data = bytes(data)
		plane_size = size // 2
		for plane in range(2):
			part = data[plane * plane_size:(plane + 1) * plane_size]
			if kind == 'sprite':
				# F015: top-left, bottom-left, top-right, bottom-right.
				# F027: top-left, top-right, bottom-left, bottom-right.
				part = part[:8] + part[16:24] + part[8:16] + part[24:]
			self.planes[plane].extend(part)
		return selector
