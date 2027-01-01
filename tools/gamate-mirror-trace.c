/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later
 * Observe CPU bus accesses to mirrored RAM during an unattended run. */
#include "core/gamate.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Entry { uint64_t count; unsigned frame; uint16_t pc, address; bool write, dummy; };
struct Trace {
	struct Entry entries[65536];
	uint32_t slots[131072]; /* Entry index plus one; zero denotes an empty slot. */
	size_t count;
	unsigned frame;
	uint64_t omitted;
};

static void watch(void* context, const struct Gamate* g, bool write, bool dummy,
		uint16_t address, uint8_t previous, uint8_t value) {
	(void)previous; (void)value;
	struct Trace* trace = context;
	uint16_t pc = g->diagnostics.diagnosticInstructionPc;
	uint32_t hash = ((uint32_t)pc * 65599u ^ (uint32_t)address * 257u ^
		(unsigned)write * 3u ^ (unsigned)dummy * 7u) & 131071u;
	while (trace->slots[hash]) {
		struct Entry* entry = &trace->entries[trace->slots[hash] - 1];
		if (entry->pc == pc && entry->address == address && entry->write == write && entry->dummy == dummy) {
			entry->count++;
			return;
		}
		hash = (hash + 1) & 131071u;
	}
	if (trace->count == sizeof(trace->entries) / sizeof(trace->entries[0])) {
		trace->omitted++;
		return;
	}
	trace->entries[trace->count] = (struct Entry){ 1, trace->frame, pc, address, write, dummy };
	trace->slots[hash] = (uint32_t)++trace->count;
}

static uint8_t* load(const char* name, size_t* size) {
	FILE* file = fopen(name, "rb");
	if (!file) return NULL;
	if (fseek(file, 0, SEEK_END)) { fclose(file); return NULL; }
	long length = ftell(file);
	if (length <= 0 || fseek(file, 0, SEEK_SET)) { fclose(file); return NULL; }
	uint8_t* bytes = malloc((size_t)length);
	if (!bytes || fread(bytes, 1, (size_t)length, file) != (size_t)length) {
		free(bytes); fclose(file); return NULL;
	}
	fclose(file); *size = (size_t)length; return bytes;
}

/* Same active-high mask schedule as gamateboot: frame:mask:duration,... */
static uint8_t buttons_for_frame(unsigned frame) {
	uint8_t buttons = 0xff;
	const char* schedule = getenv("GAMATEBOOT_PRESS");
	while (schedule && *schedule) {
		char* end;
		unsigned long from = strtoul(schedule, &end, 0);
		if (*end != ':') break;
		unsigned long mask = strtoul(end + 1, &end, 0);
		if (*end != ':') break;
		unsigned long duration = strtoul(end + 1, &end, 0);
		if (frame >= from && frame - from < duration) buttons &= (uint8_t)~mask;
		schedule = *end == ',' ? end + 1 : NULL;
	}
	return buttons;
}

static bool parse_range(const char* text, unsigned* start, unsigned* end) {
	char* next;
	if (*text == '$') text++;
	if (!*text || *text == '-') return false;
	unsigned long first = strtoul(text, &next, 16);
	if (next == text || first > 0xffff) return false;
	unsigned long last = first;
	if (*next == '-') {
		text = next + 1;
		if (*text == '$') text++;
		last = strtoul(text, &next, 16);
		if (next == text || last > 0xffff) return false;
	}
	if (*next || first > last) return false;
	*start = (unsigned)first; *end = (unsigned)last;
	return true;
}

static const char* base_name(const char* path) {
	const char* slash = strrchr(path, '/');
	return slash ? slash + 1 : path;
}

int main(int argc, char** argv) {
	if (argc < 4) { fprintf(stderr, "usage: %s BIOS ROM POST_ENTRY_FRAMES [--range HEX[-HEX]]...\n", argv[0]); return 2; }
	char* end;
	unsigned long frames = strtoul(argv[3], &end, 10);
	if (!frames || *end || frames > 1000000) return 2;
	bool selected[65536] = { false };
	if (argc == 4) {
		for (unsigned address = 0x400; address <= 0x1fff; address++) selected[address] = true;
	} else {
		for (int i = 4; i < argc; i++) {
			unsigned start, finish;
			if (strcmp(argv[i], "--range") || ++i >= argc || !parse_range(argv[i], &start, &finish)) {
				fprintf(stderr, "invalid range: use --range HEX[-HEX] within 0000-FFFF\n");
				return 2;
			}
			for (unsigned address = start; address <= finish; address++) selected[address] = true;
		}
	}
	size_t bios_size, rom_size;
	uint8_t* bios = load(argv[1], &bios_size);
	uint8_t* rom = load(argv[2], &rom_size);
	if (!bios || !rom) { free(bios); free(rom); return 2; }
	struct Gamate g;
	gamateInit(&g);
	bool loaded = gamateLoad(&g, rom, rom_size, bios, bios_size);
	free(bios); free(rom);
	if (!loaded) return 2;
	bool entered = false;
	for (unsigned i = 0; i < 20000000; i++) {
		unsigned cycles = gamateCpuStep(&g);
		gamateRunClocks(&g, cycles * 2);
		if (g.protectionPassed && g.cpu.pc == 0x6020) { entered = true; break; }
	}
	if (!entered) { fprintf(stderr, "cartridge entry not reached\n"); gamateFree(&g); return 1; }
	struct Trace* trace = calloc(1, sizeof(*trace));
	if (!trace) { gamateFree(&g); return 2; }
	for (unsigned address = 0; address <= 0xffff; address++)
		if (selected[address]) gamateSetWatchpoint(&g, (uint16_t)address, GAMATE_WATCHPOINT_ACCESS, watch, trace);
	for (unsigned frame = 1; frame <= frames; frame++) {
		trace->frame = frame;
		g.buttons = buttons_for_frame(frame);
		g.frameDone = false;
		g.audioCount = 0;
		while (!g.frameDone) {
			unsigned cycles = gamateCpuStep(&g);
			gamateRunClocks(&g, cycles * 2);
		}
	}
	const char* bios_label = base_name(argv[1]);
	if (strcmp(bios_label, "gamate_bios_umc.bin") && strcmp(bios_label, "gamate_bios_bit.bin"))
		bios_label = "other BIOS";
	printf("GAMATE_ADDRESS_TRACE 1\ncartridge=%s\nbios=%s\n", base_name(argv[2]), bios_label);
	printf("post-entry frames=%lu inputs=%s\n", frames,
		getenv("GAMATEBOOT_PRESS") ? getenv("GAMATEBOOT_PRESS") : "none");
	printf("selected CPU addresses:");
	for (unsigned address = 0; address <= 0xffff;) {
		if (!selected[address]) { address++; continue; }
		unsigned start = address;
		while (address < 0xffff && selected[address + 1]) address++;
		printf(" $%04X-$%04X", start, address++);
	}
	putchar('\n');
	for (size_t i = 0; i < trace->count; i++) {
		const struct Entry* entry = &trace->entries[i];
		printf("frame=%u pc=$%04X address=$%04X access=%c dummy=%u count=%" PRIu64 "\n",
			entry->frame, entry->pc, entry->address, entry->write ? 'W' : 'R', entry->dummy, entry->count);
	}
	printf("unique=%zu omitted=%" PRIu64 "\n", trace->count, trace->omitted);
	free(trace); gamateFree(&g); return 0;
}
