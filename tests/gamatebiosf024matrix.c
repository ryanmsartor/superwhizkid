/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Black-box F024 comparison on a synthetic cartridge with small IRQ callbacks.
 * Only aggregate counts and synthetic CPU inputs are reported. */
#include "core/gamate.h"

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { ENTRY = 0xF024, RETURN = 0x6020, LIMIT = 100000 };

struct Result {
	bool returned;
	uint64_t clocks, irqs;
	uint8_t a, x, y, s, p;
	uint8_t ram[0x300];
};

static bool readBios(const char* path, uint8_t bios[GAMATE_BIOS_SIZE]) {
	FILE* file = fopen(path, "rb");
	if (!file) return false;
	bool ok = fread(bios, 1, GAMATE_BIOS_SIZE, file) == GAMATE_BIOS_SIZE && fgetc(file) == EOF;
	fclose(file);
	return ok;
}

static void runCase(struct Gamate* g, const struct Gamate* base, uint8_t flags,
		uint8_t returnStack, unsigned registers, unsigned pattern, unsigned deadline, unsigned callback,
		struct Result* result) {
	*g = *base;
	for (unsigned i = 0; i < sizeof(g->ram); i++) g->ram[i] = pattern ? (uint8_t) (i ^ 0x5A) : 0;
	/* Callback modes: disabled, RTS, increment the first record field, or increment $20. */
	g->rom[0x26] = callback >= 2 ? 0xE6 : 0x60;
	g->rom[0x27] = callback == 2 ? 0x23 : 0x20;
	g->rom[0x28] = 0x60;
	g->ram[0x0B] = 0;
	g->ram[0x0C] = callback != 0;
	memset(g->ram + 0x0E, 0, 4);
	g->ram[0x100 | (uint8_t) (returnStack - 1)] = (uint8_t) (RETURN - 1);
	g->ram[0x100 | returnStack] = (uint8_t) ((RETURN - 1) >> 8);
	g->cpu.pc = ENTRY;
	g->cpu.s = (uint8_t) (returnStack - 2);
	g->cpu.a = registers ? 0xA5 : 0;
	g->cpu.x = registers ? 0x5A : 0;
	g->cpu.y = registers ? 0xFF : 0;
	g->cpu.p = flags;
	g->cpu.irqMask = (flags & 4) != 0;
	g->cpu.stopped = false;
	g->irq = g->nmi = false;
	g->irqClocks = deadline ? 32768 - deadline : 0;
	uint64_t start = g->masterClocks, before = g->diagnostics.irqsTaken;
	memset(result, 0, sizeof(*result));
	for (unsigned step = 0; step < LIMIT; step++) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		if (g->cpu.pc == RETURN && g->cpu.s == returnStack) { result->returned = true; break; }
		if (g->cpu.stopped) break;
	}
	result->clocks = g->masterClocks - start;
	result->irqs = g->diagnostics.irqsTaken - before;
	result->a = g->cpu.a; result->x = g->cpu.x; result->y = g->cpu.y;
	result->s = g->cpu.s; result->p = g->cpu.p;
	memcpy(result->ram, g->ram, 0x100);
	memcpy(result->ram + 0x100, g->ram + 0x200, 0x200);
}

int main(int argc, char** argv) {
	if (argc != 3) { fprintf(stderr, "usage: %s UMC_BIOS SWK_BIOS\n", argv[0]); return 2; }
	uint8_t bios[2][GAMATE_BIOS_SIZE], rom[0x8000] = { 0 };
	if (!readBios(argv[1], bios[0]) || !readBios(argv[2], bios[1])) {
		fprintf(stderr, "could not read two 4 KiB BIOS files\n"); return 2;
	}
	bool sameBios = !memcmp(bios[0], bios[1], sizeof(bios[0]));
	bool selfMatches = true;
	/* The only cartridge code is a synthetic periodic callback at $6026. */
	rom[0x26] = 0x60;
	struct Gamate* base = calloc(2, sizeof(*base));
	struct Gamate* machine = calloc(2, sizeof(*machine));
	if (!base || !machine) { free(base); free(machine); return 2; }
	for (unsigned i = 0; i < 2; i++) {
		gamateInit(&base[i]);
		if (!gamateLoad(&base[i], rom, sizeof(rom), bios[i], sizeof(bios[i]))) {
			for (unsigned j = 0; j < 2; j++) gamateFree(&base[j]);
			free(base); free(machine); return 2;
		}
		base[i].protectionPassed = true;
	}
	static const uint8_t bits[] = { 1, 2, 4, 8, 0x40, 0x80 };
	static const uint8_t stacks[] = { 0, 0x7F, 0xFF };
	static const unsigned deadlines[] = { 0, 100, 400, 800 };
	static const char* callbacks[] = { "disabled", "rts", "record", "other_ram" };
	for (unsigned decimal = 0; decimal < 2; decimal++) {
		for (unsigned deadline = 0; deadline < sizeof(deadlines) / sizeof(deadlines[0]); deadline++) {
			for (unsigned callback = 0; callback < sizeof(callbacks) / sizeof(callbacks[0]); callback++) {
				unsigned total = 0, bothReturned = 0, umcTimeout = 0, swkTimeout = 0;
				unsigned ramMatches = 0, fieldMatches = 0, minDifferentFields = 33, maxDifferentFields = 0;
				unsigned registerMatches = 0, clockMatches = 0, irqMatches = 0;
				unsigned umcIrqCases = 0, swkIrqCases = 0;
				for (unsigned mask = 0; mask < 64; mask++) {
					uint8_t flags = 0x20;
					for (unsigned bit = 0; bit < 6; bit++) if (mask & (1u << bit)) flags |= bits[bit];
					if (!!(flags & 8) != !!decimal) continue;
					for (unsigned stack = 0; stack < sizeof(stacks); stack++)
						for (unsigned regs = 0; regs < 2; regs++)
							for (unsigned pattern = 0; pattern < 2; pattern++) {
								struct Result results[2];
								for (unsigned i = 0; i < 2; i++)
									runCase(&machine[i], &base[i], flags, stacks[stack], regs, pattern,
										deadlines[deadline], callback, &results[i]);
								total++;
								umcTimeout += !results[0].returned;
								swkTimeout += !results[1].returned;
								umcIrqCases += results[0].irqs != 0;
								swkIrqCases += results[1].irqs != 0;
								if (!results[0].returned || !results[1].returned) continue;
								bothReturned++;
								ramMatches += !memcmp(results[0].ram, results[1].ram, sizeof(results[0].ram));
								unsigned differentFields = 0;
								for (unsigned record = 0; record < 16; record++) {
									differentFields += results[0].ram[0x23 + 8 * record] != results[1].ram[0x23 + 8 * record];
									differentFields += results[0].ram[0x28 + 8 * record] != results[1].ram[0x28 + 8 * record];
								}
								fieldMatches += differentFields == 0;
								if (differentFields < minDifferentFields) minDifferentFields = differentFields;
								if (differentFields > maxDifferentFields) maxDifferentFields = differentFields;
								registerMatches += results[0].a == results[1].a && results[0].x == results[1].x &&
									results[0].y == results[1].y && results[0].s == results[1].s && results[0].p == results[1].p;
								clockMatches += results[0].clocks == results[1].clocks;
								irqMatches += results[0].irqs == results[1].irqs;
							}
				}
				printf("decimal=%u deadline=%u callback=%s cases=%u both_returned=%u timeouts_umc=%u timeouts_swk=%u "
					"ram_matches=%u record_matches=%u record_byte_differences=%u-%u "
					"registers_match=%u duration_matches=%u irq_count_matches=%u irq_cases_umc=%u irq_cases_swk=%u\n",
					decimal, deadlines[deadline], callbacks[callback], total, bothReturned, umcTimeout, swkTimeout, ramMatches,
					fieldMatches, bothReturned ? minDifferentFields : 0, maxDifferentFields,
					registerMatches, clockMatches, irqMatches, umcIrqCases, swkIrqCases);
				if (sameBios && (bothReturned != total || ramMatches != total || registerMatches != total ||
						clockMatches != total || irqMatches != total)) selfMatches = false;
			}
		}
	}
	for (unsigned i = 0; i < 2; i++) gamateFree(&base[i]);
	free(base); free(machine);
	return selfMatches ? 0 : 1;
}
