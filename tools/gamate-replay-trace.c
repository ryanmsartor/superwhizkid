/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later
 * Replay standalone input and report selected CPU and RAM events. */
#include "core/gamate.h"
#include "shared/palette.h"

#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { HISTORY_SIZE = 4096 };
struct Input { uint64_t cycle; uint8_t buttons; };
struct Access {
	uint64_t cycle;
	uint16_t pc, address;
	uint8_t previous, value;
	bool write, dummy;
};
struct History { struct Access entries[HISTORY_SIZE]; size_t next, count; uint64_t dropped; };

static void watch(void* context, const struct Gamate* g, bool write, bool dummy,
		uint16_t address, uint8_t previous, uint8_t value) {
	/* Reads by RAM-resident code could be instruction bytes rather than data. */
	if (!write && g->diagnostics.diagnosticInstructionPc < 0x2000) return;
	struct History* h = context;
	h->entries[h->next] = (struct Access) { g->cpu.cycles,
		g->diagnostics.diagnosticInstructionPc, (uint16_t)(address & 0x3ff),
		previous, value, write, dummy };
	h->next = (h->next + 1) % HISTORY_SIZE;
	if (h->count < HISTORY_SIZE) h->count++;
	else h->dropped++;
}

static uint8_t* readFile(const char* path, size_t* size) {
	FILE* f = fopen(path, "rb");
	if (!f) return NULL;
	if (fseek(f, 0, SEEK_END)) { fclose(f); return NULL; }
	long length = ftell(f);
	if (length <= 0 || fseek(f, 0, SEEK_SET)) { fclose(f); return NULL; }
	uint8_t* bytes = malloc((size_t)length);
	if (!bytes || fread(bytes, 1, (size_t)length, f) != (size_t)length) {
		free(bytes); fclose(f); return NULL;
	}
	fclose(f); *size = (size_t)length; return bytes;
}

static bool hexAddress(const char* text, unsigned limit, unsigned* value) {
	char* end;
	if (*text == '$') text++;
	if (!*text || *text == '-') return false;
	unsigned long parsed = strtoul(text, &end, 16);
	if (*end || parsed > limit) return false;
	*value = (unsigned)parsed; return true;
}

int main(int argc, char** argv) {
	if (argc < 4) {
		fprintf(stderr, "Usage: %s ROM BIOS INPUT [--pc HEX] [--changed-axy] [--watch HEX]... [--watch-all]\n", argv[0]);
		return 2;
	}
	bool hasPc = false, watchAll = false, changedAxy = false, anyWatch = false;
	unsigned pc = 0;
	bool watched[0x400] = { false };
	for (int i = 4; i < argc; i++) {
		unsigned address;
		if (!strcmp(argv[i], "--pc") && i + 1 < argc && !hasPc && hexAddress(argv[++i], 0xffff, &pc)) hasPc = true;
		else if (!strcmp(argv[i], "--watch") && i + 1 < argc && hexAddress(argv[++i], 0x3ff, &address) && (address < 0x100 || address >= 0x200)) { watched[address] = true; anyWatch = true; }
		else if (!strcmp(argv[i], "--watch-all")) { watchAll = true; anyWatch = true; }
		else if (!strcmp(argv[i], "--changed-axy")) changedAxy = true;
		else { fprintf(stderr, "Invalid option or RAM address (stack page is excluded).\n"); return 2; }
	}
	if ((anyWatch || changedAxy) && !hasPc) {
		fprintf(stderr, "RAM watches and --changed-axy require --pc.\n"); return 2;
	}
	size_t romSize = 0, biosSize = 0;
	uint8_t* rom = readFile(argv[1], &romSize);
	uint8_t* bios = readFile(argv[2], &biosSize);
	FILE* f = fopen(argv[3], "r");
	if (!rom || !bios || !f || biosSize != GAMATE_BIOS_SIZE) {
		fprintf(stderr, "Could not load ROM, BIOS, or recording.\n");
		free(rom); free(bios); if (f) fclose(f); return 1;
	}
	char line[256], extra;
	size_t expectedSize;
	unsigned romCrc, biosCrc;
	if (!fgets(line, sizeof(line), f) || sscanf(line, "SWK_INPUT 1 %zu %x %x %c", &expectedSize, &romCrc, &biosCrc, &extra) != 3 ||
		romSize != expectedSize || swkCartridgeCrc32(rom, romSize) != romCrc || swkCartridgeCrc32(bios, biosSize) != biosCrc) {
		fprintf(stderr, "Recording header or content fingerprints do not match.\n");
		free(rom); free(bios); fclose(f); return 1;
	}
	struct Input* inputs = NULL;
	size_t count = 0, capacity = 0;
	uint64_t endCycle = 0;
	bool ended = false, valid = true;
	while (fgets(line, sizeof(line), f)) {
		unsigned long long cycle;
		unsigned buttons;
		if (sscanf(line, "I %llu %x %c", &cycle, &buttons, &extra) == 2 && !ended && buttons <= 255 &&
			(!count || cycle > inputs[count - 1].cycle)) {
			if (count == capacity) {
				size_t next = capacity ? capacity * 2 : 64;
				struct Input* grown = realloc(inputs, next * sizeof(*inputs));
				if (!grown) { valid = false; break; }
				inputs = grown; capacity = next;
			}
			inputs[count++] = (struct Input){ (uint64_t)cycle, (uint8_t)buttons };
		} else if (sscanf(line, "END %llu %c", &cycle, &extra) == 1 && !ended && count && cycle > inputs[count - 1].cycle) {
			endCycle = (uint64_t)cycle; ended = true;
		} else { valid = false; break; }
	}
	if (ferror(f)) valid = false;
	fclose(f);
	if (!valid || !ended) {
		fprintf(stderr, "Recording is incomplete, malformed, or was aborted.\n");
		free(inputs); free(rom); free(bios); return 1;
	}
	struct Gamate g;
	gamateInit(&g);
	bool loaded = gamateLoad(&g, rom, romSize, bios, biosSize);
	free(rom); free(bios);
	if (!loaded) { fprintf(stderr, "Could not initialize the machine.\n"); free(inputs); return 1; }
	if (inputs[0].cycle != g.cpu.cycles) {
		fprintf(stderr, "Recording does not begin at the reset instruction boundary.\n");
		gamateFree(&g); free(inputs); return 1;
	}
	struct History history = { 0 };
	for (unsigned address = 0; address < 0x2000; address++) {
		unsigned physical = address & 0x3ff;
		if ((physical < 0x100 || physical >= 0x200) && (watchAll || watched[physical]))
			gamateSetWatchpoint(&g, (uint16_t)address, GAMATE_WATCHPOINT_ACCESS, watch, &history);
	}
	size_t current = 0;
	bool seenPc = false;
	uint8_t previousA = 0, previousX = 0, previousY = 0;
	while (g.cpu.cycles < endCycle) {
		if (current < count && g.cpu.cycles > inputs[current].cycle) { valid = false; break; }
		if (current < count && g.cpu.cycles == inputs[current].cycle) {
			g.buttons = inputs[current].buttons;
			printf("INPUT %" PRIu64 " %02X\n", g.cpu.cycles, g.buttons);
			current++;
		}
		bool interrupted = g.nmi || (g.irq && !g.cpu.irqMask);
		if (hasPc && !interrupted && !g.cpu.stopped && g.cpu.pc == pc && (!changedAxy || !seenPc ||
			g.cpu.a != previousA || g.cpu.x != previousX || g.cpu.y != previousY)) {
			seenPc = true; previousA = g.cpu.a; previousX = g.cpu.x; previousY = g.cpu.y;
			printf("PC %" PRIu64 " %04X A=%02X X=%02X Y=%02X P=%02X S=%02X IRQ=%u NMI=%u\n",
				g.cpu.cycles, g.cpu.pc, g.cpu.a, g.cpu.x, g.cpu.y, g.cpu.p, g.cpu.s, g.irq, g.nmi);
			if (history.dropped) printf("RAM_HISTORY_DROPPED %" PRIu64 "\n", history.dropped);
			size_t start = (history.next + HISTORY_SIZE - history.count) % HISTORY_SIZE;
			for (size_t i = 0; i < history.count; i++) {
				const struct Access* e = &history.entries[(start + i) % HISTORY_SIZE];
				printf("RAM %" PRIu64 " PC=%04X %c %03X %02X %02X dummy=%u\n", e->cycle,
					e->pc, e->write ? 'W' : 'R', e->address, e->previous, e->value, e->dummy);
			}
			history.count = 0; history.dropped = 0;
		}
		uint64_t previousCycle = g.cpu.cycles;
		gamateStep(&g);
		if (g.cpu.cycles <= previousCycle) { valid = false; break; }
	}
	if (g.cpu.cycles != endCycle || current != count) valid = false;
	if (valid) printf("END %" PRIu64 "\n", g.cpu.cycles);
	else fprintf(stderr, "Replay diverged from a recorded instruction boundary.\n");
	gamateFree(&g); free(inputs); return valid ? 0 : 1;
}
