# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from src.whizlang.graphics_bank import GraphicsBank
from src.whizlang.allocator import Allocator
from src.whizlang.codegen import CodegenError, Generator, generate
from src.whizlang.typecheck import analyze
from src.whizlang.semantic import SemanticError
from src.whizlang.parser import parse_file
from src.whizlang.typecheck import analyze_tree

ROOT = Path(__file__).resolve().parents[2]


class GraphicsBankTests(unittest.TestCase):
	def test_multi_sprite_allocation_map_matches_codegen(self):
		blank = ' '.join(['................'] * 16)
		source = f'''sprite first = [{blank}]
sprite second = [{blank}]
u8 a = first[sel]
u8 b = second[sel]
asm(
 lda a
 sta $021
 lda b
 sta $029
)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		allocations = Allocator().allocate(tree)
		assets = [entry for entry in allocations if entry['category'] == 'graphics_asset']
		self.assertEqual(len(assets), 2)
		for entry in assets:
			index = generator.multi_bank_indices[entry['symbol']]
			self.assertEqual(entry['selector'], index * 4)
			self.assertEqual(entry['address'], generator.multi_bank_bases[0] + index * 32)
			self.assertEqual(entry['plane_one_address'], generator.multi_bank_bases[1] + index * 32)
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / 'game.wl'
			path.write_text(source, encoding='ascii')
			result = subprocess.run(['python3', str(ROOT / 'src/whizlang/allocator.py'), str(path)],
				capture_output=True, text=True, check=True)
			cli_assets = [entry for entry in json.loads(result.stdout)['allocations'] if entry['category'] == 'graphics_asset']
			for entry, cli in zip(assets, cli_assets):
				self.assertEqual(cli['address'], f"${entry['address']:04X}")
				self.assertEqual(cli['plane_one_address'], f"${entry['plane_one_address']:04X}")
				self.assertEqual(cli['selector'], entry['selector'])

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_three_sprite_bank_updates_through_shared_parameter(self):
		blank = ' '.join(['................'] * 16)
		first = ' '.join(['1111111122222222'] * 8 + ['3333333311111111'] * 8)
		second = ' '.join(['3333333311111111'] * 8 + ['2222222233333333'] * 8)
		third = ' '.join(['2222222233333333'] * 8 + ['1111111122222222'] * 8)
		source = f'''import graphics
sprite first = [{blank}]
sprite second = [{blank}]
sprite third = [{blank}]
const sprite first_source = [{first}]
const sprite second_source = [{second}]
const sprite third_source = [{third}]
func void update(sprite graphic, const sprite source):
 graphic = source
endfunc
update(first, first_source)
update(second, second_source)
update(third, third_source)
u8 first_selector = first[sel]
u8 second_selector = second[sel]
u8 third_selector = third[sel]
disable_all_compositor_records()
set_graphics_bank_bases(first[p0], third[p1])
asm(
 lda #$10
 sta $021
 sta $022
 sta $02A
 sta $032
 lda first_selector
 sta $023
 lda #$30
 sta $029
 lda second_selector
 sta $02B
 lda #$50
 sta $031
 lda third_selector
 sta $033
)
process_compositor_records()
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'game.wl').write_text(source, encoding='ascii')
			tree, _ = analyze_tree(parse_file(root / 'game.wl'))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(ROOT / 'tests/whizlang/compositor_runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				(root / 'game.s').write_text(generate(tree, optimize_assembly_output=optimized), encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin'), 'superwide'], capture_output=True, text=True, check=True)
				expected = ['FF0000FF' + '0000' * 2 + 'FFFFFF00' + '0000' * 2 + '00FFFFFF'] * 8
				expected += ['FFFFFF00' + '0000' * 2 + '00FFFFFF' + '0000' * 2 + 'FF0000FF'] * 8
				self.assertEqual(result.stdout.splitlines(), expected)
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_two_writable_sprites_share_planes_and_update_independently(self):
		blank = ' '.join(['................'] * 16)
		left = ' '.join(['1111111122222222'] * 8 + ['3333333311111111'] * 8)
		right = ' '.join(['3333333311111111'] * 8 + ['2222222233333333'] * 8)
		source = f'''import graphics
sprite first = [{blank}]
sprite second = [{blank}]
const sprite left_image = [{left}]
const sprite right_image = [{right}]
func void update_first(sprite graphic):
 graphic = left_image
endfunc
func void update_second(sprite graphic):
 graphic = right_image
endfunc
func void place_first(sprite graphic):
 u8 selected_first = graphic[sel]
 asm(
  lda #$10
  sta $021
  sta $022
  lda selected_first
  sta $023
 )
endfunc
func void place_second(sprite graphic):
 u8 selected_second = graphic[sel]
 asm(
  lda #$30
  sta $029
  lda #$10
  sta $02A
  lda selected_second
  sta $02B
 )
endfunc
first = left_image
second = right_image
update_first(first)
update_second(second)
disable_all_compositor_records()
set_graphics_bank_bases(first[p0], second[p1])
place_first(first)
place_second(second)
process_compositor_records()
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'game.wl').write_text(source, encoding='ascii')
			tree, _ = analyze_tree(parse_file(root / 'game.wl'))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/compositor_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				generator = Generator(tree)
				self.assertEqual(len(generator.multi_bank_indices), 2)
				(root / 'game.s').write_text(generator.generate(optimize_assembly_output=optimized), encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				for mode in ('wide', 'wide_irq', 'wide_nmi'):
					with self.subTest(optimized=optimized, mode=mode):
						result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin'), mode], capture_output=True, text=True, check=True)
						self.assertEqual(result.stdout.splitlines(), ['FF0000FF' + '0000' * 2 + 'FFFFFF00'] * 8 +
							['FFFFFF00' + '0000' * 2 + '00FFFFFF'] * 8)

	def test_multiple_writable_sprites_reject_dual_layout(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite first = [{rows}]
sprite second = [{rows}]
u8 sela = first[sel]
u8 selb = second[sel]
u16 ptr = @second
asm(
 lda sela
 lda selb
 lda ptr
)
'''
		tree, _ = analyze(source)
		with self.assertRaisesRegex(CodegenError, "mutable sprite 'second' requires both"):
			generate(tree)

	def test_three_writable_sprites_get_sequential_slots_and_disjoint_planes(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite first = [{rows}]
sprite second = [{rows}]
sprite third = [{rows}]
u8 sela = first[sel]
u8 selb = second[sel]
u8 selc = third[sel]
asm(
 lda sela
 lda selb
 lda selc
)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		images = [n for n in generator.tree['body'] if n.get('name') in ('first', 'second', 'third')]
		self.assertEqual([generator.multi_bank_indices[n['symbol']] * 4 for n in images], [0, 4, 8])
		self.assertEqual([generator.addresses[n['symbol']] for n in images],
			[generator.multi_bank_bases[0] + i * 32 for i in range(3)])
		planes = [e for e in generator.allocator.entries if e['category'] == 'graphics_bank']
		self.assertEqual([e['size'] for e in planes], [96, 96])
		self.assertTrue(planes[0]['address'] + 96 <= planes[1]['address'] or planes[1]['address'] + 96 <= planes[0]['address'])
		generator.generate()

	def test_writable_sprite_bank_uses_released_f027_workspace(self):
		rows = ' '.join(['................'] * 16)
		names = ('first', 'second', 'third', 'fourth', 'fifth')
		selectors = ('sela', 'selb', 'selc', 'seld', 'sele')
		source = ''.join(f'sprite {name} = [{rows}]\n' for name in names)
		source += ''.join(f'u8 {sel} = {name}[sel]\n' for name, sel in zip(names, selectors))
		source += 'asm(\n' + ''.join(f' lda {sel}\n' for sel in selectors) + ')\n'
		tree, _ = analyze(source)
		generator = Generator(tree)
		planes = [entry for entry in generator.allocator.entries
			if entry['category'] == 'graphics_bank']
		self.assertEqual([entry['size'] for entry in planes], [160, 160])
		self.assertTrue(planes[0]['address'] + 160 <= planes[1]['address'] or
			planes[1]['address'] + 160 <= planes[0]['address'])
	def test_returned_tile_can_be_a_singleton_bank_argument(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile original = [{rows}]
func tile make_tile():
 return original
endfunc
func u8 selector_of(tile graphic):
 return graphic[sel]
endfunc
u8 result = selector_of(make_tile())
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		self.assertIsNotNone(generator.banked_return_id)
		self.assertEqual(generator.symbols[generator.writable_bank_symbol]['type'], 'tile')
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertNotIn('wl_graphics_plane_0:', assembly)
		self.assertNotIn('bank_return_swap', assembly)

	def test_returned_sprite_cannot_require_both_layouts_or_multiple_banks(self):
		rows = ' '.join(['................'] * 16)
		prefix = f'''const sprite original = [{rows}]
func sprite make_sprite():
 return original
endfunc
'''
		sources = (
			(prefix + 'func u16 use(sprite graphic):\n return @graphic + graphic[sel]\nendfunc\nu16 result = use(make_sprite())\n', 'both F015'),
			(prefix + 'func u8 use(sprite graphic):\n return graphic[sel]\nendfunc\nu8 a_value = use(make_sprite())\nu8 b_value = use(make_sprite())\n', 'cannot currently be mixed'),
		)
		for source, error in sources:
			with self.subTest(error=error):
				tree, _ = analyze(source)
				with self.assertRaisesRegex(CodegenError, error): generate(tree)
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_f027_uses_writable_sprite_initialization_and_assignment(self):
		initial = ' '.join(['1111111111111111'] * 16)
		replacement = ' '.join(['1111111122222222'] * 8 + ['3333333311111111'] * 8)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/compositor_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for assignment in ('none', 'parameter', 'returned', 'argument'):
				data = initial if assignment != 'none' else replacement
				maker = 'func sprite make_sprite():\n return replacement\nendfunc\n' if assignment == 'returned' else ''
				source_value = 'make_sprite()' if assignment == 'returned' else 'replacement'
				update = f'''const sprite replacement = [{replacement}]
{maker}
func void update(sprite graphic):
 graphic = {source_value}
endfunc
func void update_forward(sprite graphic):
 update(graphic)
endfunc
update_forward(image)
''' if assignment in ('parameter', 'returned') else ''
				if assignment == 'argument':
					declaration = f'const sprite replacement = [{replacement}]\nfunc sprite make_sprite():\n return replacement\nendfunc\n'
					invocation = 'u8 count = 0\nwhile count < 2:\n forward(make_sprite())\n count += 1\ndone'
				else:
					declaration = f'sprite image = [{data}]\n{update}image = image\n'
					invocation = 'forward(image)'
				source = f'''import graphics
{declaration}
func void configure(sprite graphic):
 u8 selected = graphic[sel]
 set_graphics_bank_bases(graphic[p0], graphic[p1])
 asm(
  jsr $F030
  lda #$10
  sta $021
  sta $022
  lda selected
  sta $023
 )
endfunc
func void forward(sprite graphic):
 configure(graphic)
endfunc
disable_all_compositor_records()
{invocation}
process_compositor_records()
'''
				(root / 'game.wl').write_text(source, encoding='ascii')
				tree, _ = analyze_tree(parse_file(root / 'game.wl'))
				for optimized in (False, True):
					(root / 'game.s').write_text(generate(tree, optimize_assembly_output=optimized), encoding='ascii')
					subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
					subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
					modes = (None, 'irq', 'nmi') if assignment in ('parameter', 'returned') else (None,)
					for mode in modes:
						command = [str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin')]
						if mode: command.append(mode)
						with self.subTest(assignment=assignment, optimized=optimized, interrupt=mode):
							result = subprocess.run(command, capture_output=True, text=True, check=True)
							self.assertEqual(result.stdout.splitlines(), ['FF0000FF' + '0000' * 3] * 8 + ['FFFFFF00' + '0000' * 3] * 8)

	def test_writable_sprite_rejects_opaque_assembly(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite image = [{rows}]
u8 selected = image[sel]
asm(
 lda selected
 lda ($16),y
)
'''
		tree, _ = analyze(source)
		with self.assertRaisesRegex(CodegenError, 'known, non-aliasing memory access'):
			generate(tree)

	def test_writable_sprite_allows_fixed_input_bios_services(self):
		rows = ' '.join(['................'] * 16)
		for service in ('$F000', '$F003', '$F006', '$F009', '$F00C', '$F00F',
			'$F024', '$F027', '$F02A', '$F02D', '$F030', '$F033'):
			source = f'sprite image = [{rows}]\nu8 selected = image[sel]\nasm(\n lda selected\n jsr {service}\n)\n'
			with self.subTest(service=service):
				tree, _ = analyze(source)
				self.assertIn(f'jsr {service}', generate(tree, optimize_assembly_output=False))

	def test_writable_sprite_rejects_unchecked_pointer_services(self):
		rows = ' '.join(['................'] * 16)
		for service in ('$F012', '$F015', '$F018', '$F01E'):
			source = f'sprite image = [{rows}]\nu8 selected = image[sel]\nasm(\n lda selected\n jsr {service}\n)\n'
			with self.subTest(service=service):
				tree, _ = analyze(source)
				with self.assertRaisesRegex(CodegenError, 'known, non-aliasing memory access'):
					generate(tree)
	def test_writable_tile_reuses_its_ram_as_its_own_bank(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''tile image = [{rows}]
u8 selected = image[sel]
u16 basezero = image[p0]
u16 baseone = image[p1]
u16 address = @image
asm(
 lda selected
 lda basezero
 lda baseone
 lda address
)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		image = next(n for n in generator.tree['body'] if n.get('name') == 'image')
		address = generator.addresses[image['symbol']]
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertIn(f'\tlda #${address & 255:02X}\n\tldx #${address >> 8:02X}', assembly)
		self.assertIn(f'\tlda #${(address + 8) & 255:02X}\n\tldx #${(address + 8) >> 8:02X}', assembly)
		self.assertNotIn('wl_graphics_plane_0:', assembly)

	def test_writable_tile_bank_rejects_other_banked_graphics_in_either_order(self):
		rows = ' '.join(['11111111'] * 8)
		declarations = f'tile image = [{rows}]\nconst tile icon = [{rows}]\n'
		for first, second in (('image', 'icon'), ('icon', 'image')):
			source = declarations + f'u8 a_value = {first}[sel]\nu8 b_value = {second}[sel]\nasm(\n lda a_value\n lda b_value\n)\n'
			with self.subTest(first=first):
				tree, _ = analyze(source)
				with self.assertRaisesRegex(CodegenError, 'cannot currently be mixed'):
					generate(tree)

	def test_writable_parameter_bank_rejects_multiple_assets(self):
		rows = ' '.join(['11111111'] * 8)
		function = 'func u8 selected(tile graphic):\n return graphic[sel]\nendfunc\n'
		for other in ('tile', 'const tile'):
			source = (f'tile image = [{rows}]\n{other} extra = [{rows}]\n' + function +
				'u8 first = selected(image)\nu8 second = selected(extra)\nasm(\n lda first\n lda second\n)\n')
			with self.subTest(other=other):
				tree, _ = analyze(source)
				with self.assertRaisesRegex(CodegenError, 'cannot currently be mixed'):
					generate(tree)

	def test_writable_sprite_parameter_accepts_bank_layout_assignment(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite image = [{rows}]
const sprite replacement = [{rows}]
func void update(sprite graphic):
 graphic = replacement
 u8 selected = graphic[sel]
 asm(
  lda selected
 )
endfunc
update(image)
'''
		tree, _ = analyze(source)
		self.assertIn('wl_fn_', generate(tree, optimize_assembly_output=False))

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_f027_uses_updated_writable_tile(self):
		initial = ' '.join(['11111111'] * 8)
		replacement = ' '.join(['22222222'] * 8)
		source = f'''import graphics
tile image = [{initial}]
const tile replacement = [{replacement}]
func void update(tile graphic):
 graphic = replacement
endfunc
func void configure(tile graphic):
 u8 selected = graphic[sel]
 set_graphics_bank_bases(graphic[p0], graphic[p1])
 asm(
  lda #$30
  sta $061
  lda #$10
  sta $062
  lda selected
  sta $063
 )
endfunc
update(image)
disable_all_compositor_records()
configure(image)
process_compositor_records()
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'game.wl').write_text(source, encoding='ascii')
			tree, _ = analyze_tree(parse_file(root / 'game.wl'))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/compositor_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				(root / 'game.s').write_text(generate(tree, optimize_assembly_output=optimized), encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin')], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout.splitlines(), ['0000' * 4 + '00FF'] * 8 + ['0000' * 5] * 8)
	def test_bank_only_parameter_omits_native_copy_without_assembly(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
func u8 read_selector(sprite graphic):
 return graphic[sel]
endfunc
func u8 forward(sprite graphic):
 return read_selector(graphic)
endfunc
u8 value = forward(image)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		for function in (n for n in generator.tree['body'] if n['kind'] == 'function'):
			self.assertTrue(function['parameters'][0].get('bank_selector_only'))
			self.assertNotIn(function['parameters'][0]['symbol'], generator.addresses)
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertNotIn('wl_constant_', assembly)
		self.assertIn('wl_graphics_plane_0:', assembly)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_bank_only_parameter_returns_correct_selector_at_runtime(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite first = [{rows}]
const sprite second = [{rows}]
func u8 get_selector(sprite graphic):
 return graphic[sel]
endfunc
func u8 forward(sprite graphic):
 return get_selector(graphic)
endfunc
u8 ignored = forward(first)
u8 result = forward(second)
'''
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			runner = (ROOT / 'tests/whizlang/codegen_runner.c').read_text()
			runner = runner.replace('int completed = machine.cpu.pc == 0x5FFF;',
				'printf("result=%u\\n", machine.cpu.a);\n\tint completed = machine.cpu.pc == 0x5FFF;')
			(root / 'runner.c').write_text(runner)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'), str(root / 'runner.c'),
				str(ROOT / 'src/core/gamate.c'), str(ROOT / 'src/core/cpu.c'),
				str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				assembly = generate(tree, optimize_assembly_output=optimized)
				self.assertNotIn('wl_constant_', assembly)
				(root / 'game.s').write_text(assembly, encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout, 'result=4\n')

	def test_bank_parameter_keeps_native_copy_when_address_used(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
func u16 get_address(sprite graphic):
 return @graphic + graphic[sel]
endfunc
u16 value = get_address(image)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		function = next(n for n in generator.tree['body'] if n['kind'] == 'function')
		self.assertFalse(function['parameters'][0].get('bank_selector_only'))
		self.assertIn(function['parameters'][0]['symbol'], generator.addresses)
		self.assertIn('wl_constant_', generator.generate(optimize_assembly_output=False))

	def test_opaque_or_aliasing_assembly_retains_parameter_pointer(self):
		rows = ' '.join(['................'] * 16)
		for instruction in ('lda $04', 'lda ($16),y', 'jsr $F027', 'tsx'):
			source = f'''const sprite image = [{rows}]
func u8 read_selector(sprite graphic):
 return graphic[sel]
endfunc
u8 value = read_selector(image)
asm(
 lda value
 {instruction}
)
'''
			with self.subTest(instruction=instruction):
				tree, _ = analyze(source)
				generator = Generator(tree)
				function = next(n for n in generator.tree['body'] if n['kind'] == 'function')
				self.assertFalse(function['parameters'][0].get('bank_selector_only'))
				self.assertIn('wl_constant_', generator.generate(optimize_assembly_output=False))
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_compositor_redraws_background_from_selector_map(self):
		first = ' '.join(['11111111'] * 8)
		second = ' '.join(['22222222'] * 8)
		source = f'''import graphics
const tile left = [{first}]
const tile right = [{second}]
u8 left_selector = left[sel]
u8 right_selector = right[sel]
disable_all_compositor_records()
set_graphics_bank_bases(left[p0], left[p1])
asm(
 lda #$00
 sta $5001
 sta $5004
 sta $066
 sta $067
 sta $068
 lda #$E6
 sta $5005
 lda left_selector
 sta $5007
 lda right_selector
 sta $5007
 lda #$00
 sta $5004
 lda #$E7
 sta $5005
 lda right_selector
 sta $5007
 lda left_selector
 sta $5007
)
process_compositor_records()
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'game.wl').write_text(source, encoding='ascii')
			tree, _ = analyze_tree(parse_file(root / 'game.wl'))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/compositor_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				(root / 'game.s').write_text(generate(tree, optimize_assembly_output=optimized), encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin'), 'background'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout.splitlines(), ['FF0000FF'] * 8 + ['00FFFF00'] * 8)
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_compositor_renders_banked_tile_and_sprite_with_replacement_bios(self):
		rows = ' '.join(['1111111122222222'] * 8 + ['3333333311111111'] * 8)
		tile = ' '.join(['22222222'] * 8)
		source = f'''import graphics
const sprite hero = [{rows}]
const tile icon = [{tile}]
u8 hero_selector = hero[sel]
u8 icon_selector = icon[sel]
disable_all_compositor_records()
set_graphics_bank_bases(hero[p0], hero[p1])
asm(
 lda #$10
 sta $021
 sta $022
 lda hero_selector
 sta $023
 lda #$30
 sta $061
 lda #$10
 sta $062
 lda icon_selector
 sta $063
)
process_compositor_records()
'''
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'game.wl').write_text(source, encoding='ascii')
			tree, _ = analyze_tree(parse_file(root / 'game.wl'))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(ROOT / 'src/bios/gamate_bios.s'), '-o', str(root / 'bios.o')], check=True)
			subprocess.run(['ld65', '-C', str(ROOT / 'src/bios/gamate_bios.cfg'), '-o', str(root / 'bios.bin'), str(root / 'bios.o')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/compositor_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				(root / 'game.s').write_text(generate(tree, optimize_assembly_output=optimized), encoding='ascii')
				subprocess.run(['ca65', str(root / 'game.s'), '-o', str(root / 'game.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'game.o'), '-o', str(root / 'game.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'game.bin'), str(root / 'bios.bin')], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout.splitlines(), ['FF0000FF0000000000FF'] * 8 + ['FFFFFF00000000000000'] * 8)
	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_banked_constant_parameters_through_wrappers_at_runtime(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite first = [{rows}]
const sprite second = [{rows}]
const arr sprite images = [first second]
const u8 chosen = 1
u8 counter = 0
func u8 next_index():
 counter += 1
 return 1
endfunc
func void display(sprite graphic):
 u8 value = graphic[sel]
 u16 base = graphic[p0]
 asm(
  lda value
  sta $00B
  jsr $F009
  lda base
 )
endfunc
func void forward(sprite graphic):
 display(graphic)
endfunc
forward(first)
forward(second)
forward(images[chosen])
forward(images[next_index()])
asm(
 lda counter
 sta $00B
 jsr $F009
)
'''
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			for optimized in (False, True):
				assembly = generate(tree, optimize_assembly_output=optimized)
				self.assertNotIn('wl_constant_', assembly)
				(root / 'program.s').write_text(assembly)
				subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
				subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
				result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
				self.assertEqual(result.stdout.splitlines(), ['wait counter=8', 'wait counter=12', 'wait counter=4', 'wait counter=4', 'wait counter=1'])

	def test_banked_parameter_rejects_wide_indexed_arguments(self):
		rows = ' '.join(['................'] * 16)
		function = 'func void display(const sprite graphic):\n u8 value = graphic[sel]\n asm(\n lda value\n )\nendfunc\n'
		for declaration, call in ((f'const sprite image = [{rows}]\nconst arr sprite images = [image]\nu16 i = 0\n', 'display(images[i])\n'),):
			with self.subTest(call=call):
				tree, _ = analyze(declaration + function + call)
				with self.assertRaisesRegex(CodegenError, 'constant images|index must be an 8-bit value'):
					generate(tree)
		with self.assertRaisesRegex(SemanticError, 'index is out of bounds'):
			analyze(f'const sprite image = [{rows}]\nconst arr sprite images = [image]\n' + function + 'display(images[1])\n')
	def test_bios_compositor_helpers_accept_bank_bases(self):
		rows = ' '.join(['11111111'] * 8)
		with tempfile.TemporaryDirectory() as directory:
			source = Path(directory) / 'game.wl'
			source.write_text(f'''import graphics
const tile image = [{rows}]
set_graphics_bank_bases(image[p0], image[p1])
process_compositor_records()
''', encoding='ascii')
			tree, _ = analyze_tree(parse_file(source))
			assembly = generate(tree, optimize_assembly_output=False)
			for address in ('6', '7', '8', '9'):
				self.assertRegex(assembly, rf'sta \$0*{address}\b')
			for line in ('jsr $F027',
				'lda #<wl_graphics_plane_0', 'lda #<wl_graphics_plane_1'):
				self.assertIn(line, assembly)
	def test_constant_indexes_only_reserve_selected_elements(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile icon = [{rows}]
const arr tile images = [icon icon icon]
const u8 chosen = 1
const u8 selected = images[chosen + 1][sel]
u8 result = selected
asm(
 lda result
)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertIn('\tlda #$00', assembly)
		self.assertEqual(len(generator.graphics_bank.planes[0]), 8)

	@unittest.skipUnless(all(shutil.which(x) for x in ('ca65', 'ld65', 'cc')), 'cc65 and C compiler required')
	def test_dynamic_selectors_and_index_side_effects_at_runtime(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
const arr sprite images = [image image]
u8 counter = 0
func u8 next_index():
 counter += 1
 return 1
endfunc
u8 choice = images[next_index()][sel]
u16 plane = images[next_index()][p0]
asm(
 lda choice
 sta $00B
 jsr $F009
 lda counter
 sta $00B
 jsr $F009
 lda plane
)
'''
		tree, _ = analyze(source)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / 'program.s').write_text(generate(tree))
			(root / 'link.cfg').write_text('MEMORY { ROM: start=$6000, size=$4000, file=%O, fill=yes; }\nSEGMENTS { CODE: load=ROM, type=ro; }\n')
			subprocess.run(['ca65', str(root / 'program.s'), '-o', str(root / 'program.o')], check=True)
			subprocess.run(['ld65', '-C', str(root / 'link.cfg'), str(root / 'program.o'), '-o', str(root / 'program.bin')], check=True)
			subprocess.run(['cc', '-std=c11', '-I', str(ROOT / 'src'),
				str(ROOT / 'tests/whizlang/codegen_runner.c'), str(ROOT / 'src/core/gamate.c'),
				str(ROOT / 'src/core/cpu.c'), str(ROOT / 'src/core/disassembler.c'), '-lm', '-o', str(root / 'runner')], check=True)
			result = subprocess.run([str(root / 'runner'), str(root / 'program.bin'), '0'], capture_output=True, text=True, check=True)
			self.assertEqual(result.stdout.splitlines(), ['wait counter=4', 'wait counter=2'])
	def test_constant_array_elements_can_be_banked(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile icon = [{rows}]
const arr tile icons = [icon icon]
const arr u8 mapdata = [icons[1][sel] icons[0][sel] icons[1][sel]]
u8 value = mapdata[1]
u16 basezero = icons[0][p0]
asm(
 lda value
 lda basezero
)
'''
		tree, _ = analyze(source)
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\t.byte $03, $00, $01, $00', assembly)
		self.assertIn('lda #<wl_graphics_plane_0', assembly)

	def test_bank_array_literal_index_must_be_in_bounds(self):
		rows = ' '.join(['11111111'] * 8)
		prefix = f'const tile icon = [{rows}]\nconst arr tile icons = [icon]\n'
		with self.assertRaisesRegex(SemanticError, 'index is out of bounds'):
			analyze(prefix + 'u8 result = icons[1][sel]\nasm(\n lda result\n)\n')

	def test_dynamic_sprite_array_uses_contiguous_slots(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
const arr sprite images = [image image]
u8 index = 1
u8 dynamic = images[index][sel]
u8 fixed = images[1][sel]
u16 basezero = images[index][p0]
asm(
 lda dynamic
 lda fixed
 lda basezero
)
'''
		tree, _ = analyze(source)
		generator = Generator(tree)
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertIn('\tasl a\n\tasl a', assembly)
		self.assertIn('\tlda #$04', assembly)
		self.assertEqual(len(generator.graphics_bank.planes[0]), 64)
	def test_selectors_are_constant_expressions_for_map_arrays(self):
		rows = ' '.join(['11111111'] * 8)
		source = f'''const tile first = [{rows}]
const tile second = [{rows}]
const u8 first_slot = first[sel]
const arr u8 mapdata = [first_slot second[selector] first[sel]]
u8 value = mapdata[1]
asm(
 lda value
)
'''
		tree, _ = analyze(source)
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('\t.byte $03, $00, $01, $00', assembly)
		self.assertIn('wl_graphics_plane_0:', assembly)
		self.assertIn('wl_graphics_plane_1:', assembly)
	def test_source_accessors_emit_shared_bases_and_selectors(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
const tile icon = [11111111 11111111 11111111 11111111 11111111 11111111 11111111 11111111]
u8 first = image[sel]
u8 second = icon[selector]
u16 basezero = image[p0]
u16 baseone = icon[p1]
u16 original = @image
asm(
 lda first
 lda second
 lda basezero
 lda baseone
 lda original
)
'''
		tree, _ = analyze(source)
		assembly = generate(tree, optimize_assembly_output=False)
		self.assertIn('lda #$04', assembly)
		self.assertIn('lda #<wl_graphics_plane_0', assembly)
		self.assertIn('lda #<wl_graphics_plane_1', assembly)
		self.assertIn('wl_graphics_plane_0:', assembly)
		self.assertIn('wl_graphics_plane_1:', assembly)
		self.assertIn('wl_constant_', assembly)

	def test_source_accessors_reject_mutation_and_mutable_assets(self):
		rows = ' '.join(['................'] * 16)
		with self.assertRaises(SemanticError):
			analyze(f'const sprite image = [{rows}]\nimage[sel] = 2\n')
		for declaration, accessor in ((f'sprite image = [{rows}]\narr sprite images = [image]\n', 'images[0][sel]'),):
			with self.subTest(accessor=accessor):
				tree, _ = analyze(declaration + f'u8 value = {accessor}\nasm(\n lda value\n)\n')
				with self.assertRaisesRegex(CodegenError, 'graphics bank currently requires a constant'):
					generate(tree)
	def test_tile_and_sprite_are_packed_in_selector_order(self):
		bank = GraphicsBank()
		self.assertEqual(bank.add('tile', bytes([1] * 8 + [2] * 8)), 0)
		blocks = [bytes([i] * 8) for i in range(8)]
		self.assertEqual(bank.add('sprite', b''.join(blocks)), 1)
		self.assertEqual(bank.planes[0], bytes([1] * 8) + b''.join(blocks[i] for i in (0, 2, 1, 3)))
		self.assertEqual(bank.planes[1], bytes([2] * 8) + b''.join(blocks[i] for i in (4, 6, 5, 7)))

	def test_capacity_and_invalid_input_leave_bank_unchanged(self):
		bank = GraphicsBank()
		for _ in range(256):
			bank.add('tile', bytes(16))
		before = tuple(bytes(p) for p in bank.planes)
		for kind, data in [('tile', bytes(16)), ('sprite', bytes(64)), ('tile', bytes(15)), ('glyph', bytes(8))]:
			with self.assertRaises(ValueError):
				bank.add(kind, data)
			self.assertEqual(tuple(bytes(p) for p in bank.planes), before)

	def test_generator_packs_live_constant_once_and_emits_plane_labels(self):
		rows = ' '.join(['1.......2.......'] * 16)
		tree, _ = analyze(f'const sprite image = [{rows}]\nu16 addr = @image\nasm(\n lda addr\n)\n')
		generator = Generator(tree)
		decl = next(n for n in generator.tree['body'] if n.get('name') == 'image')
		self.assertEqual(generator.bank_constant_graphic(decl, decl), 0)
		self.assertEqual(generator.bank_constant_graphic(decl, decl), 0)
		assembly = generator.generate(optimize_assembly_output=False)
		self.assertIn('wl_graphics_plane_0:\n', assembly)
		self.assertIn('wl_graphics_plane_1:\n', assembly)
		self.assertEqual(generator.graphics_bank.planes[0], bytes([128] * 8 + [0] * 8 + [128] * 8 + [0] * 8))
		self.assertEqual(generator.graphics_bank.planes[1], bytes([0] * 8 + [128] * 8 + [0] * 8 + [128] * 8))

	def test_generator_rejects_mutable_bank_image(self):
		rows = ' '.join(['................'] * 16)
		tree, _ = analyze(f'sprite image = [{rows}]\nu16 addr = @image\nasm(\n lda addr\n)\n')
		generator = Generator(tree)
		decl = next(n for n in generator.tree['body'] if n.get('name') == 'image')
		with self.assertRaisesRegex(CodegenError, 'requires a constant'):
			generator.bank_constant_graphic(decl, decl)
