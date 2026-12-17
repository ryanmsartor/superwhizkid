# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import importlib.util
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('bios_space_audit', ROOT / 'tools/gamate-bios-space-audit.py')
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def listing_line(offset, source='', byte_text=''):
    return f'{offset:06X}r 1  {byte_text:<13}{source}\n'


class BiosSpaceAuditTests(unittest.TestCase):
    def test_listing_skips_zero_padding_and_counts_repeat_continuations(self):
        listing = ''.join([
            listing_line(0, '.segment "CODE"'),
            listing_line(0, 'entry:'),
            listing_line(0, '.res 0, $EA'),
            listing_line(0, '.repeat 8', 'EA EA EA EA'),
            listing_line(4, '', 'EA EA EA EA'),
            listing_line(8, 'nop'),
            listing_line(8, '.endrepeat'),
            listing_line(8, '.res 2, $EA', 'EA EA'),
            listing_line(10, 'nop', 'EA'),
            listing_line(11, 'nop', 'EA'),
            listing_line(12, '.segment "VECTORS"'),
        ])
        segments = [{'name': 'CODE', 'start': 0xF000, 'end': 0xF00B, 'size': 12},
                    {'name': 'VECTORS', 'start': 0xFFFA, 'end': 0xFFFF, 'size': 6}]
        found = AUDIT.parse_listing(listing, segments, bytes([0xEA]) * 4096)
        self.assertEqual([(item['kind'], item['start'], item['size']) for item in found], [
            ('repeated NOPs', 0xF000, 8), ('reserved layout padding', 0xF008, 2),
            ('standalone NOP run', 0xF00A, 2)])
        self.assertTrue(all(item['all_ea'] for item in found))

    def test_rejects_overlapping_segment_map(self):
        text = ('Segment list:\nCODE 00F000 00F003 000004 00001\n'
                'OTHER 00F003 00F004 000002 00001\nExports list by name:\n')
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            AUDIT.parse_map(text)

    @unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
    def test_current_image_inventory_is_consistent(self):
        report = AUDIT.audit(ROOT / 'src/bios/gamate_bios.s', ROOT / 'src/bios/gamate_bios.cfg')
        self.assertEqual(report['size'], 4096)
        self.assertEqual(len(report['sha256']), 64)
        self.assertEqual(sum(segment['size'] for segment in report['segments']) +
                         sum(gap['size'] for gap in report['linker_gaps']), 4096)
        for candidate in report['candidates']:
            segment = next(item for item in report['segments'] if item['name'] == candidate['segment'])
            self.assertLessEqual(segment['start'], candidate['start'])
            self.assertLessEqual(candidate['end'], segment['end'])
            self.assertEqual(candidate['size'], candidate['end'] - candidate['start'] + 1)
            self.assertTrue(candidate['all_ea'])
        self.assertTrue(any(item['kind'] == 'repeated NOPs' and item['size'] >= 8 for item in report['candidates']))
        result = subprocess.run([sys.executable, str(ROOT / 'tools/gamate-bios-space-audit.py'), '--json'],
                                capture_output=True, text=True, check=True)
        self.assertIn(report['sha256'], result.stdout)


if __name__ == '__main__':
    unittest.main()
