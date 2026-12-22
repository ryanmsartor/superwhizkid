# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest

from src.whizlang.codegen import Generator
from src.whizlang.parser import parse
from src.whizlang.rom_data import constant_array_owners, fit_constant_arrays, group_constant_arrays, local_constant_arrays, segment_local_data
from src.whizlang.typecheck import analyze_tree


class RomDataTests(unittest.TestCase):
	def test_selects_largest_fitting_array_subset(self):
		data = (('large', 6), ('first', 4), ('second', 4))
		self.assertEqual(fit_constant_arrays(data, 8), (('first', 4), ('second', 4)))
		self.assertEqual(fit_constant_arrays(data, 3), ())
		with self.assertRaises(ValueError): fit_constant_arrays((('bad', 0),), 8)
	def test_overlapping_array_owners_form_combined_options(self):
		arrays = {'one': (('a', 'b'), 10), 'two': (('b', 'c'), 20), 'three': (('d',), 30)}
		groups = group_constant_arrays(arrays, {'a', 'b', 'c', 'd'})
		self.assertEqual(groups[('a', 'b', 'c')], (('one', 10), ('two', 20)))
		self.assertEqual(groups[('d',)], (('three', 30),))
		self.assertNotIn(('a', 'b', 'c', 'd'), groups)
		self.assertNotIn(('b', 'c'), group_constant_arrays(arrays, {'a', 'b', 'd'}))

	def analyze(self, source):
		tree, _ = analyze_tree(parse(source))
		generator = Generator(tree)
		assembly = generator.generate(optimize_assembly_output=False)
		functions = {'wl_fn_' + node['symbol'] for node in generator.tree['body'] if node['kind'] == 'function'}
		return generator, assembly, local_constant_arrays(generator, assembly, functions)

	def test_literal_index_array_can_follow_single_owner(self):
		generator, assembly, groups = self.analyze('const arr u8 values = [7, 42]\n'
			'func u8 read_value():\n return values[1]\nendfunc\n'
			'u8 result = read_value()\nasm(\n lda result\n)\n')
		self.assertEqual(len(groups), 1)
		owner, items = next(iter(groups.items()))
		self.assertEqual(items[0][1], 3)
		result = segment_local_data(assembly, groups)
		self.assertIn(f'.segment "{owner.upper()}"\n{items[0][0]}:', result)

	def test_dynamic_indexes_addresses_and_multiple_owners_stay_fixed(self):
		cases = (
			'func u8 read_value(u8 index):\n return values[index]\nendfunc\nu8 result = read_value(1)\n',
			'func u16 read_value():\n return @values\nendfunc\nu16 result = read_value()\n',
			'func u16 read_value():\n return @values[0]\nendfunc\nu16 result = read_value()\n',
			'func u8 first():\n return values[0]\nendfunc\nfunc u8 second():\n return values[1]\nendfunc\n'
			'u8 result = first() + second()\n',
		)
		for code in cases:
			with self.subTest(code=code):
				_, _, groups = self.analyze('const arr u8 values = [7, 42]\n' + code + 'asm(\n lda result\n)\n')
				self.assertFalse(groups)

	def test_scalar_call_argument_can_be_read_from_owning_bank(self):
		_, _, groups = self.analyze('const arr u8 values = [7, 42]\n'
			'func u8 identity(u8 value):\n return value\nendfunc\n'
			'func u8 read_value():\n return identity(values[0])\nendfunc\n'
			'u8 result = read_value()\nasm(\n lda result\n)\n')
		self.assertEqual(len(groups), 1)

	def test_shared_array_records_both_owners(self):
		generator, assembly, local = self.analyze('const arr u8 values = [7, 42]\n'
			'func u8 first():\n return values[0]\nendfunc\n'
			'func u8 second():\n return values[1]\nendfunc\n'
			'u8 result = first() + second()\nasm(\n lda result\n)\n')
		self.assertFalse(local)
		functions = {'wl_fn_' + node['symbol'] for node in generator.tree['body'] if node['kind'] == 'function'}
		owners = constant_array_owners(generator, assembly, functions)
		self.assertEqual(len(owners), 1)
		self.assertEqual(len(next(iter(owners.values()))[0]), 2)

	def test_modulo_bounds_dynamic_index_only_with_binary_arithmetic(self):
		base = ('const arr u8 values = [7, 42, 13, 5]\n'
			'func u8 read_value(u8 index):\n return values[index % MODULUS]\nendfunc\n'
			'u8 result = read_value(9)\nasm(\n lda result\n)\n')
		_, _, bounded = self.analyze(base.replace('MODULUS', '4'))
		self.assertEqual(len(bounded), 1)
		_, _, too_large = self.analyze(base.replace('MODULUS', '5'))
		self.assertFalse(too_large)
		_, _, decimal = self.analyze(base.replace('MODULUS', '4') + 'asm(\n sed\n)\n')
		self.assertFalse(decimal)

	def test_named_constant_index_requires_binary_arithmetic(self):
		base = ('const arr u8 values = [7, 42, 13, 5]\nconst u8 SLOT = 2\n'
			'func u8 read_value():\n return values[SLOT]\nendfunc\n'
			'u8 result = read_value()\nasm(\n lda result\n)\n')
		_, _, bounded = self.analyze(base)
		self.assertEqual(len(bounded), 1)
		_, _, decimal = self.analyze(base + 'asm(\n sed\n)\n')
		self.assertFalse(decimal)


if __name__ == '__main__':
	unittest.main()
