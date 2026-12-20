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
	int background = argc == 4 && !strcmp(argv[3], "background");
	int superwide = argc == 4 && !strcmp(argv[3], "superwide");
	int wide = argc == 4 && (!strcmp(argv[3], "wide") || !strcmp(argv[3], "wide_nmi") || !strcmp(argv[3], "wide_irq"));
	int injectNmi = argc == 4 && (!strcmp(argv[3], "nmi") || !strcmp(argv[3], "wide_nmi"));
	int injectIrq = argc == 4 && (!strcmp(argv[3], "irq") || !strcmp(argv[3], "wide_irq"));
	if ((argc != 3 && argc != 4) || (argc == 4 && !background && !wide && !superwide && !injectNmi && !injectIrq) ||
			!readExact(argv[1], rom, sizeof(rom)) ||
			!readExact(argv[2], bios, sizeof(bios))) return 2;
	if (injectNmi || injectIrq) {
		/* Purpose-written handler: preserve A/X/Y, disturb registers, then RTI. */
		static const uint8_t handler[] = { 0x48, 0x8A, 0x48, 0x98, 0x48,
			0xA9, 0xA5, 0xA2, 0x5A, 0xA0, 0x3C, 0x68, 0xA8, 0x68, 0xAA, 0x68, 0x40 };
		for (unsigned i = 0; i < sizeof(handler); i++)
			if (rom[0x3F00 + i] != 0 && rom[0x3F00 + i] != 0xFF) return 2;
		memcpy(rom + 0x3F00, handler, sizeof(handler));
		unsigned vector = injectNmi ? 0xFFA : 0xFFE;
		bios[vector] = 0x00;
		bios[vector + 1] = 0x9F;
	}
	struct Gamate machine;
	gamateInit(&machine);
	if (!gamateLoad(&machine, rom, sizeof(rom), bios, sizeof(bios))) return 2;
	machine.protectionPassed = true;
	machine.cpu.pc = 0x6000;
	machine.cpu.s = 0xFD;
	machine.cpu.p = injectIrq ? 0x20 : 0x24;
	machine.cpu.irqMask = !injectIrq;
	machine.ram[0x1FE] = 0xFE;
	machine.ram[0x1FF] = 0x5F;
	int injected = 0, inDeepCopy = 0;
	unsigned deepCopies = 0;
	for (unsigned steps = 0; steps < 200000 && machine.cpu.pc != 0x5FFF; steps++) {
		if (machine.cpu.s > 0xE0) inDeepCopy = 0;
		if (!injected && !inDeepCopy && (injectNmi || injectIrq) && machine.cpu.pc >= 0x6000 &&
				machine.cpu.pc < 0x9F00 && machine.cpu.s <= 0xD0 &&
				gamatePeek(&machine, machine.cpu.pc) == 0x48) {
			inDeepCopy = 1;
			if (++deepCopies == (wide ? 3u : 1u)) {
				if (injectNmi) machine.nmi = true;
				else machine.irq = true;
				injected = 1;
			}
		}
		unsigned cycles = gamateCpuStep(&machine);
		gamateRunClocks(&machine, cycles * 2);
		if (injectIrq) machine.irq = false;
	}
	int completed = machine.cpu.pc == 0x5FFF && (!(injectNmi || injectIrq) ||
		(injected && (injectNmi ? machine.diagnostics.nmisTaken : machine.diagnostics.irqsTaken) == 1));
	if (completed) {
		unsigned firstRow = background ? 0 : 16;
		unsigned firstColumn = background ? 0 : 2;
		unsigned columnCount = background ? 2 : superwide ? 10 : wide ? 6 : 5;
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
