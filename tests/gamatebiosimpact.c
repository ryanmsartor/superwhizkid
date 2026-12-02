/* Copyright (c) 2026 superwhizkid contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#define main f027_diagnostic_main
#include "gamatebiosf027.c"
#undef main

#ifndef GAMATE_BIOS_IMPACT_ENTRY
#define GAMATE_BIOS_IMPACT_ENTRY 0xF027
#endif

enum { CAPACITY = 8192, FRAME_CAPACITY = 16 };

struct Effects {
	uint8_t reg[CAPACITY], value[CAPACITY], accum[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint64_t tick[CAPACITY], start, clocks, irqs;
	uint32_t frames[FRAME_CAPACITY];
	unsigned events, count;
};

static void impactLcdWrite(void* context, const struct Gamate* g, uint8_t reg, uint8_t value) {
	struct Effects* effects = context;
	if (effects->events < CAPACITY) {
		effects->reg[effects->events] = reg;
		effects->value[effects->events] = value;
		effects->tick[effects->events] = g->masterClocks - effects->start;
	}
	effects->events++;
}

static uint32_t frameHash(const struct Gamate* g) {
	const uint8_t* bytes = (const uint8_t*) g->frameBuffer;
	uint32_t hash = 2166136261u;
	for (size_t i = 0; i < sizeof(g->frameBuffer); i++)
		hash = (hash ^ bytes[i]) * 16777619u;
	return hash;
}

static bool impactFrame(struct Effects* effects, struct Gamate* g) {
	if (!g->frameDone) return true;
	if (effects->count == FRAME_CAPACITY) return false;
	effects->frames[effects->count++] = frameHash(g);
	g->frameDone = false;
	return true;
}

static bool runImpact(struct Gamate* g, struct Effects* effects, bool mask) {
	memset(effects, 0, sizeof(*effects));
	effects->start = g->masterClocks;
	uint64_t irqs = g->diagnostics.irqsTaken;
	uint8_t s = g->cpu.s;
	uint16_t ret = (uint16_t) (1 + g->ram[0x100 | (uint8_t) (s + 1)] +
		((unsigned) g->ram[0x100 | (uint8_t) (s + 2)] << 8));
	if (mask) {
		g->cpu.p |= 4;
		g->cpu.irqMask = true;
		g->irq = false;
	}
	g->frameDone = false;
	gamateSetLcdDiagnosticWatch(g, impactLcdWrite, effects);
	bool returned = false;
	while (g->masterClocks - effects->start < 3000000) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		if (mask) g->irq = false;
		if (!impactFrame(effects, g)) return false;
		if (g->cpu.pc == ret && g->cpu.s == (uint8_t) (s + 2)) {
			returned = true;
			break;
		}
	}
	gamateSetLcdDiagnosticWatch(g, NULL, NULL);
	if (!returned || effects->events > CAPACITY) return false;
	effects->clocks = g->masterClocks - effects->start;
	effects->irqs = g->diagnostics.irqsTaken - irqs;
	memcpy(effects->accum, g->lcdAccum, sizeof(effects->accum));
	while (!g->frameDone) {
		gamateRunClocks(g, 2);
		if (g->masterClocks - effects->start >= 3100000) return false;
	}
	return impactFrame(effects, g);
}

int main(int argc, char** argv) {
	if (argc != 4) {
		fprintf(stderr, "usage: %s cartridge reference-bios candidate-bios\n", argv[0]);
		return 2;
	}
	size_t romSize, biosSize, candidateSize;
	uint8_t* rom = readFile(argv[1], &romSize);
	uint8_t* bios = readFile(argv[2], &biosSize);
	uint8_t* candidate = readFile(argv[3], &candidateSize);
	struct Gamate* base = malloc(sizeof(*base));
	struct Gamate* g = malloc(2 * sizeof(*g));
	struct Effects* effects = malloc(2 * sizeof(*effects));
	if (!rom || !bios || !candidate || !base || !g || !effects ||
			biosSize != GAMATE_BIOS_SIZE || candidateSize != biosSize) {
		fprintf(stderr, "could not read complete inputs or allocate comparison state\n");
		free(rom); free(bios); free(candidate); free(base); free(g); free(effects);
		return 2;
	}
	gamateInit(base);
	if (!gamateLoad(base, rom, romSize, bios, biosSize) || !boot(base)) {
		fprintf(stderr, "could not reach cartridge entry\n");
		gamateFree(base);
		free(rom); free(bios); free(candidate); free(base); free(g); free(effects);
		return 1;
	}
	free(rom);
	free(bios);
	unsigned calls = 0;
	const char* press = getenv("GAMATEBIOSCALLS_PRESS");
	for (unsigned frameIndex = 1; frameIndex <= 1000; frameIndex++) {
		base->buttons = gamateBiosButtonsForFrame(frameIndex, press);
		base->frameDone = false;
		while (!base->frameDone) {
			unsigned cycles = gamateCpuStep(base);
			gamateRunClocks(base, cycles * 2);
			if (base->cpu.pc != GAMATE_BIOS_IMPACT_ENTRY) continue;
			calls++;
			for (unsigned variant = 0; variant < 2; variant++) {
				bool mask = variant == 1;
				g[0] = g[1] = *base;
				memcpy(g[1].bios, candidate, biosSize);
				if (!runImpact(&g[0], &effects[0], mask) ||
						!runImpact(&g[1], &effects[1], mask)) {
					fprintf(stderr, "F%03X replay failed at call=%u frame=%u masked=%u\n",
						GAMATE_BIOS_IMPACT_ENTRY & 0xFFF, calls, frameIndex, mask);
					gamateFree(base);
					free(candidate); free(base); free(g); free(effects);
					return 1;
				}
				unsigned mismatch = 0, timestamps = 0;
				long long min = 0, max = 0;
				unsigned count = effects[0].events < effects[1].events ?
					effects[0].events : effects[1].events;
				for (unsigned i = 0; i < count; i++) {
					mismatch += effects[0].reg[i] != effects[1].reg[i] ||
						effects[0].value[i] != effects[1].value[i];
					long long delta = (long long) effects[1].tick[i] -
						(long long) effects[0].tick[i];
					if (!i || delta < min) min = delta;
					if (!i || delta > max) max = delta;
					timestamps += delta != 0;
				}
				printf("call=%u frame=%u masked=%u clocks=%llu/%llu irqs=%llu/%llu "
					"events=%u/%u value_diff=%u time_diff=%u min=%lld max=%lld "
					"frames=%u/%u frame_diff=%u accum_diff=%u vram_diff=%u state=0x%X\n",
					calls, frameIndex, mask, (unsigned long long) effects[0].clocks,
					(unsigned long long) effects[1].clocks,
					(unsigned long long) effects[0].irqs,
					(unsigned long long) effects[1].irqs, effects[0].events,
					effects[1].events, mismatch, timestamps, min, max,
					effects[0].count, effects[1].count,
					effects[0].count != effects[1].count ||
						memcmp(effects[0].frames, effects[1].frames,
							sizeof(effects[0].frames)) != 0,
					memcmp(effects[0].accum, effects[1].accum,
						sizeof(effects[0].accum)) != 0,
					memcmp(g[0].vram, g[1].vram, sizeof(g[0].vram)) != 0,
					callDifferences(&g[0], &g[1]));
			}
		}
	}
	printf("calls=%u\n", calls);
	gamateFree(base);
	free(candidate); free(base); free(g); free(effects);
	return 0;
}
