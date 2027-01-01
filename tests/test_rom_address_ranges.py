#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

"""Synthetic address-selection and indexed-wrap checks for ROM analysis."""

import argparse
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
	"reachability", ROOT / "tools/gamate-rom-mirror-reachability.py")
REACHABILITY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REACHABILITY)
ACCESS = REACHABILITY.ACCESS_REPORT


class AddressRangeTests(unittest.TestCase):
	def test_parse_and_union(self):
		ranges = [ACCESS.parse_address_range("$0000-$0002"),
			ACCESS.parse_address_range("0x0002-0004"), ACCESS.parse_address_range("ffff")]
		self.assertEqual(ACCESS.selected_addresses(ranges), {0, 1, 2, 3, 4, 0xffff})
		for value in ("-1", "ffff-0000", "10000", "bad-range"):
			with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
				ACCESS.parse_address_range(value)

	def test_index_wrap(self):
		selected = {0, 1, 2, 0xfe, 0xff, 0xffff}
		self.assertEqual(ACCESS.indexed_candidates(0xfe, selected, True), {0, 1, 2, 0xfe, 0xff})
		self.assertEqual(ACCESS.indexed_candidates(0xffff, selected), {0, 1, 2, 0xfe, 0xffff})

	def test_selected_operands_in_synthetic_listing(self):
		listing = """; Synthetic address test.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A2 01     LDX #$01
000032  6032  B5 FF     LDA $FF,X
000034  6034  8D 01 50  STA $5001
000037  6037  BD FF FF  LDA $FFFF,X
00003A  603A  60        RTS
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			selected = frozenset({0, 0x5001})
			linear = ACCESS.parse_listing(path, selected)
			reached = REACHABILITY.scan_game(path, addresses=selected)
			for result in (linear, reached):
				self.assertEqual(result["indexed_read"], {0})
				self.assertEqual(result["direct_write"], {0x5001})
			self.assertEqual(reached["direct_read"], set())
			command = [sys.executable, str(ROOT / "tools/gamate-rom-mirror-reachability.py"), directory]
			first = subprocess.run(command + ["--range", "0000"], check=True,
				capture_output=True, text=True).stdout
			second = subprocess.run(command + ["--range", "5001"], check=True,
				capture_output=True, text=True).stdout
			repeated = subprocess.run(command + ["--range", "0000"], check=True,
				capture_output=True, text=True).stdout
			self.assertIn("Direct write addresses observed: 0 / 1", first)
			self.assertIn("Direct write addresses observed: 1 / 1: $5001", second)
			self.assertEqual(first, repeated)


if __name__ == "__main__":
	unittest.main()
