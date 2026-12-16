# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import generate
from src.whizlang.parser import parse
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class CompoundArithmeticTests(unittest.TestCase):
	def test_cpu_results(self):
		cases = [
			('u8', 250, '+=', 10, 4), ('u16', 65535, '+=', 2, 1),
			('u8', 0, '-=', 1, 255), ('u16', 0, '-=', 1, 65535),
			('u8', 200, '*=', 3, 88), ('u16', 50000, '*=', 3, 18928),
			('u8', 254, '/=', 3, 84), ('u16', 65535, '/=', 255, 257),
			('u8', 254, '%=', 3, 2), ('u16', 65535, '%=', 256, 255),
			('u8', 7, '/=', 0, 0), ('u16', 7, '%=', 0, 0),
			('s8', -7, '/=', 3, 254), ('s8', -7, '%=', 3, 255),
			('s16', -7, '/=', -3, 2), ('s16', -7, '%=', -3, 65535),
			('s16', -32768, '/=', -1, 32768),
			('p8', 1.5, '+=', 2.25, 60), ('p16', 1.5, '-=', 0.5, 256),
			('p8', 1.5, '*=', 2.5, 60), ('p16', 1.5, '*=', 2.5, 960),
			('p8', 1.5, '/=', 2.0, 12), ('p16', 1.5, '/=', 2.0, 192),
			('p8', 1.5, '%=', 1.0, 8), ('p16', 1.5, '%=', 1.0, 128),
			('p16', 1.5, '/=', 0.0, 0),
			('p8', 1.125, '*=', 1.125, 20), ('p16', 1.0, '/=', 3.0, 85),
			('u16', 7, '/=', 0, 0), ('u8', 7, '%=', 0, 0),
		]
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for type_name, initial, operator, operand, expected in cases:
				with self.subTest(type=type_name, initial=initial, op=operator, operand=operand):
					source = f'{type_name} value = {initial}\nvalue {operator} {operand}\nasm(\n lda value\n sta $00B\n jsr $F009\n'
					if type_name in ('u16', 's16', 'p16'):
						source += ' lda value+1\n sta $00B\n jsr $F009\n'
					source += ')\n'
					tree, _ = analyze_tree(parse(source))
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
					actual = values[0] | (values[1] << 8 if len(values) > 1 else 0)
					self.assertEqual(actual, expected)
			additional = [
				('u16 value = 65535\nvalue = value + 2\n', 'value', 2, 1),
				('u16 value = 256\nvalue = value - 257\n', 'value', 2, 65535),
				('u16 first = 1000\nu16 second = 300\nu16 value = first + (second - 45)\n', 'value', 2, 1255),
				('s8 small = -1\nu16 value = 1\nvalue = value + small\n', 'value', 2, 256),
				('u16 value = 4\nvalue = value + value\n', 'value', 2, 8),
				('u16 value = 7\nvalue += value + 2\n', 'value', 2, 16),
				('u16 value = 0\nfunc void set(u16 number):\n value = number\nendfunc\nset(300 + 1000)\n', 'value', 2, 1300),
				('arr u16 values = [500]\nvalues[0] = 1234\n', 'values+1', 2, 1234),
				('s8 other = -1\nu16 value = 1\nvalue += other\n', 'value', 2, 256),
				('arr u16 values = [500]\nvalues[0] /= 4\n', 'values+1', 2, 125),
				('const p8 factor = 2.5\np8 value = 1.5\nvalue *= factor\n', 'value', 1, 60),
				('const s8 divisor = -3\ns8 value = -7\nvalue %= divisor\n', 'value', 1, 255),
			]
			for source, address, width, expected in additional:
				with self.subTest(source=source):
					source += f'asm(\n lda {address}\n sta $00B\n jsr $F009\n'
					if width == 2: source += f' lda {address}+1\n sta $00B\n jsr $F009\n'
					source += ')\n'
					tree, _ = analyze_tree(parse(source))
					assembly, obj, rom = root / 'program.s', root / 'program.o', root / 'program.bin'
					assembly.write_text(generate(tree))
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
					values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
					self.assertEqual(values[0] | (values[1] << 8 if width == 2 else 0), expected)


if __name__ == '__main__': unittest.main()
