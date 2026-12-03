/* Copyright (c) 2026 superwhizkid contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#define main prototype_main
#include "gamatebiosprototypetest.c"
#undef main

#include <errno.h>

struct ObjectPhase {
	uint64_t start, romTicks[128], ramTicks[256], lcdTicks[8];
	uint64_t dataTicks[256];
	unsigned romCount, ramCount, lcdCount;
	unsigned dataCount;
	uint16_t romAddresses[128], ramAddresses[256];
	uint16_t dataAddresses[256];
	uint8_t dataPlanes[256], dataValues[256];
};

static void objectRomRead(void* context, const struct Gamate* g, uint16_t address, size_t offset) {
	struct ObjectPhase* phase = context;
	(void) offset;
	if (phase->romCount < 128) {
		phase->romTicks[phase->romCount] = g->masterClocks - phase->start;
		phase->romAddresses[phase->romCount] = address;
	}
	phase->romCount++;
}

static void objectLcdWrite(void* context, const struct Gamate* g, uint8_t reg, uint8_t value) {
	struct ObjectPhase* phase = context;
	if (reg == 1 && phase->lcdCount < 8) {
		phase->lcdTicks[phase->lcdCount] = g->masterClocks - phase->start;
		phase->lcdCount++;
	} else if (reg == 7 && phase->dataCount < 256) {
		unsigned i = phase->dataCount++;
		phase->dataTicks[i] = g->masterClocks - phase->start;
		phase->dataAddresses[i] = g->vramAddress;
		phase->dataPlanes[i] = g->vramPlane;
		phase->dataValues[i] = value;
	}
}

static void objectRamWrite(void* context, const struct Gamate* g, bool write, bool dummy,
		uint16_t address, uint8_t previous, uint8_t value) {
	struct ObjectPhase* phase = context;
	(void) dummy;
	(void) previous;
	(void) value;
	if (write && phase->ramCount < 256) {
		phase->ramAddresses[phase->ramCount] = address;
		phase->ramTicks[phase->ramCount] = g->masterClocks - phase->start;
		phase->ramCount++;
	}
}

static bool runObjectPhase(struct Gamate* base, unsigned shape, unsigned variant, uint8_t selector) {
	static const struct { bool large, wrap; } shapes[] = {
		{ true, false }, { true, true }, { false, false }, { false, true }
	};
	struct Gamate g = *base;
	unsigned record = shapes[shape].large ? (shapes[shape].wrap ? 6 : 0) :
		(shapes[shape].wrap ? 15 : 8);
	uint8_t object[8] = {
		shapes[shape].wrap ? 249 : 40, shapes[shape].wrap ? 255 : 104,
		selector, 0, 0, 0, 0, 0xFF
	};
	memset(g.ram + 0x21, 0xFF, 0x80);
	memcpy(g.ram + 0x21 + record * 8, object, sizeof(object));
	g.ram[6] = shapes[shape].wrap ? 0xF9 : 0;
	g.ram[7] = 0x70;
	g.ram[8] = shapes[shape].wrap ? 0x7F : 0;
	g.ram[9] = 0x78;
	g.ram[0x0B] = g.ram[0x0C] = g.ram[0x15] = 0;
	memset(g.ram + 0x0E, 0, 4);
	memset(g.vram, 0xA5, sizeof(g.vram));
	prepareCall(&g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
	struct ObjectPhase phase = { .start = g.masterClocks };
	gamateResetRomDiagnostics(&g);
	gamateSetRomDiagnosticWatch(&g, objectRomRead, &phase);
	gamateSetLcdDiagnosticWatch(&g, objectLcdWrite, &phase);
	for (unsigned address = 0x368; address < 0x3C8; address++)
		gamateSetWatchpoint(&g, (uint16_t) address, GAMATE_WATCHPOINT_WRITE,
			objectRamWrite, &phase);
	for (unsigned n = 0; n < 100000 && g.cpu.pc != RETURN; n++) step(&g);
	if (g.cpu.pc != RETURN) {
		fprintf(stderr, "F027 did not return for shape=%u variant=%u\n", shape, variant);
		return false;
	}
	printf("shape=%u variant=%u duration=%llu rom=%u ram=%u lcd=%u\n", shape, variant,
		(unsigned long long) (g.masterClocks - phase.start), phase.romCount,
		phase.ramCount, phase.lcdCount);
	for (unsigned i = 0; i < phase.lcdCount; i++)
		printf("shape=%u variant=%u lcd=%u tick=%llu\n", shape, variant, i,
			(unsigned long long) phase.lcdTicks[i]);
	for (unsigned i = 0; i < phase.dataCount; i++)
		printf("shape=%u variant=%u data=%u tick=%llu address=%04X plane=%u value=%02X\n",
			shape, variant, i, (unsigned long long) phase.dataTicks[i],
			phase.dataAddresses[i], phase.dataPlanes[i], phase.dataValues[i]);
	for (unsigned i = 0; i < phase.romCount && i < 128; i++)
		printf("shape=%u variant=%u rom=%u address=%04X tick=%llu\n", shape, variant, i,
			phase.romAddresses[i], (unsigned long long) phase.romTicks[i]);
	for (unsigned i = 0; i < phase.ramCount && i < 256; i++)
		printf("shape=%u variant=%u ram=%03X tick=%llu\n", shape, variant,
			phase.ramAddresses[i], (unsigned long long) phase.ramTicks[i]);
	return true;
}

int main(int argc, char** argv) {
	if (argc != 3 && argc != 4) {
		fprintf(stderr, "usage: %s reference-bios candidate-bios [selector]\n", argv[0]);
		return 2;
	}
	uint8_t selector = 0x80;
	if (argc == 4) {
		char* end;
		errno = 0;
		unsigned long value = strtoul(argv[3], &end, 0);
		if (errno || end == argv[3] || *end || value > UINT8_MAX) {
			fprintf(stderr, "selector must be a byte (for example, 0x80)\n");
			return 2;
		}
		selector = (uint8_t) value;
	}
	uint8_t rom[0x4000], bios[GAMATE_BIOS_SIZE];
	struct Gamate base;
	makeCartridge(rom, sizeof(rom));
	for (unsigned variant = 0; variant < 2; variant++) {
		gamateInit(&base);
		FILE* file = fopen(argv[variant + 1], "rb");
		if (!file || fread(bios, 1, sizeof(bios), file) != sizeof(bios)) {
			fprintf(stderr, "could not read a complete BIOS image from %s\n", argv[variant + 1]);
			if (file) fclose(file);
			return 2;
		}
		fclose(file);
		if (!gamateLoad(&base, rom, sizeof(rom), bios, sizeof(bios))) {
			fprintf(stderr, "could not reach cartridge entry for variant=%u\n", variant);
			gamateFree(&base);
			return 1;
		}
		runUntil(&base, ENTRY, BOOT_LIMIT);
		if (base.cpu.pc != ENTRY) {
			fprintf(stderr, "could not reach cartridge entry for variant=%u\n", variant);
			gamateFree(&base);
			return 1;
		}
		for (unsigned shape = 0; shape < 4; shape++) {
			if (!runObjectPhase(&base, shape, variant, selector)) {
				gamateFree(&base);
				return 1;
			}
		}
		gamateFree(&base);
	}
	return 0;
}
