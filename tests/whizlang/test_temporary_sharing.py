# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""Execute nested calls and scoped assembly with reusable temporary slots."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.typecheck import analyze

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(tool) for tool in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class TemporaryExecutionTests(unittest.TestCase):
	def test_nested_calls_and_shadowed_assembly_names(self):
		source = '''func void inner():
 temp u8 count = 22
 asm(
  lda count
  sta $00B
  jsr $F009
 )
endfunc
func void outer():
 temp u8 count = 11
 inner()
 if true:
  temp u8 count = 33
  asm(
   lda count
   sta $00B
   jsr $F009
  )
 fi
 asm(
  lda count
  sta $00B
  jsr $F009
 )
endfunc
outer()
'''
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(generate(tree))
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout, 'wait counter=22\nwait counter=33\nwait counter=11\n')
