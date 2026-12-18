# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Known-address graphic copy code and execution timing."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.whizlang.codegen import Generator, generate
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class GraphicCopyOptimizationTests(unittest.TestCase):
	def test_known_sources_match_generic_copy_and_reduce_cycles(self):
		original_copy = Generator.copy_graphic
		def generic_copy(generator, *args):
			enabled = generator.optimize_assembly_output
			generator.optimize_assembly_output = False
			try: return original_copy(generator, *args)
			finally: generator.optimize_assembly_output = enabled

		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner = runner.replace('int completed = machine.cpu.pc == 0x5FFF;',
				'fprintf(stderr, "cycles=%llu\\n", (unsigned long long)machine.cpu.cycles);\n\tint completed = machine.cpu.pc == 0x5FFF;')
			(root / 'runner.c').write_text(runner)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for type_name, size in (('glyph', 8), ('tile', 16), ('sprite', 64)):
				for constant in (False, True):
					with self.subTest(type=type_name, constant=constant):
						values = ' '.join('$%02X' % (i + 1) for i in range(size))
						source = (f'{"const " if constant else ""}{type_name} original = [{values}]\n'
							f'{type_name} target = original\ntarget = target\n'
							f'asm(\n lda target\n sta $00B\n jsr $F009\n lda target+{size - 1}\n sta $00B\n jsr $F009\n)\n')
						tree, _ = analyze(source)
						optimized = generate(tree)
						with patch.object(Generator, 'copy_graphic', generic_copy): generic = generate(tree)
						self.assertNotEqual(optimized, generic)
						results = []
						for assembly in (generic, optimized):
							(root / 'program.s').write_text(assembly)
							subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
							subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
							result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
							self.assertEqual(result.stdout, f'wait counter=1\nwait counter={size}\n')
							results.append(int(re.search(r'cycles=(\d+)', result.stderr).group(1)))
						self.assertLessEqual(results[1], results[0] - 2 * size)

	def test_reference_sources_keep_indirect_copy(self):
		source = ('const glyph original = [$01 $02 $03 $04 $05 $06 $07 $08]\n'
			'func glyph duplicate(glyph image):\n glyph work = image\n return work\nendfunc\n'
			'glyph target = duplicate(original)\nasm(\n lda target\n)\n')
		tree, _ = analyze(source)
		assembly = generate(tree)
		self.assertRegex(assembly, r'wl_glyph_copy_\d+:\n\s*lda \(\$[0-9A-F]+\),y')
