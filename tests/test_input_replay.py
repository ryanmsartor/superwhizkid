# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
"""End-to-end input replay with purpose-written synthetic firmware and cartridge."""
import argparse
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

BINARY = None


class InputReplayTests(unittest.TestCase):
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		root = Path(self.temp.name)
		# Synthetic BIOS: read controller, write RAM $04, repeat from $F000.
		bios = bytearray(4096)
		bios[:8] = bytes((0xAD, 0x00, 0x44, 0x85, 0x04, 0x4C, 0x00, 0xF0))
		bios[0xFFC:0xFFE] = b'\x00\xF0'
		rom = bytes(32768)
		self.rom, self.bios, self.recording = root / 'synthetic.bin', root / 'bios.bin', root / 'input.txt'
		self.rom.write_bytes(rom)
		self.bios.write_bytes(bios)
		self.header = f'SWK_INPUT 1 {len(rom)} {zlib.crc32(rom):08X} {zlib.crc32(bios):08X}\n'

	def run_replay(self, body, *options):
		self.recording.write_text(self.header + body)
		return subprocess.run([BINARY, str(self.rom), str(self.bios), str(self.recording), *options],
			capture_output=True, text=True)

	def test_replay_inputs_pc_and_ram_events(self):
		result = self.run_replay('I 7 FF\nI 14 FE\nEND 27\n', '--pc', 'F000', '--watch', '004')
		self.assertEqual(result.returncode, 0, result.stderr)
		self.assertIn('INPUT 7 FF\n', result.stdout)
		self.assertIn('INPUT 14 FE\n', result.stdout)
		self.assertIn('PC 7 F000', result.stdout)
		self.assertIn('PC 17 F000', result.stdout)
		self.assertIn('PC=F003 W 004', result.stdout)
		self.assertTrue(result.stdout.endswith('END 27\n'))

	def test_rejects_incomplete_and_wrong_timing(self):
		for body in ('I 7 FF\n', 'I 7 FF\nABORT\n', 'I 7 FF\nI 7 FE\nEND 27\n',
			'I 8 FF\nEND 27\n', 'I 7 FF\nEND 26\n', 'I 7 100\nEND 27\n'):
			with self.subTest(body=body): self.assertNotEqual(self.run_replay(body).returncode, 0)

	def test_rejects_mismatched_content_and_stack_watch(self):
		self.recording.write_text(self.header.replace('SWK_INPUT 1 ', 'SWK_INPUT 1 1') + 'I 7 FF\nEND 27\n')
		result = subprocess.run([BINARY, str(self.rom), str(self.bios), str(self.recording)], capture_output=True, text=True)
		self.assertNotEqual(result.returncode, 0)
		self.assertNotEqual(self.run_replay('I 7 FF\nEND 27\n', '--watch', '100').returncode, 0)
		self.assertNotEqual(self.run_replay('I 7 FF\nEND 27\n', '--watch', '004').returncode, 0)
		self.assertNotEqual(self.run_replay('I 7 FF\nEND 27\n', '--changed-axy').returncode, 0)

	def test_changed_register_filter(self):
		result = self.run_replay('I 7 FF\nEND 47\n', '--pc', 'F000', '--changed-axy')
		self.assertEqual(result.returncode, 0, result.stderr)
		self.assertEqual(sum(line.startswith('PC ') for line in result.stdout.splitlines()), 2)


if __name__ == '__main__':
	parser = argparse.ArgumentParser()
	parser.add_argument('binary')
	args = parser.parse_args()
	BINARY = args.binary
	unittest.main(argv=[__file__])
