# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.whizlang.codegen import CodegenError, Generator, generate
from src.whizlang.parser import parse, parse_file
from src.whizlang.semantic import SemanticError
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
class CodegenTests(unittest.TestCase):
	def test_synthetic_execution(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source, expected in [
				('f8 flags = $80\nu8 bit_index = 7\nu8 out = 0\n'
				 'if flags[7] == 1:\n out += 1\nendif\n'
				 'if flags[bit_index] != 0:\n out += 2\nendif\n'
				 'bit_index = 8\nif flags[bit_index] == 0:\n out += 4\nendif\n'
				 'asm(\n lda out\n sta $00B\n jsr $F009\n)', 'wait counter=7\n'),
				('arr f8 fields = [$01, $80, $00]\nu8 element = 1\nu8 bit = 7\nu8 out = 0\n'
				 'if fields[element][bit]:\n out += 1\nendif\n'
				 'if fields[0][0] == 1:\n out += 2\nendif\n'
				 'if fields[2][3] == 0:\n out += 4\nendif\n'
				 'if fields[element][bit] != 1:\n out += 8\nendif\n'
				 'bit = 8\nif fields[element][bit]:\n out += 16\nendif\n'
				 'asm(\n lda out\n sta $00B\n jsr $F009\n)', 'wait counter=7\n'),
				('arr f8 fields = [$01, $80, $00]\nu8 element = 1\nu8 bit = 2\n'
				 'fields[element][bit] = true\nfields[0][0] = 0\n'
				 'asm(\n lda fields+2\n sta $00B\n jsr $F009\n'
				 ' lda fields+1\n sta $00B\n jsr $F009\n)', 'wait counter=132\nwait counter=0\n'),
				('f8 flags = [first=1 second=0]\nu8 out = 0\n'
				 'if flags[first]:\n out += 1\nendif\n'
				 'if flags[second] == 0:\n out += 2\nendif\n'
				 'if flags[first] != 0:\n out += 4\nendif\n'
				 'if flags[second] == 1:\n out += 8\nendif\n'
				 'asm(\n lda out\n sta $00B\n jsr $F009\n)', 'wait counter=7\n'),
				('b8 value = false\nf8 flags = [first=1]\nflags[first] = not flags[first]\n'
				 'if not value and (flags[first] or true):\n value = true\nendif\n'
				 'asm(\n lda value\n sta $00B\n jsr $F009\n lda flags\n sta $00B\n jsr $F009\n)',
				 'wait counter=1\nwait counter=0\n'),
				('b8 value = false\nf8 flags = [first=1 second=0]\n'
				 'flags[first] = ! flags[first]\nflags[second] = !flags[second]\n'
				 'value = !value\nasm(\n lda value\n sta $00B\n jsr $F009\n lda flags\n sta $00B\n jsr $F009\n)',
				 'wait counter=1\nwait counter=2\n'),
				('b8 value = false\nasm(\n lda #$80\n sta value\n)\n'
				 'value = !value\nasm(\n lda value\n sta $00B\n jsr $F009\n)', 'wait counter=0\n'),
				('const b8 inverted = !false\nasm(\n lda #inverted\n sta $00B\n jsr $F009\n)', 'wait counter=1\n'),
				('func b8 answer():\n return false\nendfunc\n'
				 'b8 result = !!answer()\nif !answer():\n result = !result\nendif\n'
				 'asm(\n lda result\n sta $00B\n jsr $F009\n)', 'wait counter=1\n'),
				('display_text("Hello", 8, 3)', 'call x=8 y=3 length=5 data=215F6C6C6F\n'),
				("display_text('A', 16, 7)", 'call x=16 y=7 length=1 data=3A\n'),
				('display_text("", 0, 0)', ''),
				('display_text("Hello", 248, 0)', ''),
				('display_text("' + 'A' * 32 + '", 0, 0)',
					'call x=0 y=0 length=32 data=' + '3A' * 32 + '\n'),
				('display_text("' + 'A' * 33 + '", 0, 0)', ''),
				('wait_n_irqs(0)', 'wait counter=255\n'),
				('wait_n_irqs(1)', 'wait counter=23\n'),
				('wait_n_irqs(23)', 'wait counter=1\n'),
				('wait_n_irqs(24)', 'wait counter=0\n'),
				('wait_n_irqs(25)', 'wait counter=0\nwait counter=23\n'),
				('wait_n_irqs(48)', 'wait counter=0\nwait counter=0\n'),
				('wait_n_irqs(255)', 'wait counter=0\n' * 10 + 'wait counter=9\n'),
				('wait_n_irqs(256)', 'wait counter=0\n' * 10 + 'wait counter=9\nwait counter=23\n'),
				('wait_n_irqs(300)', 'wait counter=0\n' * 10 + 'wait counter=9\nwait counter=0\nwait counter=3\n'),
				('f8 flags = [first=1 second=0 third=1]\n'
					'asm(\n sta $00B\n jsr $F009\n lda flags\n sta $00B\n jsr $F009\n)\n'
					'flags[first] = 0\nflags[1] = 1\nflags[third] = 1\n'
					'asm(\n lda flags\n sta $00B\n jsr $F009\n)',
					'wait counter=5\nwait counter=5\nwait counter=6\n'),
				('f8 flags = [first=1 second=0]\n'
					'asm(\n sta $00B\n jsr $F009\n lda flags\n sta $00B\n jsr $F009\n)',
					'wait counter=0\nwait counter=1\n'),
				('f8 flags = [first=1 second=0]\n'
					'asm(\n php\n pla\n and #$83\n sta $00B\n jsr $F009\n lda flags\n)', 'wait counter=3\n'),
				('f8 flags = [alpha=0 beta=0 gamma=0 delta=0 epsilon=0 zeta=0 eta=0 theta=1]\n'
					'asm(\n php\n pla\n and #$83\n sta $00B\n jsr $F009\n lda flags\n)', 'wait counter=129\n'),
				('u8 choose = 1\nf8 flags = [first=choose second=0]\n'
					'flags[second] = choose\nflags[choose] = 0\n'
					'asm(\n lda flags\n sta $00B\n jsr $F009\n)', 'wait counter=1\n'),
				('const u8 WAIT_VALUE = 5 + 6\nasm(\n lda #WAIT_VALUE\n sta $00B\n jsr $F009\n)',
					'wait counter=11\n'),
				('const arr u16 values = [$1234, $BEEF]\nu16 value = values[1]\n'
					'asm(\n lda value\n sta $00B\n jsr $F009\n lda value+1\n sta $00B\n jsr $F009\n)',
					'wait counter=239\nwait counter=190\n'),
				('u8 remaining = 3\nwhile remaining > 0:\n remaining -= 1\ndone\n'
					'asm(\n lda remaining\n sta $00B\n jsr $F009\n)', 'wait counter=0\n'),
			]:
				with self.subTest(source=source):
					path = root / 'main.wl'
					path.write_text('import text\nimport time\n' + source + '\n')
					tree, _ = analyze_tree(parse_file(path))
					assembly = root / 'program.s'
					assembly.write_text(generate(tree))
					obj, rom = root / 'program.o', root / 'program.bin'
					subprocess.run(['ca65', str(assembly), '-o', str(obj)], check=True)
					subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
					result = subprocess.run([str(runner), str(rom), '1' if expected.startswith('call ') else '0'],
						capture_output=True, text=True, check=True)
					self.assertEqual(result.stdout, expected)

	def test_unsupported_construct_reports_error(self):
		for source, message in (
			('for idx in -1..2:\nendfor\n', 'range bound is outside'),
			('f8 flags = [jump = 1]\nu8 value = flags[8]\n', 'bit index must be between 0 and 7'),
			('f8 flags = [jump = 1]\nu16 idx = 1\nu8 value = flags[idx]\n', 'dynamic bit index must be an 8-bit value'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source + ('asm(\n lda value\n)\n' if 'u8 value =' in source else '')))
				generate(tree)

	def test_byte_increment_and_decrement_fast_paths(self):
		cases = (
			('u8 value = 255\nvalue += 1\n', 'value', 0, 'adc #$01'),
			('s8 value = -128\nvalue -= 1\n', 'value', 127, 'sbc #$01'),
			('u8 value = $99\nasm(\n sed\n)\nvalue += 1\n', 'value', 0, 'adc #$01'),
		)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source, name, expected, fast_operation in cases:
				for enabled in (False, True):
					with self.subTest(source=source, optimized=enabled):
						tree, _ = analyze_tree(parse(source + f'asm(\n lda {name}\n sta $00B\n jsr $F009\n)\n'))
						assembly = generate(tree, optimize_assembly_output=enabled)
						self.assertEqual(fast_operation in assembly.lower(), enabled)
						(root / 'program.s').write_text(assembly)
						subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
						subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
						result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
						self.assertEqual(result.stdout, f'wait counter={expected}\n')

	def test_add_sub_fast_paths_skip_unused_arithmetic_scratch(self):
		cases = (
			('u16 value = 65535\nvalue += 2\n', 'value', 1),
			('u16 value = 0\nvalue -= 1\n', 'value', 65535),
			('s16 value = -32768\nvalue += -1\n', 'value', 32767),
			('p16 value = 1.5\nvalue += 0.5\n', 'value', 512),
		)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source, name, expected in cases:
				for enabled in (False, True):
					with self.subTest(source=source, optimized=enabled):
						readback = f'asm(\n lda {name}\n sta $00B\n jsr $F009\n'
						if '16 value' in source: readback += f' lda {name}+1\n sta $00B\n jsr $F009\n'
						tree, _ = analyze_tree(parse(source + readback + ')\n'))
						generator = Generator(tree)
						assembly = generator.generate(optimize_assembly_output=enabled)
						upper_scratch = f'sta ${generator.arithmetic + 2:04X}'
						self.assertEqual(upper_scratch in assembly, not enabled)
						(root / 'program.s').write_text(assembly)
						subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
						subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
						result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
						values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
						actual = values[0] | (values[1] << 8 if len(values) > 1 else 0)
						self.assertEqual(actual, expected)

	def test_word_literal_add_sub_uses_immediate_carry_chain(self):
		cases = (
			('u16 value = 65530\nu16 result = value + 10\n', 4),
			('u16 value = 3\nu16 result = value - 10\n', 65529),
			('s16 value = -32768\ns16 result = value + -1\n', 32767),
			('s16 value = 32767\ns16 result = value - -1\n', 32768),
			('p16 value = 1.5\np16 result = value + 0.5\n', 512),
		)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = root / 'runner'
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			for source, expected in cases:
				for enabled in (False, True):
					with self.subTest(source=source, optimized=enabled):
						readback = 'asm(\n lda result\n sta $00B\n jsr $F009\n lda result+1\n sta $00B\n jsr $F009\n)\n'
						tree, _ = analyze_tree(parse(source + readback))
						assembly = generate(tree, optimize_assembly_output=enabled)
						if enabled:
							self.assertIn(('adc' if '+' in source else 'sbc') + ' #$', assembly)
						(root / 'program.s').write_text(assembly)
						subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
						subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
						result = subprocess.run([str(runner), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
						values = [int(line.split('=')[1]) for line in result.stdout.splitlines()]
						self.assertEqual(values[0] | (values[1] << 8), expected)

	def test_constant_bitfield_fast_paths_and_interrupt_fallback(self):
		source = ('f8 flags = [first=1 second=0 third=1]\n'
			'flags[first] = 0\nflags[1] = 1\nasm(\n lda flags\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertNotIn('wl_bit_init_skip', assembly)
		self.assertNotIn('wl_bit_clear', assembly)
		self.assertIn('and #$FE', assembly)
		self.assertIn('ora #$02', assembly)
		irq_source = source + 'func irq observe():\n asm(\n lda flags\n)\nendfunc\n'
		tree, _ = analyze_tree(parse(irq_source))
		irq_assembly = generate(tree)
		self.assertNotIn('wl_bit_init_skip', irq_assembly)
		self.assertIn('\tlda #$00\n\tsta $0002', irq_assembly)

		conditions = ('u8 left = 4\nu8 right = 3\nf8 flags = [set=0 other=0]\n'
			'flags[set] = left > right\nasm(\n lda flags\n)\n')
		tree, warnings = analyze_tree(parse(conditions))
		self.assertFalse(any('b8 to b1' in warning or 'b1 to b8' in warning
			for warning in warnings))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertNotIn('wl_bit_store_', assembly)
		self.assertIn('wl_bit_condition_set_', assembly)
		self.assertIn('wl_bit_condition_clear_', assembly)
		self.assertIn('ora #$01', assembly)
		self.assertIn('and #$FE', assembly)

		direct = generate(analyze_tree(parse(
			'u8 left = 4\nu8 right = 3\nf8 flags = [set=0]\n'
			'flags[set] = left > right\n'))[0], optimize_assembly_output=True)
		self.assertNotIn('wl_compare_true_', direct)
		self.assertNotIn('wl_compare_false_', direct)

		combined = ('f8 flags = [left=0 right=0 result=0]\n'
			'flags[result] = flags[left] && flags[right]\n'
			'flags[result] = flags[left] || flags[right]\nasm(\n lda flags\n)\n')
		tree, warnings = analyze_tree(parse(combined))
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertFalse(warnings)
		self.assertIn('and #$03', assembly)
		self.assertIn('cmp #$03', assembly)
		self.assertNotIn('wl_logical_short_', assembly)
		self.assertNotIn('wl_bit_zero_', assembly)
		self.assertIn('bne wl_bit_condition_set_', assembly)
		init = ('u8 left = 4\nu8 right = 3\nf8 flags = [set=left > right other=0]\n'
			'asm(\n lda flags\n)\n')
		assembly = generate(analyze_tree(parse(init))[0], optimize_assembly_output=False)
		self.assertIn('wl_bit_init_set_', assembly)
		self.assertNotIn('wl_bit_init_skip_', assembly)

	def test_zero_graphic_literals_and_empty_comparison(self):
		source = (
			'glyph image = 0[glyph]\ntile tile_image = 0[tile]\n'
			'sprite sprite_image = 0[sprite]\n'
			'b8 glyph_empty = image == 0\n'
			'b8 tile_nonempty = 0 <> tile_image\n'
			'b8 sprite_empty = 0[sprite] == sprite_image\n'
			'func void use(glyph value):\nendfunc\nuse(0[glyph])\n'
			'asm(\n lda glyph_empty\n lda tile_nonempty\n lda sprite_empty\n)\n')
		tree, warnings = analyze_tree(parse(source))
		self.assertFalse(warnings)
		assembly = generate(tree)
		self.assertIn('wl_zero_glyph_', assembly)
		self.assertIn('wl_zero_tile_', assembly)
		self.assertIn('wl_zero_sprite_', assembly)
		self.assertIn('wl_graphic_empty_', assembly)
		self.assertIn('cpy #$08', assembly)
		self.assertIn('cpy #$10', assembly)
		self.assertIn('cpy #$40', assembly)

	def test_constant_collection_cannot_be_written(self):
		with self.assertRaisesRegex(SemanticError, 'cannot modify constant'):
			analyze_tree(parse('const str text = "AB"\ntext[0] = \'C\'\n'))

	def test_addressed_constant_requires_valid_constant_expression(self):
		for source, message in (
			('u8 variable = 1\nconst u8 item = variable\nu16 ptr = @item\n', 'requires constant values'),
			('const u8 first = second\nconst u8 second = first\nu16 ptr = @first\n', 'circular constant'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(CodegenError, message):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda ptr\n)\n'))
				generate(tree)

	def test_constant_array_storage_and_invalid_initializers(self):
		tree, _ = analyze_tree(parse('const arr u16 values = [$1234, $BEEF]\n'
			'u16 first = @values\nu16 second = @values\nasm(\n lda first\n lda second\n)\n'))
		assembly = generate(tree)
		self.assertEqual(sum(line.startswith('wl_constant_') and line.endswith(':') for line in assembly.splitlines()), 1)
		self.assertIn('.byte $02, $34, $12, $EF, $BE', assembly)
		for source, message in (
			('u8 variable = 1\nconst arr u8 values = [variable]\nu8 result = values[0]\n', 'requires constant values'),
			('const arr u8 values = [1]\nu8 result = values[1]\n', 'out of bounds'),
		):
			with self.subTest(source=source), self.assertRaisesRegex(SemanticError, message):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda result\n)\n'))
				generate(tree)

	def test_constant_array_literal_index_is_inlined(self):
		tree, _ = analyze_tree(parse('const arr u16 values = [$1234, $BEEF]\nu16 result = values[1]\n'
			'asm(\n lda result\n)\n'))
		assembly = generate(tree)
		self.assertIn('lda #$EF', assembly)
		self.assertIn('ldx #$BE', assembly)
		self.assertNotIn('wl_constant_', assembly)
		self.assertNotIn('\tasl a\n', assembly)

	def test_named_constant_and_constant_expression_array_indexes_are_inlined(self):
		for source, low, high in (
			('const u8 SLOT = 1\nconst arr u8 values = [7, 42]\nu8 result = values[SLOT]\n',
				'$2A', None),
			('const u8 SLOT = 1\nconst arr u16 values = [$1234, $BEEF]\nu16 result = values[SLOT + 0]\n',
				'$EF', '$BE'),
		):
			with self.subTest(source=source):
				tree, _ = analyze_tree(parse(source + 'asm(\n lda result\n)\n'))
				assembly = generate(tree)
				self.assertIn(f'lda #{low}', assembly)
				if high is not None: self.assertIn(f'ldx #{high}', assembly)
				self.assertNotIn('wl_constant_', assembly)

	def test_dynamic_and_addressed_constant_array_indexes_retain_storage(self):
		for source in (
			'const arr u8 values = [7, 42]\nu8 idx = 1\nu8 result = values[idx]\n'
			'asm(\n lda result\n)\n',
			'const arr u16 values = [$1234, $BEEF]\nu16 address = @values[1]\n'
			'asm(\n lda address\n)\n',
		):
			with self.subTest(source=source):
				tree, _ = analyze_tree(parse(source))
				assembly = generate(tree)
				self.assertIn('wl_constant_', assembly)

	def test_u8_index_into_word_array_builds_pointer_without_word_scratch(self):
		tree, _ = analyze_tree(parse('arr u16 values = [1000, 2000]\nu8 idx = 1\nu16 result = values[idx]\n'
			'asm(\n lda result\n)\n'))
		assembly = generate(tree)
		self.assertIn('\tasl a\n\ttay\n\tlda #$00\n\trol a\n\ttax\n\ttya\n\tclc\n\tadc #$', assembly)
		self.assertNotIn('\tldx #$00\n\tasl a\n\ttay\n\ttxa\n\trol a', assembly)

	def test_generate_same_tree_twice(self):
		tree, _ = analyze_tree(parse_file(ROOT / 'src/whizlang/examples/hello.wl'))
		self.assertEqual(generate(tree), generate(tree))

	def test_scalar_constant_addresses_and_rom_bytes(self):
		source = '''
const u8 first = $A5
const s8 negative = -2
const u16 big = $BEEF
const s16 signed_word = -300
const p8 small_fixed = 1.5 * 2.5
const p16 large_fixed = 1.5 * 2.5
const c8 letter = 'A'
const b8 yes = true
const f8 bits = $80
const f8 named_bits = [jump = 1, run = 0, shoot = 1]
const u16 derived = 1000 + 234
const s8 signed_base = -6
const s8 signed_quotient = signed_base / 2
const u16 extended = signed_base
const p8 fixed_base = 1.5
const p8 fixed_sum = fixed_base + 0.5
const u8 unused = 77
func u8 peek(u16 ptr, u8 offset):
    u8 result
    asm(
        lda ptr
        sta $000
        lda ptr+1
        sta $001
        ldy offset
        lda ($000),y
        sta result
    )
    return result
endfunc
func void report(u8 data):
    asm(
        lda data
        sta $00B
        jsr $F009
    )
endfunc
report(peek(@first, 0))
report(peek(@negative, 0))
report(peek(@big, 0))
report(peek(@big, 1))
report(peek(@signed_word, 0))
report(peek(@signed_word, 1))
report(peek(@small_fixed, 0))
report(peek(@large_fixed, 0))
report(peek(@large_fixed, 1))
report(peek(@letter, 0))
report(peek(@yes, 0))
report(peek(@bits, 0))
report(peek(@named_bits, 0))
report(peek(@derived, 0))
report(peek(@derived, 1))
report(peek(@signed_quotient, 0))
report(peek(@extended, 0))
report(peek(@extended, 1))
report(peek(@fixed_sum, 0))
report(@first == @first)
'''
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertEqual(sum(line.startswith('wl_constant_') and line.endswith(':') for line in assembly.splitlines()), 14)
		self.assertEqual(assembly, generate(tree))
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner, program, obj, rom = (root / name for name in ('runner', 'program.s', 'program.o', 'program.bin'))
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(runner)], check=True)
			config = root / 'link.cfg'
			config.write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			program.write_text(assembly)
			subprocess.run(['ca65', str(program), '-o', str(obj)], check=True)
			subprocess.run(['ld65', '-C', str(config), str(obj), '-o', str(rom)], check=True)
			result = subprocess.run([str(runner), str(rom), '0'], capture_output=True, text=True, check=True)
			self.assertEqual([int(line.split('=')[1]) for line in result.stdout.splitlines()],
				[165, 254, 239, 190, 212, 254, 60, 192, 3, 58, 1, 128, 5, 210, 4, 253, 250, 0, 32, 1])

	def test_inline_constants_and_byte_array_subtraction(self):
		source = ('const u8 BASE = $0B\nconst u16 PORT = $5000 + 1\n'
			'arr u8 values = [30]\nvalues[0] -= 24\n'
			'asm(\n lda #BASE\n sta BASE\n sta PORT\n ; BASE remains a comment\n)\n')
		tree, _ = analyze_tree(parse(source))
		assembly = generate(tree)
		self.assertIn('lda #$0B', assembly)
		self.assertIn('sta $0B', assembly)
		self.assertIn('sta $5001', assembly)
		self.assertIn('; BASE remains a comment', assembly)
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory)
			(path / 'program.s').write_text(assembly)
			subprocess.run(['ca65', str(path / 'program.s'), '-o', str(path / 'program.o')], check=True)


if __name__ == '__main__': unittest.main()
