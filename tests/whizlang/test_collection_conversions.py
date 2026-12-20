# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""String and byte-array conversion tests."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.allocator import Allocator, collection_limit
from src.whizlang.codegen import Generator, generate
from src.whizlang.parser import parse_file
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze, analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class CollectionConversionTests(unittest.TestCase):
	def test_types_and_invalid_sources(self):
		for element in ('u8', 's8', 'p8', 'c8', 'b8', 'f8'):
			with self.subTest(element=element):
				tree, warnings = analyze(f'str text = "AB"\narr {element} values = text[arr {element}]\nstr copy = values[str]\n')
				self.assertEqual(tree['body'][1]['value']['inferred_element_type'], element)
				self.assertFalse(warnings)
				generate(tree)
		for source in (
			'str text = "A"\narr u16 values = text[arr u16]\n',
			'arr u16 values = [1]\nstr text = values[str]\n',
			'arr u8 values = [1]\narr s8 output = values[arr s8]\n',
			'str text = "A"\narr u8 values = "A"[arr u8]\n',
		):
			with self.subTest(source=source), self.assertRaises(SemanticError): analyze(source)

	def test_parameter_conversion_uses_program_collection_bound(self):
		source = ("func void process(str value):\n arr u8 converted = value[arr u8]\n"
			" asm(\n lda converted\n )\nendfunc\n"
			"arr u8 longer = [1, 2, 3, 4, 5, 6]\nprocess(\"AB\")\n")
		tree, _ = analyze(source)
		self.assertEqual(collection_limit(tree), 6)
		entries = Allocator().allocate(tree)
		self.assertEqual(next(e['size'] for e in entries if e['name'] == 'converted'), 7)
		# A direct literal argument must count, even without any named string.
		tree, _ = analyze('func void use(str value):\n arr u8 converted = value[arr u8]\n asm(\n lda converted\n )\nendfunc\nuse("ABCDEFGHI")\n')
		self.assertEqual(collection_limit(tree), 9)
		self.assertEqual(next(e['size'] for e in Allocator().allocate(tree) if e['name'] == 'converted'), 10)

	def test_imported_collections_contribute_to_bound(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'shared.wl').write_text('const str largest = "ABCDEFGHIJK"\n')
			(root / 'main.wl').write_text('import ./shared\n')
			tree, _ = analyze_tree(parse_file(root / 'main.wl'))
			self.assertEqual(collection_limit(tree), 11)

	def test_parameter_conversion_temporary_and_opaque_fallback(self):
		source = ('func void consume(arr u8 values):\n asm(\n lda values\n )\nendfunc\n'
			'func void process(str text):\n consume(text[arr u8])\nendfunc\nprocess("ABC")\n')
		tree, _ = analyze(source)
		generator = Generator(tree)
		self.assertEqual([capacity for _, capacity in generator.collection_conversions.values()], [3])
		with_irq, _ = analyze(source + 'func irq tick():\nendfunc\n')
		self.assertIn('wl_irq:', generate(with_irq))
		for extra in ('asm(\n jsr unknown_routine\n)\n',
				'func void alter(str text):\n asm(\n sta text+1\n )\nendfunc\n',
				'func void alter(str text):\n asm(\n : sta text+1\n )\nendfunc\n'):
			with self.subTest(extra=extra):
				tree, _ = analyze(source + extra)
				self.assertEqual(collection_limit(tree), 255)

	def test_maximum_length_converts_directly(self):
		source = 'const str text = "' + 'A' * 255 + '"\narr u8 values = text[arr u8]\nasm(\n lda values+255\n)\n'
		tree, _ = analyze(source)
		assembly = generate(tree)
		self.assertIn('collection_convert', assembly)

	@unittest.skipUnless(all(shutil.which(tool) for tool in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_execution_and_constant_conversions(self):
		source = '''str text = "AB"
arr u8 values = text[arr u8]
arr u8 longer = [58, 59, 60, 61, 62]
str copied = values[str]
arr b8 truth = text[arr b8]
arr b8 noisy = [false, false]
asm(
 lda #$02
 sta noisy+1
 lda #$00
 sta noisy+2
)
str booltext = noisy[str]
const str original = "CD"
const arr u8 constvalues = original[arr u8]
const str constantcopy = constvalues[str]
const u8 first = constvalues[0]
const c8 firstchar = constantcopy[0]
func void report(u8 value):
 asm(
 lda value
 sta $00B
 jsr $F009
 )
endfunc
func void reporttext(str value):
 report(value[len])
 report(value[0][u8])
endfunc
func void mutate(str value):
 value[0] = 'Z'
endfunc
func void forward(arr u8 inputvalue):
 reporttext(inputvalue[str])
endfunc
func void textlen(str inputvalue):
 report(inputvalue[arr u8][len])
endfunc
mutate(values[str])
report(values[len])
report(values[0])
report(values[1])
report(copied[0][u8])
report(truth[0][u8])
report(booltext[0][u8])
report(booltext[1][u8])
report(first)
report(firstchar[u8])
reporttext(constantcopy)
reporttext(values[str])
report(text[arr u8][1])
forward(values)
forward(longer)
textlen("HELLOTHERE")
arr u8 empty_values = []
values = empty_values
report(values[str][len])
'''
		tree, _ = analyze(source)
		assembly = generate(tree)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-o', str(root / 'runner')], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			(root / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
			self.assertEqual(values, [2, 58, 59, 58, 1, 1, 0, 60, 60, 2, 60, 2, 58, 59, 2, 58, 5, 58, 10, 0])
