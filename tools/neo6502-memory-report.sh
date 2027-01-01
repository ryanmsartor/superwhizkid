#!/usr/bin/env bash
# Copyright (c) 2027 Ry
# SPDX-License-Identifier: GPL-2.0-or-later
set -euo pipefail

if (( $# != 1 )) || [[ ! -f $1 ]]; then
	echo "usage: bash tools/neo6502-memory-report.sh FIRMWARE_ELF" >&2
	exit 2
fi
for tool in arm-none-eabi-gcc arm-none-eabi-nm; do
	if ! command -v "$tool" >/dev/null; then
		echo "missing required tool: $tool" >&2
		exit 2
	fi
done
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
temporary=$(mktemp -d /tmp/swk-neo6502-memory.XXXXXX)
trap 'rm -f "$temporary/layout.o" "$temporary/layout.nm" "$temporary/firmware.nm"; rmdir "$temporary"' EXIT

arm-none-eabi-gcc -std=c11 -mcpu=cortex-m0plus -mthumb -I "$root/src" \
	-x c -c -o "$temporary/layout.o" - <<'EOF'
#include "core/gamate.h"
const unsigned char machine[sizeof(struct Gamate)] = {0};
const unsigned char diagnostics[sizeof(struct GamateDiagnostics)] = {0};
const unsigned char debugger[sizeof(struct GamateDebug)] = {0};
const unsigned char frame_buffer[sizeof(((struct Gamate *)0)->frameBuffer)] = {0};
const unsigned char lcd_accum[sizeof(((struct Gamate *)0)->lcdAccum)] = {0};
const unsigned char ram_vram_bios[sizeof(((struct Gamate *)0)->ram)
	+ sizeof(((struct Gamate *)0)->vram) + sizeof(((struct Gamate *)0)->bios)] = {0};
EOF
arm-none-eabi-nm -S "$temporary/layout.o" > "$temporary/layout.nm"
arm-none-eabi-nm -S -C "$1" > "$temporary/firmware.nm"

value() {
	local hex
	hex=$(awk -v name="$1" '$3 == name { print $1; found=1; exit }
		END { if (!found) exit 1 }' "$temporary/firmware.nm") || {
		echo "missing linker symbol: $1" >&2
		return 1
	}
	printf '%d' "$((16#$hex))"
}
size() {
	local hex
	hex=$(awk -v name="$1" 'NF >= 4 && substr($0, index($0, $4)) == name {
		print $2; found=1; exit } END { if (!found) exit 1 }' "$2") || {
		echo "missing allocation symbol: $1" >&2
		return 1
	}
	printf '%d' "$((16#$hex))"
}

end=$(value __end__)
heap_limit=$(value __HeapLimit)
stack0_top=$(value __StackTop)
stack0_bottom=$(value __StackBottom)
stack1_top=$(value __StackOneTop)
stack1_bottom=$(value __StackOneBottom)
if (( end < 0x20000000 || heap_limit != 0x20040000 || end > heap_limit )); then
	echo "unsupported linker layout: expected RP2040 main SRAM and scratch stacks" >&2
	exit 2
fi
machine=$(size machine "$temporary/layout.nm")
cpu=$(size cpuMemory "$temporary/firmware.nm")
trace=$(size '(anonymous namespace)::trace' "$temporary/firmware.nm")
headroom=$((heap_limit - end))

printf 'RP2040 ARM ABI memory budget (bytes)\n'
printf 'main SRAM static span: %d\nmain SRAM unallocated span: %d\n' \
	"$((end - 0x20000000))" "$headroom"
printf 'reserved core stacks: %d + %d (scratch SRAM, outside main span)\n' \
	"$((stack0_top - stack0_bottom))" "$((stack1_top - stack1_bottom))"
printf 'machine: %d\n' "$machine"
for field in diagnostics debugger frame_buffer lcd_accum ram_vram_bios; do
	printf '%s: %s\n' "$field" "$(size "$field" "$temporary/layout.nm")"
done
printf 'existing flat CPU buffer: %d\nexisting trace: %d\nexisting display buffer: %s\n' \
	"$cpu" "$trace" "$(size graphicsMemory "$temporary/firmware.nm")"
printf 'add machine + 32 KiB ROM to current build, nominal balance: %d\n' \
	"$((headroom - machine - 32768))"
printf 'replace flat CPU buffer and trace with machine + 32 KiB ROM, nominal balance: %d\n' \
	"$((headroom + cpu + trace - machine - 32768))"
printf 'These are link-time bounds, not free heap measurements or a safe runtime budget.\n'
