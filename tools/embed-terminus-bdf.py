#!/usr/bin/env python3
"""Embed unmodified Terminus BDF files as byte arrays in a generated C source."""

# Copyright (c) 2026 Ry
#
# SPDX-License-Identifier: GPL-2.0-or-later

import pathlib
import sys


def emit_array(name: str, data: bytes) -> str:
	lines = [f"const unsigned char {name}[] = {{"]
	for offset in range(0, len(data), 16):
		lines.append("\t" + ", ".join(f"0x{value:02X}" for value in data[offset:offset + 16]) + ",")
	lines.append("};")
	lines.append(f"const unsigned long {name}Size = sizeof({name});")
	return "\n".join(lines)


def main() -> int:
	if len(sys.argv) != 4:
		print("usage: embed-terminus-bdf.py REGULAR_BDF BOLD_BDF OUTPUT_C", file=sys.stderr)
		return 2
	regular = pathlib.Path(sys.argv[1]).read_bytes()
	bold = pathlib.Path(sys.argv[2]).read_bytes()
	output = pathlib.Path(sys.argv[3])
	contents = "\n".join([
		"/* Generated from the unmodified Terminus Font 4.49.1 BDF assets.",
		" * Copyright (C) 2020 Dimitar Toshkov Zhekov.",
		" * Font data licensed under SIL Open Font License 1.1; see assets/fonts/terminus/OFL.TXT.",
		" * Reserved Font Name: Terminus Font. */",
		"#include <stddef.h>",
		emit_array("terminusRegularBdf", regular),
		emit_array("terminusBoldBdf", bold),
		"",
	])
	output.write_text(contents, encoding="ascii")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
