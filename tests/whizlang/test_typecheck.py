# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
from pathlib import Path
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]


class TypeAnalysisTests(unittest.TestCase):
	def test_graphic_parameter_mutability_and_forwarding(self):
		rows = '[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		for type_name in ('tile', 'glyph'):
			read = f'func u16 address({type_name} image):\n return @image\nendfunc\n'
			analyze(read + f'const {type_name} picture = {rows}\nu16 ptr = address(picture)\n')
			mutate = (f'{type_name} blank = {rows}\nfunc void change({type_name} image):\n'
				'image = blank\nendfunc\n'
				f'func void forward({type_name} image):\n change(image)\nendfunc\n')
			analyze(mutate + f'{type_name} picture = {rows}\nforward(picture)\n')
			with self.subTest(type=type_name), self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
				analyze(mutate + f'const {type_name} picture = {rows}\nforward(picture)\n')
			with self.subTest(type=type_name), self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
				analyze(f'{type_name} blank = {rows}\nfunc void change(const {type_name} image):\n image = blank\nendfunc\n')
			with self.subTest(type=type_name), self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
				analyze(mutate + f'func void readonly(const {type_name} image):\n change(image)\nendfunc\n')

	def test_constant_writes(self):
		for source in (
			'const u8 value = 1\nvalue = 2\n',
			'const u8 value = 1\nvalue += 1\n',
			'const u8 value = 1\nvalue++\n',
			'const arr u8 values = [1]\nvalues[0] = 2\n',
			'const f8 flags = [jump = 1]\nflags[jump] = 0\n',
		):
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
				analyze(source)

	def test_collection_mutation_propagates_through_calls(self):
		library = ('func void write(str text):\n text[0] = \'A\'\nendfunc\n'
			'func void forward(str text):\n write(text)\nendfunc\n')
		for call in ('forward("AB")\n', 'const str message = "AB"\nforward(message)\n'):
			with self.subTest(call=call), self.assertRaisesRegex(SemanticError, 'cannot (pass|modify)'):
				analyze(library + call)
		analyze(library + 'str message = "AB"\nforward(message)\n')
		analyze('func c8 read(str text):\n return text[0]\nendfunc\nread("AB")\n')
		selective = ('func void copy_first(str source, str destination):\n'
			' destination[0] = source[0]\nendfunc\nstr message = "AB"\n')
		analyze(selective + 'copy_first("AB", message)\n')
		with self.assertRaisesRegex(SemanticError, 'cannot pass a string literal'):
			analyze(selective + 'copy_first(message, "AB")\n')
		with self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
			analyze('func void change(arr u8 data):\n data[0] = 1\nendfunc\n'
				'const arr u8 values = [0]\nchange(values)\n')

	def test_nonvoid_return_paths(self):
		for body in ('', 'u8 condition = 1\nif condition:\n return 1\nfi\n',
			'while false:\n return 1\ndone\n', 'for idx in 0..1:\n return 1\ndone\n',
			'u8 condition = 1\nif condition:\n return 1\nelse:\n u8 value = 0\nfi\n'):
			with self.subTest(body=body), self.assertRaisesRegex(SemanticError, 'can reach its end'):
				analyze('func u8 get():\n' + body + 'endfunc\n')
		for body in ('return 1\n', 'if true:\n return 1\nfi\n', 'if true:\n return 1\nelse:\n return 2\nfi\n',
			'if true:\n return 1\nfi\nreturn 2\n', 'while true:\n done\n'):
			with self.subTest(body=body): analyze('func u8 get():\n' + body + 'endfunc\n')

	def test_existing_programs(self):
		for name in ('src/whizlang/examples/example1.wl', 'src/whizlang/lib/graphics.wl'):
			with self.subTest(name=name): analyze((ROOT / name).read_text())

	def test_overload_resolution(self):
		source = (ROOT / 'src/whizlang/lib/text.wl').read_text()
		tree, warnings = analyze(source + '\ndisplay_text("Hello", 0, 0)\ndisplay_text(\'A\', 0, 0)\n')
		functions = [n for n in tree['body'] if n['kind'] == 'function' and n['name'] == 'display_text']
		self.assertEqual(tree['body'][-2]['expression']['callee']['symbol'], functions[0]['symbol'])
		self.assertEqual(tree['body'][-1]['expression']['callee']['symbol'], functions[1]['symbol'])

	def test_errors_and_warnings(self):
		for source in ('u8 score = "text"\n', 'func void show():\nreturn 2\nendfunc\n',
			'func u8 get():\nreturn\nendfunc\n',
			'func void show(str value):\nendfunc\nshow(1)\n',
			'func void show():\nendfunc\nu8 score = show()\n', 'u8 score = 256\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze(source)
		_, warnings = analyze('u8 score = 1\np8 amount = 1.5\nu8 result = score + amount\n')
		self.assertTrue(any('combines u8 and p8' in warning for warning in warnings))

	def test_numeric_literal_prefers_smaller_overload(self):
		source = 'func void show(u8 value):\nendfunc\nfunc void show(u16 value):\nendfunc\nshow(1)\n'
		tree, _ = analyze(source)
		self.assertEqual(tree['body'][2]['expression']['callee']['symbol'], tree['body'][0]['symbol'])
		tree, _ = analyze(source.replace('show(1)', 'show(256)'))
		self.assertEqual(tree['body'][2]['expression']['callee']['symbol'], tree['body'][1]['symbol'])

	def test_width_conversion(self):
		tree, warnings = analyze('s8 small = -1\nu16 wide = small\n')
		self.assertTrue(any('zero-extends' in warning for warning in warnings))
		self.assertEqual(tree['body'][1]['value']['conversion']['kind'], 'zero_extend')
		for source in ('u16 wide = 1\nu8 small = wide\n',
			'u16 wide = 1\nu8 small = 1\nsmall = wide\n',
			'func u8 get():\nu16 wide = 1\nreturn wide\nendfunc\n'):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze(source)

	def test_u16_arithmetic_with_integer_literals(self):
		for expression in ('wide + 8', '8 + wide', 'wide + $FFFF', 'wide - %00001000'):
			with self.subTest(expression=expression):
				tree, warnings = analyze(f'u16 wide = 1\nu16 result = {expression}\n')
				self.assertEqual(tree['body'][1]['value']['inferred_type'], 'u16')
				self.assertFalse(warnings)
		_, warnings = analyze('u16 wide = 1\nu8 offset = 8\nu16 result = wide + offset\n')
		self.assertTrue(any('operation combines u16 and u8' in warning for warning in warnings))
		_, warnings = analyze('u8 small = 1\nu16 wide = small\n')
		self.assertTrue(any('zero-extends' in warning for warning in warnings))

	def test_same_width_literal_overloads_remain_ambiguous(self):
		source = 'func void show(u8 value):\nendfunc\nfunc void show(s8 value):\nendfunc\nshow(1)\n'
		with self.assertRaisesRegex(SemanticError, 'ambiguous overload'): analyze(source)

	def test_fixed_literals_and_character_warning(self):
		source = 'func void show(p8 value):\nendfunc\nfunc void show(p16 value):\nendfunc\nshow(20.0)\n'
		tree, _ = analyze(source)
		self.assertEqual(tree['body'][2]['expression']['callee']['symbol'], tree['body'][1]['symbol'])
		_, warnings = analyze("c8 letter = 'A'\nu8 value = letter\n")
		self.assertTrue(any('c8 to u8' in warning for warning in warnings))

	def test_length_access(self):
		tree, _ = analyze('arr u8 data = [1, 2]\nstr text = "Hi"\nu8 len = data[len]\nu8 count = text[len]\n')
		self.assertEqual(tree['body'][2]['value']['access'], 'length')
		self.assertEqual(tree['body'][3]['value']['inferred_type'], 'u8')
		analyze('arr u8 data = [' + ','.join('0' for _ in range(255)) + ']\n')
		with self.assertRaisesRegex(SemanticError, '255 elements'):
			analyze('const arr u8 data = [' + ','.join('0' for _ in range(256)) + ']\n')
		with self.assertRaisesRegex(SemanticError, '255 characters'):
			analyze('const str text = "' + 'x' * 256 + '"\n')
		with self.assertRaises(SemanticError): analyze('u8 data = 1\nu8 count = data[len]\n')
		with self.assertRaises(SemanticError): analyze('str text = "Hi"\nu8 count = length(text)\n')

	def test_array_length_is_read_only(self):
		for operation in ('= 0', '+= 1', '-= 1', '*= 2', '/= 2', '%= 2', '++', '--'):
			for declaration in ('arr u8 data = [1, 2]\n', 'array u16 data = [1, 2]\n',
				'const arr u8 data = [1, 2]\n'):
				with self.subTest(operation=operation, declaration=declaration):
					with self.assertRaisesRegex(SemanticError, 'array length is read-only'):
						analyze(declaration + 'data[len] ' + operation + '\n')
		with self.assertRaisesRegex(SemanticError, 'array length is read-only'):
			analyze('func void change(arr u8 data):\n data[len] = 0\nendfunc\n')
		analyze('arr u8 data = [1, 2]\nu8 size = data[len]\nstr text = "Hi"\nu8 count = text[len]\n')

	def test_string_length_and_bitmap_dimensions_are_read_only(self):
		for operation in ('= 0', '+= 1', '-= 1', '*= 2', '/= 2', '%= 2', '++', '--'):
			for declaration in ('str text = "Hi"\n', 'const str text = "Hi"\n'):
				with self.subTest(operation=operation, declaration=declaration):
					with self.assertRaisesRegex(SemanticError, 'string length is read-only'):
						analyze(declaration + 'text[len] ' + operation + '\n')
			for dimension in ('width', 'height'):
				with self.subTest(operation=operation, dimension=dimension):
					with self.assertRaisesRegex(SemanticError, 'this accessor cannot be assigned'):
						analyze('bitmap image = [8 1 0 0]\nimage[' + dimension + '] ' + operation + '\n')
		with self.assertRaisesRegex(SemanticError, 'string length is read-only'):
			analyze('func void change(str text):\n text[len] = 0\nendfunc\n')
		for dimension in ('width', 'height'):
			with self.assertRaisesRegex(SemanticError, 'this accessor cannot be assigned'):
				analyze('func void change(bitmap image):\n image[' + dimension + '] = 1\nendfunc\n')
		analyze('str text = "Hi"\nu8 count = text[len]\nbitmap image = [8 1 0 0]\n'
			'u8 width = image[width]\nu8 height = image[height]\n')

	def test_direct_and_indirect_recursion(self):
		for source in ('func void one():\none()\nendfunc\n',
			'func void one():\ntwo()\nendfunc\nfunc void two():\none()\nendfunc\n'):
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, 'recursive call cycle'):
				analyze(source)

	def test_overload_selected_before_recursion_check(self):
		source = ("func void show(u8 value):\nshow('A')\nendfunc\n"
			"func void show(c8 value):\nendfunc\n")
		analyze(source)
		with self.assertRaisesRegex(SemanticError, 'recursive call cycle'):
			analyze(source.replace('show(\'A\')', 'show(value)'))

	def test_nonrecursive_calls(self):
		analyze('func void first():\nsecond()\nendfunc\nfunc void second():\nendfunc\nfirst()\n')


if __name__ == '__main__': unittest.main()
