# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.rom_sections import segment_functions
from src.whizlang.typecheck import analyze_tree


class RomSectionsTests(unittest.TestCase):
	def test_function_segmentation_and_rejections(self):
		assembly = '.segment "CODE"\nwl_fn_s1:\n nop\n rts\nwl_fn_s2:\n rts\nwl_irq:\n rts\n'
		result = segment_functions(assembly, ['wl_fn_s1'])
		self.assertIn('.segment "WL_FN_S1"\nwl_fn_s1:', result)
		self.assertIn('.segment "CODE"\nwl_fn_s2:', result)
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
