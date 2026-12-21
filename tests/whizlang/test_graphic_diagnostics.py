# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Locations of invalid characters in visual graphics."""
import unittest

from src.whizlang.parser import ParseError, parse


class GraphicDiagnosticTests(unittest.TestCase):
	def test_invalid_pixels_report_graphic_and_source_coordinates(self):
		for kind, width, height, bad in (('bitmap', 16, 3, ','), ('sprite', 16, 16, 'x'),
			('tile', 8, 8, '4'), ('glyph', 8, 8, '2')):
			with self.subTest(kind=kind):
				rows = ['.' * width for _ in range(height)]
				rows[1] = rows[1][:4] + bad + rows[1][5:]
				dimensions = '16, 3,\n' if kind == 'bitmap' else '\n'
				source = f'{kind} image = [{dimensions}' + ''.join('  ' + row + '\n' for row in rows) + ']\n'
				with self.assertRaises(ParseError) as error:
					parse(source)
				self.assertIn(f'invalid graphics character {bad!r} at row 2, column 5 at line 3, column 7', str(error.exception))

	def test_single_row_and_packed_literals(self):
		with self.assertRaisesRegex(ParseError, 'row 1, column 4'):
			parse('bitmap image = [8, 1,\n...x....\n]\n')
		parse('bitmap image = [8, 1, $AA, $55]\n')
		parse('tile image = [' + ', '.join('$55' for _ in range(16)) + ']\n')
		parse('glyph image = [' + ', '.join('$55' for _ in range(8)) + ']\n')
		parse('glyph image = [\n%1010101\n' + '00000000\n' * 7 + ']\n')
		with self.assertRaisesRegex(ParseError, 'row 2, column 5'):
			parse('bitmap image = [8, 2,\n........\n....,....\n]\n')


if __name__ == '__main__':
	unittest.main()
