# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.rom_sections import segment_functions, split_straight_functions
from src.whizlang.typecheck import analyze_tree


class RomSectionsTests(unittest.TestCase):
	def test_split_only_straight_line_functions(self):
		assembly = ('.segment "CODE"\nwl_fn_s1:\n lda #1\n tax\n inx\n tay\n'
			'wl_return_1:\n rts\nwl_fn_s2:\n bne wl_return_2\nwl_return_2:\n rts\nwl_irq:\n rts\n')
		result = split_straight_functions(assembly, {'wl_fn_s1', 'wl_fn_s2'}, max_instructions=2)
		self.assertIn('tax\n\tjsr wl_fn_s3\n\trts\nwl_fn_s3:\n inx', result)
		self.assertIn('wl_fn_s2:\n bne wl_return_2', result)
		self.assertIn('jsr wl_fn_s4', result)

	def test_split_waits_for_stack_temporaries_to_be_popped(self):
		assembly = 'wl_fn_s1:\n lda #1\n pha\n lda #2\n pla\n tax\nwl_return_1:\n rts\nwl_irq:\n rts\n'
		result = split_straight_functions(assembly, {'wl_fn_s1'}, max_instructions=2)
		self.assertIn('lda #2\n pla\n\tjsr wl_fn_s2\n\trts\nwl_fn_s2:\n tax', result)
		unbalanced = assembly.replace(' pla\n', '')
		self.assertEqual(split_straight_functions(unbalanced, {'wl_fn_s1'}, 2), unbalanced)

	def test_split_waits_until_branches_rejoin(self):
		assembly = ('wl_fn_s1:\n lda #1\n beq joined\n lda #2\njoined:\n nop\n'
			' lda #3\n tax\nwl_return_1:\n rts\nwl_irq:\n rts\n')
		result = split_straight_functions(assembly, {'wl_fn_s1'}, max_instructions=2)
		self.assertIn('joined:\n nop\n\tjsr wl_fn_s2\n\trts\nwl_fn_s2:\n lda #3', result)
		self.assertNotIn('beq joined\n\tjsr', result)
		unbalanced = assembly.replace(' lda #2', ' pha')
		self.assertEqual(split_straight_functions(unbalanced, {'wl_fn_s1'}, 2), unbalanced)

	def test_function_segmentation_and_rejections(self):
		assembly = '.segment "CODE"\nwl_fn_s1:\n nop\n rts\nwl_fn_s2:\n rts\nwl_irq:\n rts\n'
		result = segment_functions(assembly, ['wl_fn_s1'])
		self.assertIn('.segment "WL_FN_S1"\nwl_fn_s1:', result)
		self.assertIn('.segment "CODE"\nwl_fn_s2:', result)
		grouped = segment_functions(assembly, {'wl_fn_s1': 'WL_GROUP_1', 'wl_fn_s2': 'WL_GROUP_1'})
		self.assertEqual(grouped.count('.segment "WL_GROUP_1"'), 2)
		for text, names in ((assembly, ['wl_fn_s3']), (assembly, ['invalid']),
				(assembly.replace(' nop', '.segment "OTHER"'), ['wl_fn_s1']),
				(assembly.replace('wl_irq:', 'missing:'), ['wl_fn_s2'])):
			with self.subTest(names=names), self.assertRaises(ValueError):
				segment_functions(text, names)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('od65'), 'cc65 required')
	def test_generated_function_assembles_in_own_segment(self):
		tree, _ = analyze_tree(parse('func void helper():\n asm(\n nop\n )\nendfunc\nhelper()\n'))
		assembly = generate(tree, optimize_assembly_output=False)
		name = next(node['symbol'] for node in tree['body'] if node['kind'] == 'function')
		assembly = segment_functions(assembly, ['wl_fn_' + name])
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			segments = subprocess.check_output(['od65', '--dump-segments', str(root / 'program.o')], text=True)
			self.assertIn('"WL_FN_' + name.upper() + '"', segments)


if __name__ == '__main__':
	unittest.main()
