/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Diagnostic-only post-return consumer audit for the $F01E tile stream service. */
#include "gamate/gamate.h"
#include "gamatebiosinput.h"

#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { ENTRY = 0xF01E, BOOT_LIMIT = 20000000, CALL_LIMIT = 3000000 };

enum FieldKind { FIELD_A, FIELD_X, FIELD_Y, FIELD_P, FIELD_RAM };

struct Field {
	const char* name;
	enum FieldKind kind;
	uint16_t value;
};

static const struct Field fields[] = {
	{ "A", FIELD_A, 0xFF }, { "X", FIELD_X, 0xFF }, { "Y", FIELD_Y, 0xFF },
	{ "N", FIELD_P, 0x80 }, { "V", FIELD_P, 0x40 }, { "D", FIELD_P, 0x08 },
	{ "I", FIELD_P, 0x04 }, { "Z", FIELD_P, 0x02 }, { "C", FIELD_P, 0x01 },
	{ "$000", FIELD_RAM, 0x000 }, { "$001", FIELD_RAM, 0x001 },
	{ "$002", FIELD_RAM, 0x002 }, { "$003", FIELD_RAM, 0x003 },
	{ "$018", FIELD_RAM, 0x018 }, { "$019", FIELD_RAM, 0x019 },
	{ "$01A", FIELD_RAM, 0x01A }, { "$01B", FIELD_RAM, 0x01B },
};

struct Counts {
	unsigned effects, traces, writes;
};

static uint8_t* readFile(const char* path, size_t* size) {
	FILE* file = fopen(path, "rb");
	if (!file) return NULL;
	if (fseek(file, 0, SEEK_END)) {
		fclose(file);
		return NULL;
	}
	long length = ftell(file);
	if (length < 0 || fseek(file, 0, SEEK_SET)) {
		fclose(file);
		return NULL;
	}
	*size = (size_t) length;
	uint8_t* bytes = malloc(*size ? *size : 1);
	if (!bytes || fread(bytes, 1, *size, file) != *size) {
		free(bytes);
		bytes = NULL;
	}
	fclose(file);
	return bytes;
}

static bool boot(struct Gamate* g) {
	for (unsigned instruction = 0; instruction < BOOT_LIMIT; instruction++) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		if (g->protectionPassed && g->cpu.pc == 0x6020) return true;
	}
	return false;
}

static bool runCall(struct Gamate* g) {
	uint8_t entryS = g->cpu.s;
	uint8_t returnS = (uint8_t) (entryS + 2);
	uint16_t ret = (uint16_t) (1 + g->ram[0x100 | (uint8_t) (entryS + 1)] +
		((unsigned) g->ram[0x100 | (uint8_t) (entryS + 2)] << 8));
	uint64_t start = g->masterClocks;
	while (g->masterClocks - start < CALL_LIMIT) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		if (g->cpu.pc == ret && g->cpu.s == returnS) return true;
	}
	return false;
}

static bool runFrames(struct Gamate* g, unsigned firstFrame, unsigned frames,
		const char* schedule, bool stopAtEntry) {
	for (unsigned offset = 0; offset < frames; offset++) {
		g->buttons = gamateBiosButtonsForFrame(firstFrame + offset, schedule);
		g->frameDone = false;
		while (!g->frameDone) {
			if (stopAtEntry && g->cpu.pc == ENTRY) return true;
			if (g->cpu.stopped) return false;
			unsigned cycles = gamateCpuStep(g);
			gamateRunClocks(g, cycles * 2);
		}
	}
	return true;
}

static void mutate(struct Gamate* g, const struct Field* field) {
	switch (field->kind) {
	case FIELD_A: g->cpu.a ^= 0xFF; break;
	case FIELD_X: g->cpu.x ^= 0xFF; break;
	case FIELD_Y: g->cpu.y ^= 0xFF; break;
	case FIELD_P: g->cpu.p ^= (uint8_t) field->value; break;
	case FIELD_RAM: g->ram[field->value] ^= 0xFF; break;
	}
}

static void normalize(struct Gamate* candidate, const struct Gamate* baseline,
		const struct Field* field) {
	switch (field->kind) {
	case FIELD_A: candidate->cpu.a = baseline->cpu.a; break;
	case FIELD_X: candidate->cpu.x = baseline->cpu.x; break;
	case FIELD_Y: candidate->cpu.y = baseline->cpu.y; break;
	case FIELD_P:
		candidate->cpu.p = (uint8_t) ((candidate->cpu.p & ~field->value) |
			(baseline->cpu.p & field->value));
		break;
	case FIELD_RAM: candidate->ram[field->value] = baseline->ram[field->value]; break;
	}
}

static bool statesEqual(const struct Gamate* baseline, struct Gamate* candidate,
		const struct Field* field, uint8_t* first, uint8_t* second, size_t size) {
	normalize(candidate, baseline, field);
	return gamateSaveState(baseline, first, size) && gamateSaveState(candidate, second, size) &&
		!memcmp(first, second, size);
}

static bool bitSet(const uint8_t* map, unsigned address) {
	return (map[address >> 3] & ((uint8_t) 1 << (address & 7))) != 0;
}

static int audit(struct Gamate* g, unsigned frames, unsigned sampleLimit, unsigned horizon) {
	struct Counts counts[sizeof(fields) / sizeof(fields[0])] = { 0 };
	const char* schedule = getenv("GAMATEBIOSCALLS_PRESS");
	size_t stateSize = gamateStateSize(g);
	uint8_t* first = malloc(stateSize);
	uint8_t* second = malloc(stateSize);
	if (!first || !second) {
		free(first);
		free(second);
		return 2;
	}
	unsigned calls = 0, traced = 0, sampled = 0, failures = 0;
	for (unsigned frame = 1; frame <= frames; frame++) {
		g->buttons = gamateBiosButtonsForFrame(frame, schedule);
		g->frameDone = false;
		while (!g->frameDone) {
			unsigned cycles = gamateCpuStep(g);
			gamateRunClocks(g, cycles * 2);
			if (g->cpu.pc != ENTRY) continue;
			calls++;
			gamateResetRamDiagnostics(g);
			if (!runCall(g)) {
				failures++;
				break;
			}
			for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++) {
				if (fields[i].kind == FIELD_RAM && bitSet(g->diagnostics.ramWritten, fields[i].value))
					counts[i].writes++;
			}
			struct Gamate trace = *g;
			gamateResetRamDiagnostics(&trace);
			if (!runFrames(&trace, frame + 1, horizon, schedule, true)) failures++;
			traced++;
			for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++) {
				if (fields[i].kind == FIELD_RAM &&
						bitSet(trace.diagnostics.ramReadBeforeWriteMap[0], fields[i].value))
					counts[i].traces++;
			}
			if (sampled >= sampleLimit) continue;
			sampled++;

			struct Gamate baseline = *g;
			if (!runFrames(&baseline, frame + 1, horizon, schedule, false)) {
				failures++;
				continue;
			}
			for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++) {
				struct Gamate candidate = *g;
				mutate(&candidate, &fields[i]);
				if (!runFrames(&candidate, frame + 1, horizon, schedule, false)) {
					failures++;
					continue;
				}
				if (!statesEqual(&baseline, &candidate, &fields[i], first, second, stateSize))
					counts[i].effects++;
			}
		}
	}
	printf("calls=%u traced=%u sampled=%u horizon=%u failures=%u\n",
		calls, traced, sampled, horizon, failures);
	for (size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); i++)
		printf("field=%s writes=%u cartridge_read_before_write=%u perturbation_effect=%u\n",
			fields[i].name, counts[i].writes, counts[i].traces, counts[i].effects);
	free(first);
	free(second);
	return failures != 0;
}

static bool parseUnsigned(const char* text, unsigned* value) {
	char* end;
	errno = 0;
	unsigned long parsed = strtoul(text, &end, 0);
	if (errno || end == text || *end || !parsed || parsed > UINT32_MAX) return false;
	*value = (unsigned) parsed;
	return true;
}

int main(int argc, char** argv) {
	if (argc < 3 || argc > 6) {
		fprintf(stderr, "usage: %s bios cartridge [frames [sample-limit [horizon]]]\n", argv[0]);
		return 2;
	}
	unsigned frames = 1000, sampleLimit = 24, horizon = 60;
	if ((argc > 3 && !parseUnsigned(argv[3], &frames)) ||
			(argc > 4 && !parseUnsigned(argv[4], &sampleLimit)) ||
			(argc > 5 && !parseUnsigned(argv[5], &horizon))) {
		fprintf(stderr, "numeric arguments must be positive integers\n");
		return 2;
	}
	size_t biosSize, romSize;
	uint8_t* bios = readFile(argv[1], &biosSize);
	uint8_t* rom = readFile(argv[2], &romSize);
	struct Gamate* g = malloc(sizeof(*g));
	if (!bios || !rom || !g) {
		fprintf(stderr, "could not read inputs or allocate machine\n");
		free(bios);
		free(rom);
		free(g);
		return 2;
	}
	gamateInit(g);
	if (!gamateLoad(g, rom, romSize, bios, biosSize) || !boot(g)) {
		fprintf(stderr, "could not reach cartridge entry\n");
		gamateFree(g);
		free(bios);
		free(rom);
		free(g);
		return 1;
	}
	free(bios);
	free(rom);
	int result = audit(g, frames, sampleLimit, horizon);
	gamateFree(g);
	free(g);
	return result;
}
