#!/usr/bin/env python3
# Copyright (c) 2026 Ry
# SPDX-License-Identifier: GPL-2.0-or-later

"""Turn a binary asset into a C byte array for static linking."""

import pathlib
import sys


def main():
	if len(sys.argv) != 3:
		raise SystemExit("usage: embed-binary.py INPUT OUTPUT")
	data = pathlib.Path(sys.argv[1]).read_bytes()
	if len(data) != 0x1000:
		raise SystemExit(f"expected a 4096-byte SWK BIOS, got {len(data)} bytes")
	lines = [
		"/* Copyright (c) 2026 Ry */",
		"/* SPDX-License-Identifier: GPL-2.0-or-later */",
		"#include <stdint.h>",
		"const uint8_t embeddedSwkBios[0x1000] = {",
	]
	for offset in range(0, len(data), 12):
		lines.append("\t" + ", ".join(f"0x{value:02X}" for value in data[offset:offset + 12]) + ",")
	lines.append("};")
	pathlib.Path(sys.argv[2]).write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
	main()
