/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Controlled authentic-BIOS value sweep for unknown $F027 record offsets. */
#define main f027_diagnostic_main
#include "gamatebiosf027.c"
#undef main

struct Signature {
	uint64_t clocks, lcdWrites, vramWrites;
	uint64_t vram, ram, frame, accumulator;
	uint16_t vramAddress;
	uint8_t a, x, y, s, p, vramPlane, incrementRow;
	uint8_t displayBlank, displayStopped, swapPlanes, window;
	uint8_t bank, firstBank, echo;
};

static uint64_t hashBytes(uint64_t hash, const void* buffer, size_t size) {
	const uint8_t* bytes = buffer;
	for (size_t i = 0; i < size; i++) hash = (hash ^ bytes[i]) * UINT64_C(1099511628211);
	return hash;
}

static bool sameSignature(const struct Signature* a, const struct Signature* b) {
	return a->clocks == b->clocks && a->lcdWrites == b->lcdWrites &&
		a->vramWrites == b->vramWrites && a->vram == b->vram && a->ram == b->ram &&
		a->frame == b->frame && a->accumulator == b->accumulator &&
		a->vramAddress == b->vramAddress && a->a == b->a && a->x == b->x &&
		a->y == b->y && a->s == b->s && a->p == b->p &&
		a->vramPlane == b->vramPlane && a->incrementRow == b->incrementRow &&
		a->displayBlank == b->displayBlank && a->displayStopped == b->displayStopped &&
		a->swapPlanes == b->swapPlanes && a->window == b->window &&
		a->bank == b->bank && a->firstBank == b->firstBank && a->echo == b->echo;
}

static bool runCase(struct Gamate* g, const struct Gamate* base, unsigned record,
		unsigned mode, unsigned offset, unsigned value, struct Signature* signature,
		bool* readField) {
	*g = *base;
	memset(g->ram + 0x21, 0xFF, 0x80);
	for (unsigned i = 0; i < 0x100; i++) g->ram[0x200 + i] = pattern(7, i);
	memset(g->vram, 0, sizeof(g->vram));
	memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
	memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
	g->ram[6] = 0x00; g->ram[7] = 0x02;
	g->ram[8] = 0x80; g->ram[9] = 0x02;
	g->ram[0x15] = 0;
	g->scrollX = g->scrollY = 0;
	g->vramAddress = 0;
	g->vramPlane = g->incrementRow = false;
	g->displayBlank = g->displayStopped = g->swapPlanes = g->window = false;
	unsigned address = 0x21 + 8 * record;
	uint8_t* fields = g->ram + address;
	fields[0] = 0x30; fields[1] = 0x40;
	fields[2] = mode == 1 ? 0xFF : 0x04;
	fields[3] = 0; fields[4] = 0;
	fields[5] = 0x50; fields[6] = 0x60;
	fields[7] = mode == 0 ? 0xFF : 0;
	fields[offset] = (uint8_t) value;
	uint64_t start = g->masterClocks;
	g->ram[0x1FF] = 0x60;
	g->ram[0x1FE] = 0x1F;
	g->cpu.pc = 0xF027;
	g->cpu.s = 0xFD;
	g->cpu.a = g->cpu.x = g->cpu.y = 0;
	g->cpu.p = 0x24;
	g->cpu.irqMask = true;
	g->irq = g->nmi = false;
	gamateResetRamDiagnostics(g);
	gamateResetVramDiagnostics(g);
	bool returned = false;
	while (g->masterClocks - start < 200000) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		g->irq = false;
		if (g->cpu.pc == 0x6020 && g->cpu.s == 0xFF) {
			returned = true;
			break;
		}
	}
	if (!returned) return false;
	memset(signature, 0, sizeof(*signature));
	signature->clocks = g->masterClocks - start;
	signature->lcdWrites = g->diagnostics.lcdWrites;
	signature->vramWrites = g->diagnostics.vramTrackedWrites;
	signature->vram = hashBytes(UINT64_C(1469598103934665603), g->vram, sizeof(g->vram));
	signature->frame = hashBytes(UINT64_C(1469598103934665603), g->frameBuffer, sizeof(g->frameBuffer));
	signature->accumulator = hashBytes(UINT64_C(1469598103934665603), g->lcdAccum, sizeof(g->lcdAccum));
	signature->ram = UINT64_C(1469598103934665603);
	for (unsigned i = 0; i < sizeof(g->ram); i++)
		if (i != address + offset)
			signature->ram = hashBytes(signature->ram, g->ram + i, 1);
	signature->vramAddress = g->vramAddress;
	signature->a = g->cpu.a; signature->x = g->cpu.x; signature->y = g->cpu.y;
	signature->s = g->cpu.s; signature->p = g->cpu.p;
	signature->vramPlane = g->vramPlane; signature->incrementRow = g->incrementRow;
	signature->displayBlank = g->displayBlank; signature->displayStopped = g->displayStopped;
	signature->swapPlanes = g->swapPlanes; signature->window = g->window;
	signature->bank = g->bank; signature->firstBank = g->firstBank;
	signature->echo = record == 15 ? g->ram[0x300 + offset] == value : 0;
	unsigned index = address + offset;
	*readField = (g->diagnostics.ramReadBeforeWriteMap[1][index >> 3] &
		(1u << (index & 7))) != 0;
	return true;
}

static int sweep(struct Gamate* base, struct Gamate* g) {
	static const unsigned records[] = { 0, 7, 8, 15 };
	static const char* modes[] = { "object", "background", "combined" };
	for (size_t r = 0; r < sizeof(records) / sizeof(records[0]); r++) {
		for (unsigned mode = 0; mode < 3; mode++) {
			for (unsigned offset = 3; offset <= 4; offset++) {
				struct Signature signatures[256];
				bool reads[256];
				unsigned fieldMutations = 0;
				for (unsigned value = 0; value < 256; value++) {
					if (!runCase(g, base, records[r], mode, offset, value,
							&signatures[value], &reads[value])) {
						fprintf(stderr, "timeout at record=%u mode=%s offset=+%u value=$%02X\n",
							records[r], modes[mode], offset, value);
						return 1;
					}
					fieldMutations += g->ram[0x21 + 8 * records[r] + offset] != value;
				}
				unsigned distinct = 0, changed = 0, readCount = 0;
				unsigned vramDistinct = 0, ramDistinct = 0, frameDistinct = 0, echoCount = 0;
				uint64_t minimum = UINT64_MAX, maximum = 0;
				for (unsigned value = 0; value < 256; value++) {
					bool seen = false;
					for (unsigned prior = 0; prior < value; prior++)
						if (sameSignature(&signatures[value], &signatures[prior])) {
							seen = true;
							break;
						}
					distinct += !seen;
					changed += !sameSignature(&signatures[value], &signatures[0]);
					vramDistinct += value == 0 || signatures[value].vram != signatures[0].vram;
					ramDistinct += value == 0 || signatures[value].ram != signatures[0].ram;
					frameDistinct += value == 0 || signatures[value].frame != signatures[0].frame;
					echoCount += signatures[value].echo;
					readCount += reads[value];
					if (signatures[value].clocks < minimum) minimum = signatures[value].clocks;
					if (signatures[value].clocks > maximum) maximum = signatures[value].clocks;
				}
				printf("record=%u mode=%s offset=+%u values_read_before_write=%u/256 "
					"distinct_total_outputs=%u outputs_changed_from_zero=%u input_field_mutations=%u "
					"clocks=%llu..%llu",
					records[r], modes[mode], offset, readCount, distinct, changed, fieldMutations,
					(unsigned long long) minimum, (unsigned long long) maximum);
				printf(" vram_variants=%u ram_variants=%u frame_variants=%u",
					vramDistinct, ramDistinct, frameDistinct);
				if (records[r] == 15) printf(" echo_values=%u/256", echoCount);
				putchar('\n');
			}
		}
	}
	return 0;
}

int main(int argc, char** argv) {
	if (argc != 3) {
		fprintf(stderr, "usage: %s BIOS ROM\n", argv[0]);
		return 2;
	}
	size_t biosSize, romSize;
	uint8_t* bios = readFile(argv[1], &biosSize);
	uint8_t* rom = readFile(argv[2], &romSize);
	struct Gamate* base = malloc(sizeof(*base));
	struct Gamate* g = malloc(sizeof(*g));
	if (!bios || !rom || !base || !g) {
		fprintf(stderr, "could not read inputs or allocate emulator state\n");
		free(bios); free(rom); free(base); free(g);
		return 2;
	}
	gamateInit(base);
	bool loaded = gamateLoad(base, rom, romSize, bios, biosSize);
	free(bios); free(rom);
	if (!loaded || !boot(base)) {
		fprintf(stderr, "could not reach cartridge entry\n");
		gamateFree(base); free(base); free(g);
		return 1;
	}
	int result = sweep(base, g);
	gamateFree(base); free(base); free(g);
	return result;
}
