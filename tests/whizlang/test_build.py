# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import tempfile
import unittest
from pathlib import Path

from src.whizlang.build import build, finalize, SIGNATURE
from src.whizlang.parser import ParseError

ROOT = Path(__file__).resolve().parents[2]


class CartridgeImageTests(unittest.TestCase):
	def test_checksum_and_layout_validation(self):
		image = bytearray(0x8000)
		image[2] = 1
		image[5:0x1e] = SIGNATURE
		for offset in (0x20, 0x23, 0x26): image[offset] = 0x4c
		image[0x1000:0x2000] = bytes([0xff]) * 0x1000
		result = finalize(image)
		self.assertEqual(int.from_bytes(result[:2], 'little'), 0xf000)
		self.assertEqual(image[:2], b'\0\0')
		with self.assertRaisesRegex(ValueError, 'expected'): finalize(image[:-1])
		image[5] = 0
		with self.assertRaisesRegex(ValueError, 'header'): finalize(image)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_build_and_preserve_output_on_failure(self):
		with tempfile.TemporaryDirectory() as directory:
			output = Path(directory) / 'hello.bin'
			build(ROOT / 'src/whizlang/examples/hello.wl', output)
			image = output.read_bytes()
			self.assertEqual(len(image), 0x8000)
			self.assertEqual(image[5:0x1e], SIGNATURE)
			self.assertEqual(int.from_bytes(image[:2], 'little'), sum(image[0x1000:0x2000]) & 0xffff)
			self.assertTrue(all(image[i] == 0x4c for i in (0x20, 0x23, 0x26)))
			self.assertEqual(image[0x29:0x31], bytes(8))  # Space.
			self.assertNotEqual(image[0xb9:0xc1], bytes(8))  # H.
			bad = Path(directory) / 'bad.wl'
			bad.write_text('u8\n')
			with self.assertRaises(ParseError): build(bad, output)
			self.assertEqual(output.read_bytes(), image)


if __name__ == '__main__': unittest.main()
