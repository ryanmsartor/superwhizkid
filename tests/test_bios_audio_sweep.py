# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BiosAudioSweepTests(unittest.TestCase):
	def test_reports_both_campaigns_without_bios_as_cartridge(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			for name in ('gamate_bios_umc.bin', 'gamate_bios_bit.bin', 'gamate_bios_swk.bin', 'A Game.bin', 'B Game.bin'):
				(root / name).write_bytes(bytes(16))
			tool = root / 'fake-comparator'
			tool.write_text('#!/usr/bin/env python3\nprint("10\\t2\\t3\\t4\\t5\\t0\\t1\\t6\\t7\\t8")\n')
			tool.chmod(0o755)
			result = subprocess.run([sys.executable, str(ROOT / 'tools/gamate-bios-audio-sweep.py'),
				str(root), str(root / 'gamate_bios_swk.bin'), '--comparator', str(tool), '--frames', '2', '--jobs', '2'],
				capture_output=True, text=True, check=True)
			self.assertIn('Completed 2 cartridges x 2 input schedules.', result.stdout)
			self.assertEqual(result.stdout.count('| A Game |'), 2)
			self.assertEqual(result.stdout.count('| B Game |'), 2)
			self.assertNotIn('gamate_bios_', result.stdout)
			self.assertIn('| 10 | 2 | 3 | 4 | 5 | 6/7 | 8 | 0/1 |', result.stdout)

	def test_invalid_comparator_output_fails(self):
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			for name in ('gamate_bios_umc.bin', 'swk.dat', 'game.bin'):
				(root / name).write_bytes(bytes(16))
			tool = root / 'fake-comparator'
			tool.write_text('#!/usr/bin/env python3\nprint("invalid")\n')
			tool.chmod(0o755)
			result = subprocess.run([sys.executable, str(ROOT / 'tools/gamate-bios-audio-sweep.py'),
				str(root), str(root / 'swk.dat'), '--comparator', str(tool)], capture_output=True, text=True)
			self.assertNotEqual(result.returncode, 0)
			self.assertIn('invalid comparator output', result.stderr)


if __name__ == '__main__':
	unittest.main()
