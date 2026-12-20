# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import generate
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze


class CollectionBoundsTests(unittest.TestCase):
	def test_proven_out_of_bounds_indexes_are_rejected(self):
		cases = (
			'arr u8 items = []\nu8 result = items[0]\n',
			'arr u8 items = [1, 2]\nu8 result = items[-1]\n',
			'arr u8 items = [1, 2]\nitems[2] = 0\n',
			'arr u8 items = [1, 2]\nitems[2] += 1\n',
			'arr u8 items = [1, 2]\nconst u8 index = 2\nu8 result = items[index]\n',
			'arr u8 items = [1, 2]\nconst s8 index = -1\nu8 result = items[index]\n',
			'arr u8 items = [1, 2]\nu8 result = items[index]\nconst u8 index = 1 + 1\n',
			'arr u8 items = [1, 2]\nu8 result = items[1 + 1]\n',
			'const arr u8 items = [1, 2]\narr u8 alias = items\nu8 result = alias[2]\n',
			'str text = "Hi"\nc8 result = text[2]\n',
			'str text = "Hi"\nstr alias = text\nc8 result = alias[2]\n',
			'str text = "Hi"\nu8 result = text[arr u8][2]\n',
			'bitmap image = [8 1 0 0]\nu8 result = image[2]\n',
			'bitmap image = [8 1 0 0]\nbitmap copy = image\ncopy[2] = 0\n',
			'func void unused():\n arr u8 items = [1]\n u8 result = items[1]\nendfunc\n',
			'func void read(arr u8 items):\n u8 result = items[255]\nendfunc\n',
			'func void read(str text):\n c8 result = text[255]\nendfunc\n',
		)
		for source in cases:
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, 'collection index is out of bounds'):
				analyze(source)

	def test_valid_and_unprovable_indexes_remain_allowed(self):
		cases = (
			'arr u8 items = [1, 2]\nconst u8 index = 1\nu8 result = items[index]\n',
			'str text = "Hi"\nc8 result = text[1]\n',
			'bitmap image = [8 1 0 0]\nu8 result = image[1]\n',
			'func void read(arr u8 items, u8 i):\n u8 result = items[i]\nendfunc\n',
			'arr u8 items = [1]\nu8 i = 4\nu8 result = items[i]\n',
			'const u8 maximum = 255\narr u8 items = [1]\nu8 result = items[maximum + 1]\n',
			'arr u8 items = [1, 2]\nconst arr u8 shorter = [3]\nitems = shorter\nu8 result = items[1]\n',
		)
		for source in cases:
			with self.subTest(source=source): analyze(source)

	def test_bounds_error_is_reported_before_unused_code_is_removed(self):
		with self.assertRaisesRegex(SemanticError, 'collection index is out of bounds'):
			tree, _ = analyze('arr u8 items = [1]\nu8 unused = items[1]\n')
			generate(tree)

	def test_error_includes_known_index_and_capacity(self):
		with self.assertRaisesRegex(SemanticError, r'index 2, maximum capacity 2'):
			analyze('arr u8 items = [1, 2]\nu8 result = items[2]\n')


if __name__ == '__main__':
	unittest.main()
