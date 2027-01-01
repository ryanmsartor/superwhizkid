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
	def test_indirect_target_page_pattern_is_exact(self):
		selected = set(range(0x0400, 0x040b)) | {
			page * 256 + offset for page in range(5, 32) for offset in range(2, 9)}
		self.assertEqual(REACHABILITY.format_indirect_targets(selected),
			"$0400-$040A; pages $05-$1F: offsets $02-$08")
		self.assertEqual(REACHABILITY.format_indirect_targets({0x1004}), "$1004")

	def test_counted_indirect_copy_excludes_only_proven_mapper_forks(self):
		def scan(low, high, alternate_entry=False):
			stub = "4C 40 A0  JMP $A040" if alternate_entry else "60        RTS"
			listing = f"""; Synthetic counted copy.bin
000020  6020  4C 30 A0  JMP $A030
000023  6023  {stub}
000026  6026  60        RTS
000030  A030  A9 {low:02X}     LDA #${low:02X}
000032  A032  85 00     STA $00
000034  A034  A9 {high:02X}     LDA #${high:02X}
000036  A036  85 01     STA $01
000038  A038  A2 00     LDX #$00
00003A  A03A  AC 00 02  LDY $0200
00003D  A03D  BD 0C 02  LDA $020C,X
000040  A040  91 00     STA ($00),Y
000042  A042  C8        INY
000043  A043  E8        INX
000044  A044  E0 08     CPX #$08
000046  A046  D0 F5     BNE $A03D
000048  A048  60        RTS
008042  A042  0E 04 10  ASL $1004
00C000  A000  60        RTS
"""
			with tempfile.TemporaryDirectory() as directory:
				path = Path(directory) / "synthetic.asm"
				path.write_text(listing, encoding="utf-8")
				return REACHABILITY.scan_game(path)
		refined = scan(0x68, 0x03)
		self.assertNotIn(0x1004, refined["direct_read"])
		self.assertEqual(refined["proven_mapper_loops"], [(0, 0xa038, 0xa040, 8, (0x0368,))])
		store = next(site for site in refined["indirect_write_sites"] if site[2] == 0xa040)
		self.assertNotIn(None, refined["indirect_targets"][store])
		self.assertIn(0x1004, refined["indirect_targets"][store])
		self.assertNotIn(0xc000, refined["indirect_targets"][store])
		alternate = scan(0x68, 0x03, alternate_entry=True)
		self.assertIn(0x1004, alternate["direct_read"])
		self.assertEqual(alternate["proven_mapper_loops"], [])
		possible = scan(0xff, 0xbf)
		self.assertIn(0x1004, possible["direct_read"])
		self.assertEqual(possible["proven_mapper_loops"], [])

	def test_conditional_indirect_store_loop_tracks_pointer_aliases(self):
		for pointer in (0x0368, 0x03a0):
			self.assertIs(REACHABILITY.check_indirect_store_loop(pointer, 8, 0xc000), False)
		# An arbitrary first store can overwrite the pointer's high byte.
		self.assertIsInstance(REACHABILITY.check_indirect_store_loop(0x0000, 2, 0xc002), tuple)
		self.assertEqual(REACHABILITY.check_indirect_store_loop(0x03a0, 8, 0x1004,
			initial_y_values=(0x60,)), (5, 0x0fa0, 0x64))
		self.assertIs(REACHABILITY.check_indirect_store_loop(0x03a0, 8, 0x1004,
			initial_y_values=(0,)), False)
		self.assertIsNone(REACHABILITY.check_indirect_store_loop(0x03a0, 8, 0xc000, state_limit=1))

	def test_witness_branch_check_uses_known_registers_conservatively(self):
		def step(pc, text, edge="fall-through"):
			return (0, pc, 0, 0, None, None, None, None, None, edge, text)
		prefix = [step(0x6000, "LDX #$00"), step(0x6002, "INX"),
			step(0x6003, "CPX #$08"), step(0x6005, "BNE $6002")]
		self.assertEqual(REACHABILITY.check_abstract_path(prefix + [step(0x6007, "RTS")]),
			(0, 0x6005, "BNE must be taken"))
		self.assertIsNone(REACHABILITY.check_abstract_path(prefix +
			[step(0x6002, "INX", "conditional branch")]))
		# An unknown call result prevents a false contradiction.
		unknown = [step(0x6000, "LDX #$00"), step(0x6002, "JSR $6100"),
			step(0x6005, "CPX #$08", "JSR return"), step(0x6007, "BNE $6000"),
			step(0x6009, "RTS")]
		self.assertIsNone(REACHABILITY.check_abstract_path(unknown))
		# Taken and fall-through may name the same instruction.
		same_target = [step(0x6000, "LDX #$00"), step(0x6002, "CPX #$08"),
			step(0x6004, "BNE $6006"), step(0x6006, "RTS")]
		self.assertIsNone(REACHABILITY.check_abstract_path(same_target))

	def test_indirect_mapper_targets_and_mirrored_pointer_overwrite(self):
		# Purpose-built banked program: the store may switch to bank 2, where
		# the same next PC contains a read/modify/write of $1004.
		def analyze(high, low, y, alias=False, indirect_alias=False):
			prefix = ("00003A  603A  AD 00 02  LDA $0200\n"
				"00003D  603D  8D 01 04  STA $0401\n") if alias else ""
			if indirect_alias:
				prefix = ("00003A  603A  A0 98     LDY #$98\n"
					"00003C  603C  91 00     STA ($00),Y\n"
					"00003E  603E  A0 00     LDY #$00\n")
			load_pc = 0x6040 if alias or indirect_alias else 0x603a
			pc = load_pc + 2
			listing = ("; Synthetic indirect mapper.bin\n"
				"000020  6020  4C 30 60  JMP $6030\n"
				"000023  6023  60        RTS\n"
				"000026  6026  60        RTS\n"
				f"000030  6030  A9 {low:02X}     LDA #${low:02X}\n"
				"000032  6032  85 00     STA $00\n"
				f"000034  6034  A9 {high:02X}     LDA #${high:02X}\n"
				"000036  6036  85 01     STA $01\n"
				f"000038  6038  A0 {y:02X}     LDY #${y:02X}\n" + prefix +
				f"{load_pc - 0x6000:06X}  {load_pc:04X}  A9 02     LDA #$02\n"
				f"{pc - 0x6000:06X}  {pc:04X}  91 00     STA ($00),Y\n"
				f"{pc - 0x6000 + 2:06X}  {pc + 2:04X}  60        RTS\n"
				f"{0x8000 + pc - 0x6000 + 2:06X}  {pc + 2:04X}  0E 04 10  ASL $1004\n"
				"00C000  A000  60        RTS\n")
			# Switches affect the upper window; place the program there.
			listing = listing.replace("6020  4C 30 60  JMP $6030", "6020  4C 30 A0  JMP $A030")
			for address in range(0x6030, 0x6046):
				listing = listing.replace(f"  {address:04X}  ", f"  {address + 0x4000:04X}  ")
			# Physical bank 0 backs the upper window until the store changes it.
			with tempfile.TemporaryDirectory() as directory:
				path = Path(directory) / "synthetic.asm"
				path.write_text(listing, encoding="utf-8")
				if (high, low, y, alias, indirect_alias) == (0xbf, 0xff, 1, False, False):
					command = [sys.executable, str(ROOT / "tools/gamate-rom-mirror-reachability.py"),
						directory, "--explain-site", f"2:{pc + 0x4002:04X}",
						"--check-store-loop", "03A0:8:C000",
						"--check-store-loop", "03A0:8:1004:60"]
					output = subprocess.run(command, check=True, capture_output=True, text=True).stdout
					self.assertIn("One abstract path to the requested site", output)
					self.assertIn("Witness branch check", output)
					self.assertIn("target $C000: excluded under these assumptions", output)
					self.assertIn("target $1004, initial Y=$60: possible at iteration 5", output)
					self.assertIn("bank-select write", output)
					self.assertIn("$00 / $01", output)
				return REACHABILITY.scan_game(path, explain_site=(2, pc + 0x4002))
		self.assertNotIn(0x1004, analyze(0x03, 0x68, 0)["direct_read"])
		switched = analyze(0xbf, 0xff, 1)
		self.assertIn(0x1004, switched["direct_read"])
		self.assertEqual(switched["explanation"][-1][0:2], (2, 0xa03e))
		self.assertEqual(switched["explanation"][-1][-2], "bank-select write")
		self.assertIn(0x1004, analyze(0x03, 0x68, 0, alias=True)["direct_read"])
		self.assertIn(0x1004, analyze(0x03, 0x68, 0, indirect_alias=True)["direct_read"])

	def test_indirect_target_wrap_and_unknown(self):
		self.assertEqual(REACHABILITY.indirect_write_targets("($00),Y", 0xff, 0xff, None, 1), {0})
		self.assertEqual(REACHABILITY.indirect_write_targets("($FF,X)", 0x00, 0xc0, 1, None), {0xc000})
		self.assertIsNone(REACHABILITY.indirect_write_targets("($01),Y", 0, 0xc0, None, 0))
		self.assertIsNone(REACHABILITY.indirect_write_targets("($00),Y", None, 0xc0, None, 0))

	def test_display_titles_keep_alt_and_disambiguate(self):
		results = [{"title": title} for title in (
			"Bomb Blaster (Alt) (Bit Corp) (1990)", "Bomb Blaster (Bit Corp) (1990)",
			"Example (A) (1990)", "Example (B) (1991)")]
		titles = ACCESS.display_titles(results)
		self.assertEqual(titles[results[0]["title"]], "Bomb Blaster (Alt)")
		self.assertEqual(titles[results[1]["title"]], "Bomb Blaster")
		self.assertEqual(titles[results[2]["title"]], results[2]["title"])
		self.assertEqual(titles[results[3]["title"]], results[3]["title"])

	def test_bios_descriptor_data_overlap_preserves_instruction(self):
		# Synthetic F012 descriptor also decodes as reachable code.
		listing = """; Synthetic BIOS overlap.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A9 3B     LDA #$3B
000032  6032  85 00     STA $00
000034  6034  A9 60     LDA #$60
000036  6036  85 01     STA $01
000038  6038  20 12 F0  JSR $F012
00003B  603B  01 EA     ORA ($EA,X)
00003D  603D  60        RTS
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			result = REACHABILITY.scan_game(path)
			self.assertIn((0, 0x6038, 0x3b, "width"), result["bios_data_uses"])
			self.assertIn((0, 0x6038, 0x3c, "selector"), result["bios_data_uses"])
			self.assertEqual(result["f012_descriptors"][0][-1], 2)
			out = Path(directory) / "annotated"
			REACHABILITY.annotate_bios_data(path, out, result["bios_data_uses"], result["reachable_code"])
			annotated = (out / path.name).read_text(encoding="utf-8")
			self.assertIn("; BIOS INPUT: $F012 width", annotated)
			self.assertIn("; BIOS INPUT: $F012 selector", annotated)
			self.assertEqual(annotated.count("overlaps reached code"), 2)
			self.assertIn("00003B  603B  01 EA     ORA ($EA,X)", annotated)
			self.assertEqual("".join(line for line in annotated.splitlines(keepends=True)
				if not line.startswith(("; BIOS INPUT:", "; BIOS input annotations"))), listing)
			self.assertEqual(REACHABILITY.scan_game(out / path.name)["bios_data_uses"], result["bios_data_uses"])
			command = [sys.executable, str(ROOT / "tools/gamate-rom-mirror-reachability.py"),
				directory, "--bios-annotations", directory]
			self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
			self.assertEqual(path.read_text(encoding="utf-8"), listing)

	def test_bios_descriptor_crosses_page(self):
		# Width 2 at $60FE reads selectors at $60FF and $6100.
		listing = """; Synthetic BIOS page crossing.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A9 FE     LDA #$FE
000032  6032  85 00     STA $00
000034  6034  A9 60     LDA #$60
000036  6036  85 01     STA $01
000038  6038  20 12 F0  JSR $F012
00003B  603B  60        RTS
0000FE  60FE  02 11     .byte $02, $11
000100  6100  22        .byte $22
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			uses = REACHABILITY.scan_game(path)["bios_data_uses"]
			self.assertEqual(set(uses), {(0, 0x6038, 0xfe, "width"),
				(0, 0x6038, 0xff, "selector"), (0, 0x6038, 0x100, "selector")})

	def test_f015_known_source_marks_only_first_byte(self):
		listing = """; Synthetic bitmap source.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A9 80     LDA #$80
000032  6032  85 00     STA $00
000034  6034  A9 60     LDA #$60
000036  6036  85 01     STA $01
000038  6038  20 15 F0  JSR $F015
00003B  603B  60        RTS
000080  6080  11 22     .byte $11, $22
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			result = REACHABILITY.scan_game(path)
			self.assertEqual(result["bios_data_uses"], [(0, 0x6038, 0x80, "F015 first-plane source start")])
			out = Path(directory) / "annotated"
			REACHABILITY.annotate_bios_data(path, out, result["bios_data_uses"], result["reachable_code"])
			annotated = (out / path.name).read_text(encoding="utf-8")
			self.assertIn("; BIOS INPUT: $F015 first-plane source start, ROM offsets $000080-$000080", annotated)
			self.assertNotIn("ROM offsets $000080-$000081", annotated)

	def test_bios_descriptor_crosses_mapper_window(self):
		# Synthetic four-bank image: the descriptor starts in fixed bank 0 and
		# its selector is in the explicitly selected upper-window bank 2.
		listing = """; Synthetic BIOS bank crossing.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A9 02     LDA #$02
000032  6032  8D 00 C0  STA $C000
000035  6035  A9 FF     LDA #$FF
000037  6037  85 00     STA $00
000039  6039  A9 9F     LDA #$9F
00003B  603B  85 01     STA $01
00003D  603D  20 12 F0  JSR $F012
000040  6040  60        RTS
003FFF  9FFF  01        .byte $01
004000  A000  55        .byte $55
008000  6000  66        .byte $66
00C000  A000  77        .byte $77
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			uses = REACHABILITY.scan_game(path)["bios_data_uses"]
			self.assertEqual(set(uses), {(0, 0x603d, 0x3fff, "width"),
				(0, 0x603d, 0x8000, "selector")})

	def test_bios_zero_width_wraps_selector_index(self):
		listing = """; Synthetic BIOS zero width.bin
000020  6020  4C 30 60  JMP $6030
000023  6023  60        RTS
000026  6026  60        RTS
000030  6030  A9 FF     LDA #$FF
000032  6032  85 00     STA $00
000034  6034  A9 60     LDA #$60
000036  6036  85 01     STA $01
000038  6038  20 12 F0  JSR $F012
00003B  603B  60        RTS
0000FF  60FF  00        .byte $00
"""
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "synthetic.asm"
			path.write_text(listing, encoding="utf-8")
			uses = REACHABILITY.scan_game(path)["bios_data_uses"]
			self.assertIn((0, 0x6038, 0xff, "width"), uses)
			self.assertIn((0, 0x6038, 0xff, "selector"), uses)
			self.assertIn((0, 0x6038, 0x1fe, "selector"), uses)
			self.assertNotIn((0, 0x6038, 0x1ff, "selector"), uses)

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
