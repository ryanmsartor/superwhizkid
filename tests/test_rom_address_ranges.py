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
	def test_banked_nested_pointer_table(self):
		# Synthetic four-bank cartridge. Selector 0 picks bank 1, whose first
		# pointer identifies a second table containing the target $0401.
		banks = {index: bytearray([0xff] * 0x4000) for index in range(4)}
		banks[0][0x100] = 1
		banks[0][0x200:0x202] = bytes((0x00, 0xa0))
		banks[1][0:2] = bytes((0x00, 0xa1))
		banks[1][0x100:0x102] = bytes((0x01, 0x04))
		positions = set()
		def emit(pc, instructions):
			for instruction in instructions:
				positions.add((0, pc - 0x6000))
				banks[0][pc - 0x6000:pc - 0x6000 + len(instruction)] = bytes(instruction)
				pc += len(instruction)
		emit(0x6300, [(0xae,0x00,0x02), (0xbd,0x00,0x61), (0x8d,0x00,0xc0),
			(0xad,0x00,0x02), (0x0a,), (0xaa,), (0xbd,0x00,0x62), (0x85,0x02),
			(0xbd,0x01,0x62), (0x85,0x03), (0xa0,0), (0xb1,0x02), (0x85,0),
			(0xc8,), (0xb1,0x02), (0x85,1), (0x60,)])
		emit(0x6400, [(0x20,0x00,0x63), (0xb1,0), (0x48,), (0xc8,), (0xb1,0),
			(0x85,1), (0x68,), (0x85,0), (0xa0,0), (0xb1,0), (0x60,)])
		chains = REACHABILITY.nested_pointer_table_candidates(banks, positions, {0x0401, 0x0404})
		self.assertEqual(len(chains), 1)
		self.assertEqual(chains[0][4][0x0401], (0, 1, 0xa000, 0xa100, 0, 0x0401, 0))
		self.assertEqual(chains[0][4][0x0404], (0, 1, 0xa000, 0xa100, 0, 0x0401, 3))
		self.assertEqual(REACHABILITY.nested_pointer_table_candidates(banks, positions, {0x0401}, True), [])
		banks[1][0x100:0x102] = bytes((0xff, 0xff))
		wrapped = REACHABILITY.nested_pointer_table_candidates(banks, positions, {0x0000})
		self.assertEqual(wrapped[0][4][0x0000], (0, 1, 0xa000, 0xa100, 0, 0xffff, 1))
		banks[0][0x406] = 0xea  # Replace INY in the synthetic consumer with NOP.
		self.assertEqual(REACHABILITY.nested_pointer_table_candidates(banks, positions, {0x0000}), [])

	def test_runtime_observation_and_partial_trace(self):
		listing = """; Synthetic trace test.bin
000020  6020  60        RTS
000023  6023  60        RTS
000026  6026  60        RTS
"""
		trace = """GAMATE_ADDRESS_TRACE 1
cartridge=Synthetic trace test.bin
bios=synthetic
post-entry frames=10 inputs=none
selected CPU addresses: $0400-$0402
frame=3 pc=$6020 address=$0401 access=R dummy=0 count=1
unique=1 omitted=0
"""
		with tempfile.TemporaryDirectory() as directory:
			root = Path(directory)
			(root / "synthetic.asm").write_text(listing, encoding="utf-8")
			trace_path = root / "synthetic.trace"
			trace_path.write_text(trace, encoding="utf-8")
			command = [sys.executable, str(ROOT / "tools/gamate-rom-mirror-reachability.py"),
				directory, "--trace", str(trace_path)]
			result = subprocess.run(command, check=True, capture_output=True, text=True)
			self.assertIn("Observed read addresses: 1: $0401", result.stdout)
			self.assertIn("| 3 | $6020 | $0401 | read | 0 | 1 |", result.stdout)
			self.assertIn("Observed addresses absent from the direct/indexed candidate union: 1: $0401", result.stdout)
			filtered = subprocess.run(command + ["--range", "0402"], check=True,
				capture_output=True, text=True)
			self.assertIn("Observed read addresses: 0: —", filtered.stdout)
			trace_path.write_text(trace.replace("omitted=0", "omitted=1"), encoding="utf-8")
			partial = subprocess.run(command, check=True, capture_output=True, text=True)
			self.assertIn("Some supplied traces report omitted events", partial.stdout)
			trace_path.write_text(trace.rsplit("unique=", 1)[0], encoding="utf-8")
			result = subprocess.run(command, capture_output=True, text=True)
			self.assertNotEqual(result.returncode, 0)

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
