# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

import shutil
import hashlib
import tempfile
import unittest
from pathlib import Path

from src.whizlang.build import build, finalize, SIGNATURE
from src.whizlang.parser import ParseError
from src.whizlang.semantic import SemanticError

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
			self.assertEqual(image[0xb9:0xc1], bytes.fromhex('00 44 44 44 7c 44 44 00'))  # H.
			self.assertEqual(hashlib.sha256(image[0x29:0x251]).hexdigest(),
				'd942a047f216a6ce4df49ebdf4ca320ed1bbe9d27c0e13ef6e854341498f848e')
			bad = Path(directory) / 'bad.wl'
			bad.write_text('u8\n')
			with self.assertRaises(ParseError): build(bad, output)
			self.assertEqual(output.read_bytes(), image)

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_custom_and_explicit_default_fonts(self):
		pattern = '[10000000 01000000 00100000 00010000 00001000 00000100 00000010 00000001]'
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			source, output = root / 'game.wl', root / 'game.bin'
			source.write_text(f"const glyph custom_a @ 'A' = {pattern}\nconst glyph custom_space @ $6029 = {pattern}\n"
				f"const glyph custom_last @ '!' = {pattern}\n"
				'u16 ptr = @custom_a\nasm(\n lda ptr\n sta $00B\n)\n')
			build(source, output)
			image = output.read_bytes()
			expected = bytes([128, 64, 32, 16, 8, 4, 2, 1])
			self.assertEqual(image[0x29:0x31], expected)
			self.assertEqual(image[0x81:0x89], expected)
			self.assertEqual(image[0x249:0x251], expected)
			self.assertEqual(image[0x31:0x81] + image[0x89:0x249], bytes(552 - 24))
			self.assertIn(bytes.fromhex('A9 81 48 A9 60 AA 68'), image[0x251:])
			(root / 'custom_font.wl').write_text(f"const glyph custom_a @ 'A' = {pattern}\n")
			source.write_text('import "./custom_font.wl"\n')
			build(source, output)
			self.assertEqual(output.read_bytes()[0x81:0x89], expected)
			self.assertEqual(output.read_bytes()[0x29:0x81], bytes(0x58))
			source.write_text('import "default_font.wl"\n')
			build(source, output)
			self.assertEqual(hashlib.sha256(output.read_bytes()[0x29:0x251]).hexdigest(),
				'd942a047f216a6ce4df49ebdf4ca320ed1bbe9d27c0e13ef6e854341498f848e')

	@unittest.skipUnless(shutil.which('ca65') and shutil.which('ld65'), 'cc65 required')
	def test_reject_invalid_or_duplicate_placements(self):
		pattern = '[00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]'
		cases = (
			(f"const glyph one @ 'A' = {pattern}\nconst glyph two @ $6081 = {pattern}\n", 'duplicate glyph placement'),
			(f'const glyph one @ $602A = {pattern}\n', 'must be an F012 slot start'),
			(f'const glyph one @ $6251 = {pattern}\n', 'must be an F012 slot start'),
			(f'glyph one @ $6029 = {pattern}\n', 'requires a const glyph'),
			('const u8 one @ $6029 = 1\n', 'requires a const glyph'),
			(f'if true:\n const glyph one @ $6029 = {pattern}\nfi\n', 'must be declared at top level'),
			(f'const glyph one @ (1 + 2) = {pattern}\n', 'must be a character or address literal'),
			('const glyph one @ $6029\n', 'requires an initializer'),
		)
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			for source_text, message in cases:
				with self.subTest(source=source_text), self.assertRaisesRegex((SemanticError, ValueError), message):
					source = root / 'bad.wl'
					source.write_text(source_text)
					build(source, root / 'out.bin')


if __name__ == '__main__': unittest.main()
