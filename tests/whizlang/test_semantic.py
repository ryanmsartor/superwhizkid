# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
from pathlib import Path

from src.whizlang.parser import parse
from src.whizlang.semantic import SemanticError, resolve

ROOT = Path(__file__).resolve().parents[2]


class NameResolutionTests(unittest.TestCase):
	def test_existing_programs(self):
		for name in ('src/whizlang/examples/example1.wl', 'src/whizlang/lib/bios_calls.wl'):
			with self.subTest(name=name):
				resolve(parse((ROOT / name).read_text()))

	def test_overload_candidates_and_field(self):
		tree = resolve(parse('struct player = [u8 health = 1]\n'
			'func void show(u8 value):\nendfunc\n'
			'func void show(str value):\nendfunc\n'
			'show(player[health])\n'))
		call = tree['body'][3]['expression']
		self.assertEqual(len(call['callee']['candidates']), 2)
		self.assertEqual(call['arguments'][0]['index']['symbol'],
			tree['body'][0]['value']['items'][0]['symbol'])

	def test_diagnostics(self):
		cases = [
			('u8 score = absent\n', "unknown name 'absent' at line 1, column 12"),
			('u8 score = 1\nu8 SCORE = 2\n', "duplicate variable 'SCORE' at line 2, column 1"),
			('struct player = [u8 health = 1]\nplayer[missing] = 2\n', "unknown field 'missing'"),
			('func void show(u8 value):\nendfunc\nfunc void show(byte other):\nendfunc\n', 'duplicate function overload'),
			('func void show(u8 value):\nendfunc\nshow()\n', 'no overload'),
			('for idx in 0..2:\nendfor\nidx = 1\n', "unknown name 'idx'"),
		]
		for source, message in cases:
			with self.subTest(source=source):
				with self.assertRaises(SemanticError) as error:
					resolve(parse(source))
				self.assertIn(message, str(error.exception))


if __name__ == '__main__':
	unittest.main()
