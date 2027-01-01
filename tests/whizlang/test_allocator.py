# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
import json
import subprocess
import sys
from pathlib import Path
from src.whizlang.allocator import AllocationError, Allocator, GENERAL, ZERO_PAGE, allocate
from src.whizlang.semantic import SemanticError

ROOT = Path(__file__).resolve().parents[2]


class AllocatorTests(unittest.TestCase):
	def test_planar_bank_reserves_two_disjoint_contiguous_planes(self):
		allocator = Allocator()
		node = {'name': 'graphics bank', 'symbol': 'bank', 'modifiers': [],
			'location': {'line': 1, 'column': 1}}
		first, second = allocator.place_planar_bank(node, 8)
		self.assertEqual((first['size'], second['size']), (64, 64))
		self.assertTrue(first['address'] + 64 <= second['address'] or second['address'] + 64 <= first['address'])
		self.assertEqual(len(allocator.used), 128)
		for entry in (first, second):
			self.assertTrue(any(start <= entry['address'] and entry['address'] + 63 <= end
				for start, end in ZERO_PAGE + GENERAL))

	def test_planar_bank_rolls_back_when_second_plane_does_not_fit(self):
		allocator = Allocator()
		allocator.used = {address for start, end in ZERO_PAGE + GENERAL for address in range(start, end + 1)}
		allocator.used.difference_update(range(0x200, 0x240))
		before = set(allocator.used)
		node = {'name': 'graphics bank', 'symbol': 'bank', 'modifiers': [],
			'location': {'line': 1, 'column': 1}}
		with self.assertRaisesRegex(AllocationError, 'no contiguous'):
			allocator.place_planar_bank(node, 8)
		self.assertEqual(allocator.used, before)
		self.assertEqual(allocator.entries, [])
		for slots in (0, 257):
			with self.subTest(slots=slots), self.assertRaisesRegex(AllocationError, 'between 1 and 256'):
				allocator.place_planar_bank(node, slots)
	def test_graphic_parameters_use_two_byte_reference_slots(self):
		rows = '[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		for type_name in ('tile', 'glyph'):
			source = (f'func u16 address({type_name} image):\n return @image\nendfunc\n'
				f'{type_name} picture = {rows}\nu16 ptr = address(picture)\nasm(\n lda ptr\n)\n')
			entries, _ = allocate(source)
			param = next(entry for entry in entries if entry['name'] == 'image')
			self.assertEqual(param['size'], 2)
	def test_parameter_sharing_respects_call_graph(self):
		source = ('func void leaf(u16 leaf_arg):\nasm(\n lda leaf_arg\n)\nendfunc\n'
			'func void middle(u8 middle_arg):\nleaf(middle_arg)\nendfunc\n'
			'func void outer(u16 outer_arg):\nasm(\n lda outer_arg\n)\nmiddle(1)\nendfunc\n'
			'func void sibling(u16 sibling_arg):\nasm(\n lda sibling_arg\n)\nendfunc\nouter(1)\nsibling(1)\n')
		entries, _ = allocate(source)
		params = {e['name']: e for e in entries if e['category'] == 'parameter'}
		def occupied(name):
			entry = params[name]
			return set(range(entry['address'], entry['address'] + entry['size']))
		for first, second in (('leaf_arg', 'middle_arg'), ('leaf_arg', 'outer_arg'), ('middle_arg', 'outer_arg')):
			self.assertFalse(occupied(first) & occupied(second))
		self.assertTrue(occupied('sibling_arg') & occupied('leaf_arg'))
		self.assertIn('shared_with', params['sibling_arg'])

	def test_parameters_in_same_function_and_escaped_addresses_do_not_share(self):
		source = ('func u16 address(u8 escaped, u8 another):\nasm(\n lda another\n)\nreturn @escaped\nendfunc\n'
			'func void unrelated(u8 other):\nasm(\n lda other\n)\nendfunc\naddress(1, 2)\nunrelated(1)\n')
		entries, _ = allocate(source)
		params = {e['name']: e for e in entries if e['category'] == 'parameter'}
		self.assertNotEqual(params['escaped']['address'], params['another']['address'])
		self.assertNotEqual(params['escaped']['address'], params['other']['address'])
		self.assertEqual(params['another']['address'], params['other']['address'])

	def test_opaque_assembly_control_flow_and_bios_calls(self):
		def addresses(instruction):
			source = (f'func void caller(u8 first):\nasm(\n lda first\n {instruction}\n)\nendfunc\n'
				'func void other(u8 second):\nasm(\n lda second\n)\nendfunc\ncaller(1)\nother(1)\n')
			entries, _ = allocate(source)
			params = {e['name']: e['address'] for e in entries if e['category'] == 'parameter'}
			return params['first'], params['second']
		self.assertNotEqual(*addresses('jsr unknown_routine'))
		self.assertNotEqual(*addresses('jmp unknown_routine'))
		self.assertNotEqual(*addresses('bne unknown_routine'))
		self.assertNotEqual(*addresses(': jsr unknown_routine'))
		self.assertNotEqual(*addresses('unknown_macro'))
		self.assertEqual(*addresses('jsr $F012'))
		self.assertEqual(*addresses('bne local_done\nlocal_done:'))

	def test_transitive_opaque_calls_and_top_level_assembly(self):
		source = ('func void inner(u8 leaf):\nasm(\n jsr unknown_routine\n)\nendfunc\n'
			'func void outer(u8 parent):\ninner(1)\nendfunc\n'
			'func void unrelated(u8 one):\nendfunc\n'
			'func void another(u8 two):\nendfunc\nouter(1)\nunrelated(1)\nanother(1)\n')
		entries, _ = allocate(source)
		params = {e['name']: e['address'] for e in entries if e['category'] == 'parameter'}
		self.assertEqual(params['one'], params['two'])
		self.assertEqual(len({params['leaf'], params['parent'], params['one']}), 3)
		entries, _ = allocate('asm(\n jsr unknown_routine\n)\n' + source.replace('jsr unknown_routine', 'jsr $F012'))
		params = [e['address'] for e in entries if e['category'] == 'parameter']
		self.assertEqual(len(set(params)), len(params))

	def test_many_unrelated_functions_share_parameter_storage(self):
		source = ''.join(f'func void helper{chr(97 + number // 26)}{chr(97 + number % 26)}(u16 first, u8 second):\nasm(\n lda first\n lda second\n)\nendfunc\n' for number in range(100))
		source += ''.join(f'helper{chr(97 + number // 26)}{chr(97 + number % 26)}(1, 1)\n' for number in range(100))
		entries, _ = allocate(source)
		params = [e for e in entries if e['category'] == 'parameter']
		occupied = {byte for entry in params for byte in range(entry['address'], entry['address'] + entry['size'])}
		self.assertEqual(len(params), 200)
		self.assertEqual(len(occupied), 3)

	def test_inline_assembly_taking_parameter_address(self):
		source = ('func void first(u8 value):\nasm(\n lda #<value\n)\nendfunc\n'
			'func void second(u8 other):\nasm(\n lda other\n)\nendfunc\nfirst(1)\nsecond(1)\n')
		entries, _ = allocate(source)
		params = {e['name']: e['address'] for e in entries if e['category'] == 'parameter'}
		self.assertNotEqual(params['value'], params['other'])

	def test_selected_overload_defines_call_conflicts(self):
		source = ('func u8 choose(u8 byte_arg):\nreturn byte_arg\nendfunc\n'
			'func u16 choose(u16 word_arg):\nreturn word_arg\nendfunc\n'
			'func u8 caller(u8 own_arg):\nreturn choose(own_arg)\nendfunc\ncaller(1)\nchoose(256)\n')
		entries, _ = allocate(source)
		params = {e['name']: e for e in entries if e['category'] == 'parameter'}
		self.assertNotEqual(params['byte_arg']['address'], params['own_arg']['address'])
		word_bytes = set(range(params['word_arg']['address'], params['word_arg']['address'] + 2))
		self.assertIn(params['own_arg']['address'], word_bytes)

	def test_bios_descriptor_and_parameters(self):
		entries, _ = allocate((ROOT / 'src/whizlang/lib/text.wl').read_text() + '\ndisplay_text("A", 0, 0)\ndisplay_text(\'A\', 0, 0)\n')
		descriptor = next(e for e in entries if e['name'] == '_glyph_descriptor')
		self.assertEqual((descriptor['address'], descriptor['size']), (0x002, 2))
		text = next(e for e in entries if e['name'] == 'text')
		self.assertEqual((text['category'], text['size']), ('parameter', 2))
		self.assertNotIn('MAX_TEXT_LENGTH', [e['name'] for e in entries])

	def test_bios_workspace_is_reserved_only_for_used_services(self):
		source = ('zp bcd24 unused_bios_workspace = 123\n'
			'asm(\n lda unused_bios_workspace\n)\n')
		entries, _ = allocate(source)
		value = next(entry for entry in entries if entry['name'] == 'unused_bios_workspace')
		self.assertEqual((value['address'], value['size']), (0x000, 3))

		entries, _ = allocate(source + 'asm(\n jsr $F012\n)\n')
		value = next(entry for entry in entries if entry['name'] == 'unused_bios_workspace')
		self.assertEqual(value['address'], 0x002)

	def test_unused_bios_functions_do_not_reserve_workspace(self):
		source = ('func void formatter():\nasm(\n jsr $F033\n)\nendfunc\n'
			'zp arr u8 values = [1, 2, 3, 4, 5, 6, 7]\n'
			'asm(\n lda values\n)\n')
		entries, _ = allocate(source)
		values = next(entry for entry in entries if entry['name'] == 'values')
		self.assertLess(values['address'], 0x00A)
		self.assertNotIn('formatter', {entry.get('function') for entry in entries})

		entries, _ = allocate('zp bcd24 value = 123\nasm(\n'
			' lda value\n ; jsr $F027\n)\n')
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertEqual(value['address'], 0x000)

	def test_inline_assembly_reserves_direct_and_indirect_ram_addresses(self):
		entries, _ = allocate('zp bcd24 value = 123\nasm(\n lda value\n lda $000\n)\n')
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertGreaterEqual(value['address'], 1)

		entries, _ = allocate('zp bcd24 value = 123\nasm(\n lda value\n ldy #0\n lda ($000),y\n)\n')
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertGreaterEqual(value['address'], 2)

	def test_used_compositor_reserves_records_and_scratch(self):
		source = ('func void draw():\nasm(\n jsr $F027\n)\nendfunc\ndraw()\n'
			'zp bcd24 value = 1\nasm(\n lda value\n)\n')
		entries, _ = allocate(source)
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertNotIn(value['address'],
			set(range(0x021, 0x0A1)) | set(range(0x300, 0x3C8)))

	def test_fixed_small_compositor_slot_releases_unused_records(self):
		source = (
			'func void init_small_object(u8 index):\n'
			' asm(\n lda index\n asl\n asl\n asl\n tax\n sta $0061,x\n)\n'
			'endfunc\n'
			'init_small_object(0)\n'
			'asm(\n jsr $F027\n)\n'
			'zp u8 value = 1\n'
			'asm(\n lda value\n)\n')
		entries, _ = allocate(source)
		value = next(entry for entry in entries if entry['name'] == 'value')
		used_slot_zero = {0x061, 0x062, 0x063, 0x066, 0x067, 0x068}
		self.assertNotIn(value['address'], used_slot_zero)
		self.assertGreaterEqual(value['address'], 0)

	def test_dynamic_compositor_slot_keeps_all_small_records_reserved(self):
		source = (
			'u8 index = 0\n'
			'func void init_small_object(u8 slot):\n'
			' asm(\n nop\n)\n'
			'endfunc\n'
			'init_small_object(index)\n'
			'asm(\n jsr $F027\n)\n'
			'zp u8 value = 1\n'
			'asm(\n lda value\n)\n')
		entries, _ = allocate(source)
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertNotIn(value['address'], set(range(0x061, 0x0A1)) | set(range(0x300, 0x3C8)))

	def test_direct_indexed_compositor_record_is_conservatively_reserved(self):
		source = (
			'u8 index = 0\n'
			'asm(\n lda index\n asl\n asl\n asl\n tax\n sta $0061,x\n jsr $F027\n)\n'
			'zp u8 value = 1\n'
			'asm(\n lda value\n)\n')
		entries, _ = allocate(source)
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertNotIn(value['address'], set(range(0x061, 0x0A1)) | set(range(0x300, 0x3C8)))

	def test_example_variables(self):
		source = (ROOT / 'src/whizlang/examples/example1.wl').read_text()
		entries, _ = allocate(source + '\nasm(\n lda player_score\n lda player_cur_health\n)\n')
		by_name = {entry['name']: entry for entry in entries}
		self.assertEqual(by_name['player_score']['size'], 1)
		self.assertEqual(by_name['player_cur_health']['size'], 1)

	def test_zero_page_and_nonoverlap(self):
		entries, _ = allocate('u8 normal = 1\nzp u16 ptr = 2\nt zp u8 count = 0\nasm(\n lda normal\n lda ptr\n lda count\n)\n')
		by_name = {e['name']: e for e in entries}
		self.assertEqual(by_name['ptr']['address'], 0)
		self.assertEqual(by_name['count']['address'], 2)
		self.assertEqual(by_name['normal']['address'], 3)

	def test_general_ram_after_zero_page_fills(self):
		source = ('str fill = "' + 'X' * 86 + '"\nu8 normal = 1\n'
			'zp u16 first = 0\nzp u16 second = 0\nzp u8 third = 0\n'
			'asm(\n lda fill\n lda normal\n lda first\n lda second\n lda third\n)\n')
		entries, _ = allocate(source)
		by_name = {e['name']: e for e in entries}
		self.assertEqual(by_name['fill']['address'], 0x016)
		self.assertEqual(by_name['normal']['address'], 0x005)
		self.assertEqual([by_name[n]['address'] for n in ('first', 'second', 'third')],
			[0x00, 0x02, 0x04])

	def test_f027_opaque_fields_are_allocatable_zero_page_pairs(self):
		names = [f'field_{chr(97 + number // 26)}{chr(97 + number % 26)}'
			for number in range(70)]
		source = ''.join(f'zp u8 {name} = {number}\n' for number, name in enumerate(names))
		source += 'asm(\n' + ''.join(f' lda {name}\n' for name in names) + ' jsr $F027\n)\n'
		entries, _ = allocate(source)
		addresses = [entry['address'] for entry in entries if entry['name'] in names]
		opaque_pairs = {
			0x21 + 8 * record + offset
			for record in range(16)
			for offset in (3, 4)
		}
		self.assertEqual(set(addresses) & opaque_pairs, opaque_pairs)
		self.assertFalse(set(addresses) & {
			0x21 + 8 * record + offset
			for record in range(16)
			for offset in (0, 1, 2, 5, 6, 7)
		})
		self.assertGreaterEqual(max(addresses), 0x9D)

	def test_f027_opaque_pairs_do_not_form_larger_contiguous_blocks(self):
		fill_names = [f'fill_{chr(97 + number)}' for number in range(13)]
		filler = ''.join(f'zp u8 {name} = 0\n' for name in fill_names)
		reads = ''.join(f' lda {name}\n' for name in fill_names)
		entries, _ = allocate(filler + 'zp bcd24 value = 123\nasm(\n'
			' lda value\n' + reads + ' jsr $F00F\n jsr $F027\n jsr $F033\n)\n')
		value = next(entry for entry in entries if entry['name'] == 'value')
		self.assertEqual(value['address'], 0x0A9)
		self.assertEqual(value['size'], 3)

	def test_exhaustion_and_unknown_sizes(self):
		for source in ('zp str text = "' + 'X' * 235 + '"\n',
			'arr u8 numbers\n', 'str text\n', 'b1 value\n'):
			with self.subTest(source=source), self.assertRaises(AllocationError):
				name = 'numbers' if source.startswith('arr ') else 'value' if source.startswith('b1 ') else 'text'
				allocate(source + f'asm(\n lda {name}\n)\n')

	def test_top_level_temps_and_loop_iterator(self):
		source = 'if true:\ntemp u8 count = 1\ncount += 0\nfi\nif true:\nt u8 count = 2\ncount += 0\nfi\nfor idx in 0..2:\nendfor\n'
		entries, _ = allocate(source)
		counts = [e for e in entries if e['name'] == 'count']
		self.assertNotEqual(counts[0]['address'], counts[1]['address'])
		self.assertTrue(any(e['category'] == 'iterator' for e in entries))

	def test_temporary_slots_follow_call_graph_not_names(self):
		source = (
			'func void inner(u8 inputvalue):\n temp u8 scratchvalue = inputvalue\n asm(\n lda scratchvalue\n )\nendfunc\n'
			'func void outer(u8 inputvalue):\n temp u8 scratchvalue = inputvalue\n inner(inputvalue)\n asm(\n lda scratchvalue\n )\nendfunc\n'
			'func void sibling():\n temp u16 another = 1\n asm(\n lda another\n )\nendfunc\n'
			'outer(1)\nsibling()\n')
		entries, _ = allocate(source)
		inner, outer = [e for e in entries if e['name'] == 'scratchvalue']
		params = [e for e in entries if e['name'] == 'inputvalue']
		sibling = next(e for e in entries if e['name'] == 'another')
		self.assertNotEqual(inner['address'], outer['address'])
		self.assertEqual(len({inner['address'], outer['address'], *(e['address'] for e in params)}), 4)
		self.assertTrue(any(sibling['address'] <= e['address'] < sibling['address'] + sibling['size'] for e in (inner, outer, *params)))
		self.assertIn('shared_with', sibling)

	def test_unrelated_same_named_temps_may_have_different_sizes(self):
		source = ('func void first():\n temp u8 value = 1\n asm(\n lda value\n )\nendfunc\n'
			'func void second():\n temp u16 value = 1\n asm(\n lda value\n )\nendfunc\nfirst()\nsecond()\n')
		entries, _ = allocate(source)
		values = [e for e in entries if e['name'] == 'value']
		self.assertEqual([e['size'] for e in values], [1, 2])
		self.assertEqual(values[0]['address'], values[1]['address'])

	def test_interrupt_shared_temporary_is_saved_by_wrapper(self):
		from src.whizlang.codegen import Generator
		from src.whizlang.typecheck import analyze
		source = ('func void work():\n temp u8 foreground = 7\n asm(\n lda foreground\n )\nendfunc\n'
			'func irq tick():\n temp u8 interruptvalue = 3\n asm(\n lda interruptvalue\n )\nendfunc\nwork()\n')
		tree, _ = analyze(source)
		generator = Generator(tree)
		by_name = {entry['name']: entry for entry in generator.allocator.entries}
		address = by_name['foreground']['address']
		self.assertEqual(address, by_name['interruptvalue']['address'])
		wrapper = generator.generate().split('wl_irq:', 1)[1].split('.export wl_nmi', 1)[0]
		self.assertIn(f'lda ${address:04X}\n\tpha', wrapper)
		self.assertIn(f'pla\n\tsta ${address:04X}', wrapper)

	def test_inline_assembly_taking_temporary_address_is_exclusive(self):
		source = ('func void first():\n temp u8 value = 1\n asm(\n lda #<value\n )\nendfunc\n'
			'func void second():\n temp u8 other = 1\n asm(\n lda other\n )\nendfunc\nfirst()\nsecond()\n')
		entries, _ = allocate(source)
		values = {e['name']: e['address'] for e in entries}
		self.assertNotEqual(values['value'], values['other'])

	def test_writable_tile_bank_base_makes_temporary_exclusive(self):
		rows = ' '.join(['11111111'] * 8)
		source = (f'func u16 address():\n temp tile escaped = [{rows}]\n return escaped[p0]\nendfunc\n'
			f'func void second():\n temp tile other = [{rows}]\n asm(\n lda other\n )\nendfunc\n'
			'u16 pointer = address()\nsecond()\nasm(\n lda pointer\n)\n')
		entries, _ = allocate(source)
		values = {entry['name']: entry['address'] for entry in entries}
		self.assertTrue(values['escaped'] + 16 <= values['other'] or values['other'] + 16 <= values['escaped'])

	def test_temporary_addresses_and_opaque_calls_are_exclusive(self):
		source = (
			'func u16 address():\n temp u8 escaped = 0\n return @escaped\nendfunc\n'
			'func void first():\n temp u8 normal = 0\n asm(\n lda normal\n )\nendfunc\n'
			'func void second():\n temp u8 other = 0\n asm(\n lda other\n )\nendfunc\n'
			'u16 pointer = address()\nfirst()\nsecond()\n asm(\n lda pointer\n )\n')
		entries, _ = allocate(source)
		by_name = {e['name']: e for e in entries}
		self.assertNotEqual(by_name['escaped']['address'], by_name['normal']['address'])
		self.assertEqual(by_name['normal']['address'], by_name['other']['address'])
		entries, _ = allocate(source.replace('lda normal', 'lda normal\n jsr unknown_routine'))
		by_name = {e['name']: e for e in entries}
		self.assertNotEqual(by_name['normal']['address'], by_name['other']['address'])

	def test_length_prefixed_arrays(self):
		entries, _ = allocate('arr u8 bytes = [1, 2, 3]\narr u16 words = [1, 2]\narr u8 empty = []\nasm(\n lda bytes\n lda words\n lda empty\n)\n')
		by_name = {e['name']: e for e in entries}
		self.assertEqual([by_name[n]['size'] for n in ('bytes', 'words', 'empty')], [4, 5, 1])
		self.assertGreaterEqual(by_name['words']['address'], by_name['bytes']['address'] + 4)
		with self.assertRaisesRegex(SemanticError, '255 elements'):
			allocate('arr u8 many = [' + ','.join('0' for _ in range(256)) + ']\n')

	def test_cli_hex_addresses(self):
		result = subprocess.run([sys.executable, str(ROOT / 'src/whizlang/allocator.py'),
			str(ROOT / 'src/whizlang/examples/example1.wl')], capture_output=True, text=True, check=True)
		entries = json.loads(result.stdout)['allocations']
		self.assertTrue(entries)
		for entry in entries:
			self.assertRegex(entry['address'], r'^\$[0-9A-F]{4}$')
			self.assertNotIn('address_hex', entry)


if __name__ == '__main__': unittest.main()
