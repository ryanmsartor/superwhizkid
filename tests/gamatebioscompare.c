/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */

/* Diagnostic-only per-frame comparison of two authentic BIOSes and the independent SWK firmware.
 * It reports derived hashes and state summaries without retaining ROM, BIOS, RAM, VRAM or pixels. */
#include "core/gamate.h"

#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Snapshot {
	uint32_t video, vram, ram;
	uint16_t pc, vramAddress;
	uint8_t a, x, y, s, p, plane, scrollX, scrollY, lcd, bank, firstBank;
	uint8_t ay[16];
	uint64_t irqs, ayWrites, lcdWrites, vramWrites, controllerReads;
};

static uint8_t* readFile(const char* path, size_t* size) {
	FILE* file = fopen(path, "rb");
	if (!file) return NULL;
	if (fseek(file, 0, SEEK_END)) { fclose(file); return NULL; }
	long length = ftell(file);
	if (length < 0 || fseek(file, 0, SEEK_SET)) { fclose(file); return NULL; }
	uint8_t* data = malloc((size_t) length);
	if (!data || fread(data, 1, (size_t) length, file) != (size_t) length) {
		free(data);
		data = NULL;
	}
	fclose(file);
	*size = (size_t) length;
	return data;
}

static uint32_t hash(const void* data, size_t size) {
	const uint8_t* bytes = data;
	uint32_t value = 2166136261u;
	for (size_t i = 0; i < size; i++) value = (value ^ bytes[i]) * 16777619u;
	return value;
}

static uint8_t buttonsForFrame(unsigned frame, bool controllerCycle) {
	static const struct { unsigned from, mask, count; } pulses[] = {
		{ 80, 0x01, 12 }, { 120, 0x02, 12 }, { 160, 0x04, 12 }, { 200, 0x08, 12 },
		{ 240, 0x10, 12 }, { 280, 0x20, 12 }, { 320, 0x40, 60 }, { 400, 0x80, 20 },
		{ 460, 0x11, 12 }, { 500, 0x18, 12 }, { 540, 0x21, 12 }, { 580, 0x28, 12 },
		{ 700, 0x40, 60 }, { 800, 0x10, 12 }, { 840, 0x20, 12 },
	};
	uint8_t buttons = 0xFF;
	if (!controllerCycle) return buttons;
	for (size_t i = 0; i < sizeof(pulses) / sizeof(pulses[0]); i++)
		if (frame >= pulses[i].from && frame < pulses[i].from + pulses[i].count)
			buttons &= (uint8_t) ~pulses[i].mask;
	return buttons;
}

static bool boot(struct Gamate* g) {
	for (unsigned i = 0; i < 20000000; i++) {
		unsigned cycles = gamateCpuStep(g);
		gamateRunClocks(g, cycles * 2);
		if (g->protectionPassed && g->cpu.pc == 0x6020) return true;
	}
	return false;
}

static void snapshot(const struct Gamate* g, struct Snapshot* s) {
	s->video = hash(g->frameBuffer, sizeof(g->frameBuffer));
	s->vram = hash(g->vram, sizeof(g->vram));
	s->ram = hash(g->ram, sizeof(g->ram));
	s->pc = g->cpu.pc;
	s->a = g->cpu.a;
	s->x = g->cpu.x;
	s->y = g->cpu.y;
	s->s = g->cpu.s;
	s->p = g->cpu.p;
	s->vramAddress = g->vramAddress;
	s->plane = g->vramPlane;
	s->scrollX = g->scrollX;
	s->scrollY = g->scrollY;
	s->lcd = (uint8_t) (g->incrementRow | g->window << 1 | g->swapPlanes << 2 |
		g->displayBlank << 3 | g->displayStopped << 4);
	s->bank = g->bank;
	s->firstBank = g->firstBank;
	memcpy(s->ay, g->ayRegisters, sizeof(s->ay));
	s->irqs = g->diagnostics.irqsTaken;
	s->ayWrites = g->diagnostics.ayWrites;
	s->lcdWrites = g->diagnostics.lcdWrites;
	s->vramWrites = g->diagnostics.vramWrites;
	s->controllerReads = g->diagnostics.controllerReads;
}

static bool cpuEqual(const struct Snapshot* a, const struct Snapshot* b) {
	return a->pc == b->pc && a->a == b->a && a->x == b->x && a->y == b->y &&
		a->s == b->s && a->p == b->p;
}

static bool hardwareEqual(const struct Snapshot* a, const struct Snapshot* b) {
	return a->vramAddress == b->vramAddress && a->plane == b->plane &&
		a->scrollX == b->scrollX && a->scrollY == b->scrollY && a->lcd == b->lcd &&
		a->bank == b->bank && a->firstBank == b->firstBank &&
		!memcmp(a->ay, b->ay, sizeof(a->ay));
}

static bool activityEqual(const struct Snapshot* a, const struct Snapshot* b) {
	return a->irqs == b->irqs && a->ayWrites == b->ayWrites &&
		a->lcdWrites == b->lcdWrites && a->vramWrites == b->vramWrites &&
		a->controllerReads == b->controllerReads;
}

struct PairMetrics {
	unsigned firstMatch[2], nextDifference[2], matches[2];
	unsigned maxPixels, maxPixelsFrame, maxVramBytes, maxVramBytesFrame;
};

struct AudioMetrics {
	unsigned firstMatch, nextDifference, matches, active[2];
	unsigned differenceRun, longestDifference, longestDifferenceStart;
};

/* Keep only unmatched tails so frame-sized buffer boundaries cannot create false differences. */
struct AudioStreamQueue {
	int16_t* samples;
	size_t count, capacity;
};

struct AudioStreamMetrics {
	struct AudioStreamQueue pending[2];
	uint64_t compared, different, firstDifferent, nonzero[2];
	unsigned firstDifferentFrame, unequalBuffers, maxChannelDelta;
};

static bool appendAudio(struct AudioStreamQueue* queue, const int16_t* samples, size_t count) {
	if (count > SIZE_MAX - queue->count || queue->count + count > SIZE_MAX / (2 * sizeof(*samples)))
		return false;
	size_t required = queue->count + count;
	if (required > queue->capacity) {
		int16_t* replacement = realloc(queue->samples, required * 2 * sizeof(*samples));
		if (!replacement) return false;
		queue->samples = replacement;
		queue->capacity = required;
	}
	if (count) memcpy(queue->samples + queue->count * 2, samples, count * 2 * sizeof(*samples));
	queue->count = required;
	return true;
}

static bool recordAudioStream(struct AudioStreamMetrics* m, const struct Gamate* a,
		const struct Gamate* b, unsigned frame) {
	const struct Gamate* machines[2] = { a, b };
	for (unsigned i = 0; i < 2; i++)
		for (size_t j = 0; j < machines[i]->audioCount; j++)
			m->nonzero[i] += machines[i]->audioOut[j * 2] != 0 || machines[i]->audioOut[j * 2 + 1] != 0;
	if (a->audioCount != b->audioCount ||
			(a->audioCount && memcmp(a->audioOut, b->audioOut, a->audioCount * 2 * sizeof(*a->audioOut))))
		m->unequalBuffers++;
	if (!appendAudio(&m->pending[0], a->audioOut, a->audioCount) ||
			!appendAudio(&m->pending[1], b->audioOut, b->audioCount)) return false;
	size_t count = m->pending[0].count < m->pending[1].count ? m->pending[0].count : m->pending[1].count;
	for (size_t i = 0; i < count; i++) {
		for (unsigned channel = 0; channel < 2; channel++) {
			int difference = (int) m->pending[0].samples[2 * i + channel] - m->pending[1].samples[2 * i + channel];
			unsigned magnitude = (unsigned) (difference < 0 ? -difference : difference);
			if (magnitude > m->maxChannelDelta) m->maxChannelDelta = magnitude;
		}
		if (m->pending[0].samples[2 * i] != m->pending[1].samples[2 * i] ||
				m->pending[0].samples[2 * i + 1] != m->pending[1].samples[2 * i + 1]) {
			if (!m->firstDifferent) {
				m->firstDifferent = m->compared + i + 1;
				m->firstDifferentFrame = frame;
			}
			m->different++;
		}
	}
	m->compared += count;
	for (unsigned i = 0; i < 2; i++) {
		struct AudioStreamQueue* queue = &m->pending[i];
		queue->count -= count;
		if (queue->count) memmove(queue->samples, queue->samples + count * 2,
			queue->count * 2 * sizeof(*queue->samples));
	}
	return true;
}

static void recordAudioFrame(struct AudioMetrics* m, const struct Gamate* a,
		const struct Gamate* b, unsigned frame) {
	const struct Gamate* machines[2] = { a, b };
	for (unsigned i = 0; i < 2; i++) {
		for (size_t j = 0; j < machines[i]->audioCount * 2; j++) {
			if (machines[i]->audioOut[j]) { m->active[i]++; break; }
		}
	}
	bool equal = a->audioCount == b->audioCount &&
		!memcmp(a->audioOut, b->audioOut, a->audioCount * 2 * sizeof(*a->audioOut));
	if (equal) {
		m->matches++;
		if (!m->firstMatch) m->firstMatch = frame;
		m->differenceRun = 0;
	} else {
		if (m->firstMatch && !m->nextDifference) m->nextDifference = frame;
		m->differenceRun++;
		if (m->differenceRun > m->longestDifference) {
			m->longestDifference = m->differenceRun;
			m->longestDifferenceStart = frame - m->differenceRun + 1;
		}
	}
}

static void recordPairFrame(struct PairMetrics* m, const struct Gamate* a,
		const struct Gamate* b, unsigned frame) {
	unsigned different[2] = { 0, 0 };
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; i++)
		different[0] += a->frameBuffer[i] != b->frameBuffer[i];
	for (size_t i = 0; i < sizeof(a->vram); i++)
		different[1] += a->vram[i] != b->vram[i];
	for (unsigned i = 0; i < 2; i++) {
		if (!different[i]) {
			m->matches[i]++;
			if (!m->firstMatch[i]) m->firstMatch[i] = frame;
		} else if (m->firstMatch[i] && !m->nextDifference[i]) {
			m->nextDifference[i] = frame;
		}
	}
	if (m->firstMatch[0] && frame > m->firstMatch[0] && different[0] > m->maxPixels) {
		m->maxPixels = different[0];
		m->maxPixelsFrame = frame;
	}
	if (m->firstMatch[1] && frame > m->firstMatch[1] && different[1] > m->maxVramBytes) {
		m->maxVramBytes = different[1];
		m->maxVramBytesFrame = frame;
	}
}

struct F000Control {
	bool active, slotExecuted, overflow;
	unsigned interruptDepth, writeCount;
	uint16_t returnPc, writes[4];
	uint8_t returnStack;
};

static void neutralizeBootDisplay(struct Gamate* g) {
	/* Remove the entry display and its partially scanned history without changing timing. */
	memset(g->vram, 0, sizeof(g->vram));
	memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
	memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
}

static void recordF000Write(void* context, const struct Gamate* g, uint8_t reg, uint8_t value) {
	struct F000Control* control = context;
	(void) value;
	if (!control->active || control->interruptDepth || reg != 7 ||
			g->diagnostics.diagnosticInstructionPc < 0xE000) return;
	if (control->writeCount == sizeof(control->writes) / sizeof(control->writes[0])) {
		control->overflow = true;
		return;
	}
	control->writes[control->writeCount++] = (g->vramAddress << 1) | g->vramPlane;
}

static bool stepF000Controlled(struct Gamate* g, struct F000Control* control) {
	uint16_t pc = g->cpu.pc;
	if (pc == 0xF000) {
		if (control->active && (control->slotExecuted || control->interruptDepth)) {
			fprintf(stderr, "nested $F000 call cannot be controlled\n");
			return false;
		}
		if (!control->active) {
			uint8_t s = g->cpu.s;
			control->active = true;
			control->returnPc = (uint16_t) ((g->ram[0x100 | (uint8_t) (s + 1)] |
				(uint16_t) g->ram[0x100 | (uint8_t) (s + 2)] << 8) + 1);
			control->returnStack = (uint8_t) (s + 2);
		}
	}
	uint8_t opcode = control->active ? gamatePeek(g, pc) : 0;
	uint64_t irqs = g->diagnostics.irqsTaken, nmis = g->diagnostics.nmisTaken;
	control->writeCount = 0;
	unsigned cycles = gamateCpuStep(g);
	if (control->overflow) {
		fprintf(stderr, "too many $F000 writes in one instruction\n");
		return false;
	}
	/* CPU bus writes precede device-clock advancement in the diagnostic runner. */
	for (unsigned i = 0; i < control->writeCount; i++) g->vram[control->writes[i]] = 0;
	bool interrupted = g->diagnostics.irqsTaken != irqs || g->diagnostics.nmisTaken != nmis;
	if (control->active) {
		if (interrupted || opcode == 0x00) control->interruptDepth++;
		else if (opcode == 0x40 && control->interruptDepth) control->interruptDepth--;
		if (pc == 0xF000 && !interrupted) control->slotExecuted = true;
		if (!interrupted && !control->interruptDepth && opcode == 0x60 &&
				g->cpu.s == control->returnStack) {
			if (g->cpu.pc != control->returnPc) {
				fprintf(stderr, "$F000 returned to an unexpected address\n");
				return false;
			}
			control->active = false;
			control->slotExecuted = false;
		}
		if (control->active && !control->interruptDepth && g->cpu.pc < 0xE000) {
			fprintf(stderr, "$F000 left BIOS without its expected return\n");
			return false;
		}
	}
	gamateRunClocks(g, cycles * 2);
	return true;
}

static int comparePair(int argc, char** argv) {
	if (argc < 5 || argc > 6) {
		fprintf(stderr, "usage: %s --pair cartridge umc_bios swk_bios [frames=1000]\n", argv[0]);
		return 2;
	}
	unsigned frames = 1000;
	if (argc == 6) {
		char* end;
		errno = 0;
		unsigned long value = strtoul(argv[5], &end, 10);
		if (errno || *argv[5] == '-' || *end || !value || value > UINT_MAX) {
			fprintf(stderr, "frames must be a positive integer\n");
			return 2;
		}
		frames = (unsigned) value;
	}

	size_t romSize = 0, biosSize[2] = { 0, 0 };
	uint8_t* rom = readFile(argv[2], &romSize);
	uint8_t* bios[2] = { readFile(argv[3], &biosSize[0]), readFile(argv[4], &biosSize[1]) };
	struct Gamate* g = calloc(4, sizeof(*g));
	if (!rom || !bios[0] || !bios[1] || !g) {
		fprintf(stderr, "could not read inputs or allocate machines\n");
		free(rom); free(bios[0]); free(bios[1]); free(g);
		return 2;
	}
	int16_t audio[2][2048 * 2];
	for (unsigned i = 0; i < 4; i++) {
		gamateInit(&g[i]);
		if (i < 2) gamateSetAudio(&g[i], audio[i], 2048, 48000);
	}
	int status = 1;
	for (unsigned i = 0; i < 4; i++) {
		if (!gamateLoad(&g[i], rom, romSize, bios[i % 2], biosSize[i % 2]) || !boot(&g[i])) {
			fprintf(stderr, "machine %u did not reach cartridge entry\n", i);
			goto cleanup;
		}
		if (i >= 2) neutralizeBootDisplay(&g[i]);
	}
	struct F000Control control[2] = { 0 };
	for (unsigned i = 0; i < 2; i++) gamateSetLcdDiagnosticWatch(&g[i + 2], recordF000Write, &control[i]);
	uint64_t pressed[2] = { g[0].diagnostics.pressedControllerReads,
		g[1].diagnostics.pressedControllerReads };
	struct PairMetrics metrics = { 0 }, controlled = { 0 };
	struct AudioMetrics audioMetrics = { 0 };
	for (unsigned n = 0; n < frames; n++) {
		unsigned frame = n + 1;
		for (unsigned i = 0; i < 4; i++) {
			g[i].buttons = buttonsForFrame(frame, true);
			g[i].frameDone = false;
			g[i].audioCount = 0;
			unsigned instructions = 0;
			while (!g[i].frameDone) {
				uint16_t pc = g[i].cpu.pc;
				if (g[i].cpu.stopped || ++instructions > 100000 ||
						(i % 2 == 1 && (pc == 0xF036 || pc == 0xF039 ||
							pc == 0xF03C || pc == 0xF03F))) {
					fprintf(stderr, "machine %u stopped at frame %u, PC=$%04X\n", i, frame, pc);
					goto cleanup;
				}
				if (i >= 2) {
					if (!stepF000Controlled(&g[i], &control[i - 2])) goto cleanup;
				} else {
					unsigned cycles = gamateCpuStep(&g[i]);
					gamateRunClocks(&g[i], cycles * 2);
				}
			}
		}
		if (g[0].audioCount > 2048 || g[1].audioCount > 2048) {
			fprintf(stderr, "audio buffer overflow at frame %u\n", frame);
			goto cleanup;
		}
		recordAudioFrame(&audioMetrics, &g[0], &g[1], frame);
		recordPairFrame(&metrics, &g[0], &g[1], frame);
		recordPairFrame(&controlled, &g[2], &g[3], frame);
	}
	printf("%u\t%u\t%u\t%u\t%u\t%u\t",
		metrics.firstMatch[0], metrics.nextDifference[0],
		metrics.firstMatch[1], metrics.nextDifference[1],
		metrics.matches[0], metrics.matches[1]);
	if (frames == 1) printf("-\t-\t-\t-\t");
	else printf("%u\t%u\t%u\t%u\t", metrics.maxPixels, metrics.maxPixelsFrame,
		metrics.maxVramBytes, metrics.maxVramBytesFrame);
	printf("%llu\t%llu\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\t%u\n",
		(unsigned long long) (g[0].diagnostics.pressedControllerReads - pressed[0]),
		(unsigned long long) (g[1].diagnostics.pressedControllerReads - pressed[1]),
		controlled.matches[0], controlled.matches[1], audioMetrics.firstMatch,
		audioMetrics.nextDifference, audioMetrics.matches, audioMetrics.active[0],
		audioMetrics.active[1], controlled.firstMatch[0], controlled.nextDifference[0],
		controlled.firstMatch[1], controlled.nextDifference[1], audioMetrics.longestDifference,
		audioMetrics.longestDifferenceStart);
	status = 0;
cleanup:
	for (unsigned i = 0; i < 4; i++) gamateFree(&g[i]);
	free(rom); free(bios[0]); free(bios[1]); free(g);
	return status;
}

static int compareAudioStream(int argc, char** argv) {
	if (argc != 7 || (strcmp(argv[5], "no_input") && strcmp(argv[5], "controller_cycle"))) {
		fprintf(stderr, "usage: %s --audio-stream cartridge umc_bios swk_bios "
			"no_input|controller_cycle frames\n", argv[0]);
		return 2;
	}
	char* end;
	errno = 0;
	unsigned long value = strtoul(argv[6], &end, 10);
	if (errno || *argv[6] == '-' || *end || !value || value > UINT_MAX) {
		fprintf(stderr, "frames must be a positive integer\n");
		return 2;
	}
	unsigned frames = (unsigned) value;
	bool controllerCycle = !strcmp(argv[5], "controller_cycle");
	size_t romSize = 0, biosSize[2] = { 0, 0 };
	uint8_t* rom = readFile(argv[2], &romSize);
	uint8_t* bios[2] = { readFile(argv[3], &biosSize[0]), readFile(argv[4], &biosSize[1]) };
	struct Gamate* g = calloc(2, sizeof(*g));
	struct AudioStreamMetrics metrics = { 0 };
	if (!rom || !bios[0] || !bios[1] || !g) {
		fprintf(stderr, "could not read inputs or allocate machines\n");
		free(rom); free(bios[0]); free(bios[1]); free(g);
		return 2;
	}
	int status = 1;
	int16_t audio[2][2048 * 2];
	for (unsigned i = 0; i < 2; i++) {
		gamateInit(&g[i]);
		gamateSetAudio(&g[i], audio[i], 2048, 48000);
		if (!gamateLoad(&g[i], rom, romSize, bios[i], biosSize[i]) || !boot(&g[i])) {
			fprintf(stderr, "machine %u did not reach cartridge entry\n", i);
			goto cleanup_audio;
		}
	}
	for (unsigned n = 0; n < frames; n++) {
		unsigned frame = n + 1;
		for (unsigned i = 0; i < 2; i++) {
			g[i].buttons = buttonsForFrame(frame, controllerCycle);
			g[i].frameDone = false;
			g[i].audioCount = 0;
			unsigned instructions = 0;
			while (!g[i].frameDone) {
				uint16_t pc = g[i].cpu.pc;
				if (g[i].cpu.stopped || ++instructions > 100000 ||
						(i == 1 && (pc == 0xF036 || pc == 0xF039 || pc == 0xF03C || pc == 0xF03F))) {
					fprintf(stderr, "machine %u stopped at frame %u, PC=$%04X\n", i, frame, pc);
					goto cleanup_audio;
				}
				unsigned cycles = gamateCpuStep(&g[i]);
				gamateRunClocks(&g[i], cycles * 2);
			}
		}
		if (g[0].audioCount > 2048 || g[1].audioCount > 2048 ||
				!recordAudioStream(&metrics, &g[0], &g[1], frame)) {
			fprintf(stderr, "audio comparison buffer failure at frame %u\n", frame);
			goto cleanup_audio;
		}
	}
	printf("%llu\t%llu\t%llu\t%u\t%u\t%zu\t%zu\t%llu\t%llu\t%u\n",
		(unsigned long long) metrics.compared, (unsigned long long) metrics.different,
		(unsigned long long) metrics.firstDifferent, metrics.firstDifferentFrame,
		metrics.unequalBuffers, metrics.pending[0].count, metrics.pending[1].count,
		(unsigned long long) metrics.nonzero[0], (unsigned long long) metrics.nonzero[1], metrics.maxChannelDelta);
	status = 0;
cleanup_audio:
	for (unsigned i = 0; i < 2; i++) { free(metrics.pending[i].samples); gamateFree(&g[i]); }
	free(rom); free(bios[0]); free(bios[1]); free(g);
	return status;
}

int main(int argc, char** argv) {
	if (argc >= 2 && !strcmp(argv[1], "--pair")) return comparePair(argc, argv);
	if (argc >= 2 && !strcmp(argv[1], "--audio-stream")) return compareAudioStream(argc, argv);
	if (argc < 5 || argc > 7) {
		fprintf(stderr, "usage: %s cartridge umc_bios bit_bios swk_bios "
			"[no_input|controller_cycle] [frames=1000]\n", argv[0]);
		return 2;
	}
	bool controllerCycle = argc >= 6 && !strcmp(argv[5], "controller_cycle");
	if (argc >= 6 && strcmp(argv[5], "no_input") && !controllerCycle) {
		fprintf(stderr, "campaign must be no_input or controller_cycle\n");
		return 2;
	}
	unsigned frames = argc == 7 ? (unsigned) strtoul(argv[6], NULL, 0) : 1000;
	if (!frames) return 2;

	size_t romSize, biosSize[3];
	uint8_t* rom = readFile(argv[1], &romSize);
	uint8_t* bios[3];
	struct Gamate* g = calloc(3, sizeof(*g));
	for (unsigned i = 0; i < 3; i++) bios[i] = readFile(argv[2 + i], &biosSize[i]);
	if (!rom || !bios[0] || !bios[1] || !bios[2] || !g) {
		fprintf(stderr, "could not read inputs or allocate machines\n");
		free(rom); for (unsigned i = 0; i < 3; i++) free(bios[i]); free(g);
		return 2;
	}
	for (unsigned i = 0; i < 3; i++) {
		gamateInit(&g[i]);
		if (!gamateLoad(&g[i], rom, romSize, bios[i], biosSize[i]) || !boot(&g[i])) {
			fprintf(stderr, "machine %u did not reach cartridge entry\n", i);
			free(rom); for (unsigned j = 0; j < 3; j++) free(bios[j]); free(g);
			return 1;
		}
	}
	free(rom);
	for (unsigned i = 0; i < 3; i++) free(bios[i]);

	static const char* names[] = { "video", "vram", "ram", "cpu", "hardware", "activity" };
	unsigned firstPair[6] = { 0 }, firstSwk[6] = { 0 }, matchingFrames[6] = { 0 };
	bool previous[2] = { false, false };
	printf("# campaign=%s frames=%u audio_samples=excluded ay_phase=excluded master_clock=excluded\n",
		controllerCycle ? "controller_cycle" : "no_input", frames);
	printf("kind\tmetric\tvalue1\tvalue2\tvalue3\tvalue4\tvalue5\n");
	for (unsigned frame = 1; frame <= frames; frame++) {
		struct Snapshot s[3];
		for (unsigned i = 0; i < 3; i++) {
			g[i].buttons = buttonsForFrame(frame, controllerCycle);
			g[i].frameDone = false;
			while (!g[i].frameDone) {
				unsigned cycles = gamateCpuStep(&g[i]);
				gamateRunClocks(&g[i], cycles * 2);
			}
			snapshot(&g[i], &s[i]);
		}
		bool pair[6] = { s[0].video == s[1].video, s[0].vram == s[1].vram,
			s[0].ram == s[1].ram, cpuEqual(&s[0], &s[1]), hardwareEqual(&s[0], &s[1]),
			activityEqual(&s[0], &s[1]) };
		bool swk[6] = { s[2].video == s[0].video || s[2].video == s[1].video,
			s[2].vram == s[0].vram || s[2].vram == s[1].vram,
			s[2].ram == s[0].ram || s[2].ram == s[1].ram,
			cpuEqual(&s[2], &s[0]) || cpuEqual(&s[2], &s[1]),
			hardwareEqual(&s[2], &s[0]) || hardwareEqual(&s[2], &s[1]),
			activityEqual(&s[2], &s[0]) || activityEqual(&s[2], &s[1]) };
		for (unsigned i = 0; i < 6; i++) {
			if (!pair[i] && !firstPair[i]) firstPair[i] = frame;
			if (!swk[i] && !firstSwk[i]) firstSwk[i] = frame;
			if (swk[i]) matchingFrames[i]++;
		}
		if (frame == 1 || swk[0] != previous[0])
			printf("transition\tvideo\t%u\t%u\t%08X\t%08X\t%08X\n", frame, swk[0],
				s[0].video, s[1].video, s[2].video);
		if (frame == 1 || swk[1] != previous[1])
			printf("transition\tvram\t%u\t%u\t%08X\t%08X\t%08X\n", frame, swk[1],
				s[0].vram, s[1].vram, s[2].vram);
		previous[0] = swk[0]; previous[1] = swk[1];
	}
	printf("# summary values: authentic_pair_first_difference swk_first_difference "
		"swk_matching_frames\n");
	for (unsigned i = 0; i < 6; i++)
		printf("summary\t%s\t%u\t%u\t%u\t0\t0\n", names[i], firstPair[i],
			firstSwk[i], matchingFrames[i]);
	for (unsigned i = 0; i < 3; i++) gamateFree(&g[i]);
	free(g);
	return 0;
}
