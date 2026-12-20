/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Run synthetic WhizLang code with the independently authored BIOS. */
#include "core/gamate.h"

#include <stdio.h>
#include <stdint.h>
#include <string.h>

static int readExact(const char* path, uint8_t* data, size_t size) {
	FILE* input = fopen(path, "rb");
	if (!input) return 0;
	int ok = fread(data, 1, size, input) == size && fgetc(input) == EOF;
	fclose(input);
	return ok;
}

int main(int argc, char** argv) {
	uint8_t rom[0x4000], bios[GAMATE_BIOS_SIZE];
	if ((argc != 3 && argc != 4) || (argc == 4 && strcmp(argv[3], "background")) ||
			!readExact(argv[1], rom, sizeof(rom)) ||
			!readExact(argv[2], bios, sizeof(bios))) return 2;
	struct Gamate machine;
	gamateInit(&machine);
	if (!gamateLoad(&machine, rom, sizeof(rom), bios, sizeof(bios))) return 2;
	machine.protectionPassed = true;
	machine.cpu.pc = 0x6000;
	machine.cpu.s = 0xFD;
	machine.cpu.p = 0x24;
	machine.cpu.irqMask = true;
	machine.ram[0x1FE] = 0xFE;
	machine.ram[0x1FF] = 0x5F;
	for (unsigned steps = 0; steps < 200000 && machine.cpu.pc != 0x5FFF; steps++) {
		unsigned cycles = gamateCpuStep(&machine);
		gamateRunClocks(&machine, cycles * 2);
	}
	int completed = machine.cpu.pc == 0x5FFF;
	if (completed) {
		unsigned firstRow = argc == 4 ? 0 : 16;
		unsigned firstColumn = argc == 4 ? 0 : 2;
		unsigned columnCount = argc == 4 ? 2 : 5;
		for (unsigned row = firstRow; row < firstRow + 16; row++) {
			for (unsigned column = firstColumn; column < firstColumn + columnCount; column++) {
				unsigned offset = 2 * (row * 32 + column);
				printf("%02X%02X", machine.vram[offset], machine.vram[offset + 1]);
			}
			putchar('\n');
		}
	}
	gamateFree(&machine);
	return completed ? 0 : 1;
}
