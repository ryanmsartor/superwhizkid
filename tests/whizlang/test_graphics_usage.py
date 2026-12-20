# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
import tempfile
from pathlib import Path

from src.whizlang.graphics_usage import graphics_layout_uses
from src.whizlang.codegen import CodegenError, Generator
from src.whizlang.optimizer import optimize
from src.whizlang.typecheck import analyze
from src.whizlang.parser import parse_file
from src.whizlang.typecheck import analyze_tree


class GraphicsUsageTests(unittest.TestCase):
	def test_direct_mutable_bank_and_address_report_layout_conflict(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite image = [{rows}]
u8 selector = image[sel]
u16 address = @image
asm(
 lda selector
 lda address
)
'''
		tree, _ = analyze(source)
		with self.assertRaisesRegex(CodegenError, "mutable sprite 'image' requires both"):
			Generator(tree)
	def test_inline_assembly_graphics_use_flows_through_wrappers(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite image = [{rows}]
func void direct(sprite graphic):
 asm(
  lda graphic
 )
endfunc
func void banked(sprite graphic):
 u8 selector = graphic[sel]
 asm(
  lda selector
 )
endfunc
func void forward(sprite graphic):
 direct(graphic)
 banked(graphic)
endfunc
forward(image)
'''
		tree, _ = analyze(source)
		with self.assertRaisesRegex(CodegenError, "mutable sprite 'image' requires both"):
			Generator(tree)

	def test_assembly_comments_do_not_count_as_graphics_use(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
u8 selected = image[sel]
asm(
 lda selected ; image is only mentioned here
)
'''
		tree, _ = analyze(source)
		tree = optimize(tree)
		image = next(n for n in tree['body'] if n.get('name') == 'image')
		self.assertEqual(graphics_layout_uses(tree, {})[image['symbol']], {'bank'})
	def test_normal_generation_rejects_mutable_sprite_with_both_layouts(self):
		rows = ' '.join(['................'] * 16)
		with tempfile.TemporaryDirectory() as directory:
			source = Path(directory) / 'game.wl'
			for prefix, rejected in (('', True), ('const ', False)):
				source.write_text(f'''import bios_calls
{prefix}sprite image = [{rows}]
func void show(sprite graphic):
 u8 selector = graphic[sel]
 asm(
  lda selector
 )
endfunc
func void forward(sprite graphic):
 show(graphic)
endfunc
draw_sprite(image, 0, 0)
forward(image)
''', encoding='ascii')
				tree, _ = analyze_tree(parse_file(source))
				if rejected:
					with self.assertRaisesRegex(CodegenError, "mutable sprite 'image' requires both"):
						Generator(tree)
				else:
					Generator(tree).generate()
	def test_real_f015_helper_and_bank_accessor_require_both_layouts(self):
		rows = ' '.join(['................'] * 16)
		with tempfile.TemporaryDirectory() as directory:
			source = Path(directory) / 'game.wl'
			source.write_text(f'''import bios_calls
const sprite image = [{rows}]
draw_sprite(image, 0, 0)
u8 selected = image[sel]
asm(
 lda selected
)
''', encoding='ascii')
			tree, _ = analyze_tree(parse_file(source))
			tree = optimize(tree)
			image = next(n for n in tree['body'] if n.get('name') == 'image')
			self.assertEqual(graphics_layout_uses(tree, {})[image['symbol']], {'f015', 'bank'})
	def test_address_requirement_propagates_through_wrappers(self):
		rows = ' '.join(['................'] * 16)
		source = f'''sprite image = [{rows}]
func void display(sprite graphic):
 u16 address = @graphic
 asm(
  lda address
 )
endfunc
func void forward(sprite graphic):
 display(graphic)
endfunc
forward(image)
'''
		tree, _ = analyze(source)
		tree = optimize(tree)
		by_name = {node['name']: node for node in tree['body'] if node.get('name')}
		uses = graphics_layout_uses(tree, {})
		self.assertEqual(uses[by_name['image']['symbol']], {'f015'})
		self.assertEqual(uses[by_name['forward']['parameters'][0]['symbol']], {'f015'})

	def test_bank_accessor_requirement_propagates_across_wrappers(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite image = [{rows}]
func void draw(const sprite graphic):
 u8 selector = graphic[sel]
 asm(
  lda selector
 )
endfunc
func void forward(const sprite graphic):
 draw(graphic)
endfunc
forward(image)
'''
		tree, _ = analyze(source)
		tree = optimize(tree)
		by_name = {node['name']: node for node in tree['body'] if node.get('name')}
		uses = graphics_layout_uses(tree, {})
		self.assertEqual(uses[by_name['image']['symbol']], {'bank'})
		self.assertEqual(uses[by_name['forward']['parameters'][0]['symbol']], {'bank'})
		self.assertEqual(uses[by_name['draw']['parameters'][0]['symbol']], {'bank'})
	def test_mutable_sprite_dual_layout_error_through_wrappers(self):
		rows = ' '.join(['................'] * 16)
		for prefix, should_fail in (('', True), ('const ', False)):
			source = f'''{prefix}sprite image = [{rows}]
func void direct_user(sprite graphic):
 asm(
  lda graphic
 )
endfunc
func void bank_user(sprite graphic):
 asm(
  lda graphic
 )
endfunc
func void wrap(sprite graphic):
 bank_user(graphic)
endfunc
direct_user(image)
wrap(image)
'''
			with self.subTest(prefix=prefix):
				tree, _ = analyze(source)
				generator = Generator(tree)
				functions = {n['name']: n['symbol'] for n in generator.tree['body'] if n['kind'] == 'function'}
				consumers = {functions['direct_user']: {0: 'f015'}, functions['bank_user']: {0: 'bank'}}
				if should_fail:
					with self.assertRaisesRegex(CodegenError, "mutable sprite 'image' requires both"):
						generator.check_graphics_layouts(consumers)
				else:
					generator.check_graphics_layouts(consumers)

	def test_layouts_flow_through_wrappers_to_collection_and_assets(self):
		rows = ' '.join(['................'] * 16)
		source = f'''const sprite a = [{rows}]
const sprite b = [{rows}]
const arr sprite images = [a b]
func void direct(sprite value):
 asm(
  lda value
 )
endfunc
func void banked(sprite value):
 asm(
  lda value
 )
endfunc
func void wrap(sprite value):
 banked(value)
endfunc
direct(a)
wrap(a)
wrap(images[0])
'''
		tree, _ = analyze(source)
		tree = optimize(tree)
		by_name = {node['name']: node for node in tree['body'] if node.get('name')}
		uses = graphics_layout_uses(tree, {
			by_name['direct']['symbol']: {0: 'f015'},
			by_name['banked']['symbol']: {0: 'bank'},
		})
		self.assertEqual(uses[by_name['a']['symbol']], {'f015', 'bank'})
		self.assertEqual(uses[by_name['images']['symbol']], {'f015', 'bank'})
		self.assertNotIn(by_name['b']['symbol'], uses)

	def test_unused_function_is_not_considered_after_pruning(self):
		rows = ' '.join(['........'] * 8)
		source = f'''const tile image = [{rows}]
func void banked(tile value):
 asm(
  lda value
 )
endfunc
func void unused():
 banked(image)
endfunc
'''
		tree, _ = analyze(source)
		self.assertEqual(graphics_layout_uses(optimize(tree), {}), {})
