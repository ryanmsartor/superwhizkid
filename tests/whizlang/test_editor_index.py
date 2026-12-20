# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import tempfile
import unittest
from pathlib import Path

from src.whizlang.editor_index import index


class EditorIndexTests(unittest.TestCase):
	def test_unsaved_imports_overloads_and_incomplete_call(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			library = Path(directory) / 'helpers.wl'
			text = 'import ./helpers\nfunc void play(u8 player):\n t u8 speed = 3\n wait_n_irqs(\nendfunc\n'
			sources = {main: text, library: 'func void wait_n_irqs(u8 count):\nendfunc\nfunc void wait_n_irqs(u16 count):\nendfunc\n'}
			result = index(main, sources, text.index('wait_n_irqs(') + len('wait_n_irqs('))
			self.assertEqual([f['parameters'] for f in result['functions'] if f['name'] == 'wait_n_irqs'],
				[['u8 count'], ['u16 count']])
			self.assertTrue({'player', 'speed'} <= {s['name'] for s in result['symbols']})
			self.assertFalse(library.exists())

	def test_scope_and_comments(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			text = ('; func void fake(u8 x):\n'
				'func void first(u8 parameter):\n t u8 secret = 1\nendfunc\n'
				'func void second(u8 current):\n if true:\n t u8 inside = 1\n endif\n u8 global_value = 1\nendfunc\n')
			result = index(main, {main: text}, text.index('global_value'))
			names = {symbol['name'] for symbol in result['symbols']}
			self.assertIn('current', names)
			self.assertIn('global_value', names)
			self.assertTrue({'parameter', 'secret', 'inside'}.isdisjoint(names))
			self.assertNotIn('fake', {function['name'] for function in result['functions']})

	def test_missing_import_and_unfinished_declaration_are_tolerated(self):
		with tempfile.TemporaryDirectory() as directory:
			main = Path(directory) / 'main.wl'
			text = 'import ./missing\nconst u8 alive = 1\nfunc void unfinished(\n'
			result = index(main, {main: text}, len(text))
			self.assertIn('alive', {symbol['name'] for symbol in result['symbols']})


if __name__ == '__main__':
	unittest.main()
