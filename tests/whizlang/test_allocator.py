# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import unittest
import json
import subprocess
import sys
from pathlib import Path
from src.whizlang.allocator import AllocationError, allocate
from src.whizlang.semantic import SemanticError

ROOT = Path(__file__).resolve().parents[2]


class AllocatorTests(unittest.TestCase):
	def test_bios_descriptor_and_parameters(self):
		entries, _ = allocate((ROOT / 'src/whizlang/lib/bios_calls.wl').read_text())
		descriptor = next(e for e in entries if e['name'] == '_glyph_descriptor')
		self.assertEqual((descriptor['address'], descriptor['size']), (0x004, 2))
		text = next(e for e in entries if e['name'] == 'text')
		self.assertEqual((text['category'], text['size']), ('parameter', 2))
		self.assertNotIn('MAX_TEXT_LENGTH', [e['name'] for e in entries])

	def test_example_record_layout(self):
		entries, _ = allocate((ROOT / 'src/whizlang/examples/example1.wl').read_text())
		player = next(e for e in entries if e['name'] == 'player')
		fields = [e for e in entries if e.get('parent') == player['symbol']]
		self.assertEqual(player['size'], 12)
		self.assertEqual([(e['name'], e['address'] - player['address']) for e in fields],
			[('name', 0), ('score', 8), ('x_pos', 9), ('y_pos', 10), ('cur_health', 11)])

	def test_zero_page_and_nonoverlap(self):
		entries, _ = allocate('u8 normal = 1\nzp u16 ptr = 2\nt zp u8 count = 0\n')
		by_name = {e['name']: e for e in entries}
		self.assertEqual(by_name['ptr']['address'], 4)
		self.assertEqual(by_name['count']['address'], 0x16)
		self.assertEqual(by_name['normal']['address'], 0x17)

	def test_general_ram_after_zero_page_fills(self):
		source = ('str fill = "' + 'X' * 86 + '"\nu8 normal = 1\n'
			'zp u16 first = 0\nzp u16 second = 0\nzp u8 third = 0\n')
		entries, _ = allocate(source)
		by_name = {e['name']: e for e in entries}
		self.assertEqual(by_name['fill']['address'], 0xA9)
		self.assertEqual(by_name['normal']['address'], 0x200)
		self.assertEqual([by_name[n]['address'] for n in ('first', 'second', 'third')],
			[0x04, 0x16, 0x20])

	def test_exhaustion_and_unknown_sizes(self):
		for source in ('zp str text = "' + 'X' * 92 + '"\n',
			'arr u8 numbers\n', 'str text\n', 'b1 value\n'):
			with self.subTest(source=source), self.assertRaises(AllocationError): allocate(source)

	def test_shared_temp_and_loop_iterator(self):
		source = 'if true:\ntemp u8 count = 1\nfi\nif true:\nt u8 count = 2\nfi\nfor idx in 0..2:\nendfor\n'
		entries, _ = allocate(source)
		counts = [e for e in entries if e['name'] == 'count']
		self.assertEqual(counts[0]['address'], counts[1]['address'])
		self.assertIn('shared_with', counts[1])
		self.assertTrue(any(e['category'] == 'iterator' for e in entries))

	def test_length_prefixed_arrays(self):
		entries, _ = allocate('arr u8 bytes = [1, 2, 3]\narr u16 words = [1, 2]\narr u8 empty = []\n')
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
