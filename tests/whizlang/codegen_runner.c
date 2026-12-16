/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later
 * Runs generated synthetic code until its F012 call or top-level return. */
#include "core/gamate.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char** argv) {
	if (argc != 3) return 2;
	FILE* input = fopen(argv[1], "rb");
	if (!input) return 2;
	uint8_t rom[0x4000], bios[GAMATE_BIOS_SIZE] = {0};
	size_t size = fread(rom, 1, sizeof(rom), input);
	fclose(input);
	if (size != sizeof(rom)) return 2;
	bios[0x09] = 0x60; /* Synthetic F009 stub: RTS. */
	bios[0x12] = 0x60; /* Synthetic F012 stub: RTS. */
	struct Gamate machine;
	gamateInit(&machine);
	if (!gamateLoad(&machine, rom, size, bios, sizeof(bios))) return 2;
	machine.protectionPassed = true;
	machine.cpu.pc = 0x6000;
	machine.cpu.s = 0xFD;
	machine.ram[0x1FE] = 0xFE;
	machine.ram[0x1FF] = 0x5F;
	unsigned calls = 0;
	for (unsigned steps = 0; steps < 10000 && machine.cpu.pc != 0x5FFF; ++steps) {
		if (machine.cpu.pc == 0xF009) {
			printf("wait counter=%u\n", machine.ram[0x0B]);
			machine.ram[0x0B] = 0; /* Model the wait's returned counter state. */
		}
		if (machine.cpu.pc == 0xF012) {
			uint16_t pointer = (uint16_t) (machine.ram[0] | machine.ram[1] << 8);
			unsigned length = gamatePeek(&machine, pointer);
			printf("call x=%u y=%u length=%u data=", machine.cpu.x, machine.cpu.y, length);
			for (unsigned i = 0; i < length && i < 255; ++i)
				printf("%02X", gamatePeek(&machine, (uint16_t) (pointer + 1 + i)));
			putchar('\n');
			calls++;
		}
		gamateCpuStep(&machine);
	}
	int completed = machine.cpu.pc == 0x5FFF;
	gamateFree(&machine);
	return completed && calls == (unsigned) strtoul(argv[2], NULL, 10) ? 0 : 1;
}
