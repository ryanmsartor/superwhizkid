/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */

#define main gamatebioscompare_main
#include "gamatebioscompare.c"
#undef main

#include <assert.h>

static void testF000Control(void) {
	struct Gamate* g = calloc(1, sizeof(*g));
	assert(g);
	for (unsigned atEntry = 0; atEntry < 2; atEntry++) {
		gamateInit(g);
		struct F000Control control = { 0 };
		gamateSetLcdDiagnosticWatch(g, recordF000Write, &control);
		g->bios[0x000] = 0x8D; g->bios[0x001] = 0x07; g->bios[0x002] = 0x50;
		g->bios[0x003] = 0x60;
		g->bios[0x100] = 0x8D; g->bios[0x101] = 0x07; g->bios[0x102] = 0x50;
		g->bios[0x103] = 0x40;
		g->bios[0xFFE] = 0x00; g->bios[0xFFF] = 0xF1;
		g->cpu.pc = 0xF000;
		g->cpu.s = 0xFD;
		g->cpu.a = 0x5A;
		g->ram[0x1FE] = 0x22; g->ram[0x1FF] = 0x60;
		if (!atEntry) {
			assert(stepF000Controlled(g, &control));
			assert(g->vram[0] == 0);
		}
		g->irq = true;
		assert(stepF000Controlled(g, &control));
		assert(control.active && control.interruptDepth == 1);
		assert(stepF000Controlled(g, &control));
		assert(g->vram[atEntry ? 0 : 2] == 0x5A);
		assert(stepF000Controlled(g, &control));
		assert(g->cpu.pc == (atEntry ? 0xF000 : 0xF003) && control.interruptDepth == 0);
		if (atEntry) {
			assert(stepF000Controlled(g, &control));
			assert(g->vram[2] == 0);
		}
		assert(stepF000Controlled(g, &control));
		assert(!control.active && g->cpu.pc == 0x6023);
		gamateWrite(g, 0x5007, 0x33);
		assert(g->vram[4] == 0x33);
	}
	gamateFree(g);
	free(g);
}

static void testAudioComparison(void) {
	struct Gamate machines[2] = { 0 };
	int16_t samples[2][4] = { { 0 }, { 0 } };
	struct AudioMetrics metrics = { 0 };
	for (unsigned i = 0; i < 2; i++) {
		machines[i].audioOut = samples[i];
		machines[i].audioCount = 2;
	}
	samples[1][0] = 1;
	recordAudioFrame(&metrics, machines, machines + 1, 1);
	samples[0][0] = 1;
	recordAudioFrame(&metrics, machines, machines + 1, 2);
	machines[1].audioCount = 1;
	recordAudioFrame(&metrics, machines, machines + 1, 3);
	assert(metrics.firstMatch == 2 && metrics.nextDifference == 3 && metrics.matches == 1);
	assert(metrics.active[0] == 2 && metrics.active[1] == 3);
	recordAudioFrame(&metrics, machines, machines + 1, 4);
	assert(metrics.longestDifference == 2 && metrics.longestDifferenceStart == 3);
	machines[1].audioCount = 2;
	recordAudioFrame(&metrics, machines, machines + 1, 5);
	machines[1].audioCount = 1;
	recordAudioFrame(&metrics, machines, machines + 1, 6);
	recordAudioFrame(&metrics, machines, machines + 1, 7);
	assert(metrics.longestDifference == 2 && metrics.longestDifferenceStart == 3);
}

static void testContinuousAudioComparison(void) {
	struct Gamate machines[2] = { 0 };
	int16_t first[] = { 1, 11, 2, 12 };
	int16_t firstOther[] = { 1, 11 };
	int16_t second[] = { 3, 13 };
	int16_t secondOther[] = { 2, 12, 3, 13 };
	int16_t last[] = { 4, 14 };
	int16_t different[] = { 4, 15 };
	struct AudioStreamMetrics metrics = { 0 };
	machines[0].audioOut = first; machines[0].audioCount = 2;
	machines[1].audioOut = firstOther; machines[1].audioCount = 1;
	assert(recordAudioStream(&metrics, machines, machines + 1, 1));
	assert(metrics.compared == 1 && metrics.pending[0].count == 1 && !metrics.different);
	machines[0].audioOut = second; machines[0].audioCount = 1;
	machines[1].audioOut = secondOther; machines[1].audioCount = 2;
	assert(recordAudioStream(&metrics, machines, machines + 1, 2));
	assert(metrics.compared == 3 && !metrics.pending[0].count && !metrics.pending[1].count);
	assert(!metrics.different && metrics.unequalBuffers == 2);
	machines[0].audioOut = last; machines[1].audioOut = different;
	machines[0].audioCount = machines[1].audioCount = 1;
	assert(recordAudioStream(&metrics, machines, machines + 1, 3));
	assert(metrics.compared == 4 && metrics.different == 1 && metrics.firstDifferent == 4);
	assert(metrics.firstDifferentFrame == 3 && metrics.unequalBuffers == 3);
	assert(metrics.nonzero[0] == 4 && metrics.nonzero[1] == 4 && metrics.maxChannelDelta == 1);
	free(metrics.pending[0].samples);
	free(metrics.pending[1].samples);
}

static void testNeutralizeBootDisplay(void) {
	struct Gamate* g = calloc(1, sizeof(*g));
	assert(g);
	g->vram[42] = 5;
	g->lcdAccum[4] = 2;
	g->frameBuffer[4] = 3;
	g->frameClocks = 123;
	g->lcdClock = 45;
	g->lcdRowEvent = 67;
	g->masterClocks = 98765;
	g->cpu.pc = 0x6020;
	neutralizeBootDisplay(g);
	assert(!g->vram[42] && !g->lcdAccum[4] && !g->frameBuffer[4]);
	assert(g->frameClocks == 123 && g->lcdClock == 45 && g->lcdRowEvent == 67);
	assert(g->masterClocks == 98765 && g->cpu.pc == 0x6020);
	free(g);
}

int main(void) {
	struct Gamate* machines = calloc(2, sizeof(*machines));
	assert(machines);
	struct PairMetrics metrics = { 0 };
	machines[1].frameBuffer[0] = 1;
	machines[1].frameBuffer[1] = 2;
	machines[1].frameBuffer[4] = 1;
	machines[1].vram[0] = 1;
	machines[1].vram[1] = machines[1].vram[2] = 1;
	recordPairFrame(&metrics, &machines[0], &machines[1], 1);
	assert(!metrics.maxPixels && !metrics.maxPixelsFrame && !metrics.maxVramBytes);
	machines[1].frameBuffer[0] = machines[1].frameBuffer[1] = 0;
	machines[1].frameBuffer[4] = 0;
	machines[1].vram[0] = machines[1].vram[1] = machines[1].vram[2] = 0;
	recordPairFrame(&metrics, &machines[0], &machines[1], 2);
	machines[1].frameBuffer[2] = 1;
	machines[1].frameBuffer[3] = 2;
	machines[1].vram[0] = 1;
	recordPairFrame(&metrics, &machines[0], &machines[1], 3);
	machines[1].vram[0] = 0;
	machines[1].vram[1] = machines[1].vram[2] = 1;
	recordPairFrame(&metrics, &machines[0], &machines[1], 4);
	assert(metrics.firstMatch[0] == 2 && metrics.nextDifference[0] == 3);
	assert(metrics.firstMatch[1] == 2 && metrics.nextDifference[1] == 3);
	assert(metrics.matches[0] == 1 && metrics.matches[1] == 1);
	assert(metrics.maxPixels == 2 && metrics.maxPixelsFrame == 3 && metrics.maxVramBytes == 2);

	memset(machines[1].frameBuffer, 0, sizeof(machines[1].frameBuffer));
	memset(machines[1].vram, 0, sizeof(machines[1].vram));
	memset(&metrics, 0, sizeof(metrics));
	recordPairFrame(&metrics, &machines[0], &machines[1], 1);
	recordPairFrame(&metrics, &machines[0], &machines[1], 2);
	assert(metrics.firstMatch[0] == 1 && metrics.firstMatch[1] == 1);
	assert(!metrics.nextDifference[0] && !metrics.nextDifference[1]);
	assert(metrics.matches[0] == 2 && metrics.matches[1] == 2);
	assert(!metrics.maxPixels && !metrics.maxPixelsFrame && !metrics.maxVramBytes);

	memset(&metrics, 0, sizeof(metrics));
	machines[1].frameBuffer[0] = 1;
	machines[1].vram[0] = 1;
	recordPairFrame(&metrics, &machines[0], &machines[1], 1);
	machines[1].frameBuffer[0] = machines[1].vram[0] = 0;
	recordPairFrame(&metrics, &machines[0], &machines[1], 2);
	assert(metrics.firstMatch[0] == 2 && metrics.firstMatch[1] == 2);
	assert(metrics.matches[0] == 1 && metrics.matches[1] == 1);
	assert(!metrics.maxPixels && !metrics.maxPixelsFrame && !metrics.maxVramBytes);

	memset(&metrics, 0, sizeof(metrics));
	machines[1].frameBuffer[0] = 1;
	machines[1].vram[0] = 1;
	recordPairFrame(&metrics, &machines[0], &machines[1], 1);
	recordPairFrame(&metrics, &machines[0], &machines[1], 2);
	assert(!metrics.firstMatch[0] && !metrics.firstMatch[1]);
	assert(!metrics.nextDifference[0] && !metrics.nextDifference[1]);
	assert(!metrics.matches[0] && !metrics.matches[1]);
	assert(!metrics.maxPixels && !metrics.maxPixelsFrame && !metrics.maxVramBytes &&
		!metrics.maxVramBytesFrame);

	memset(&metrics, 0, sizeof(metrics));
	memset(machines[1].frameBuffer, 0, sizeof(machines[1].frameBuffer));
	memset(machines[1].vram, 0, sizeof(machines[1].vram));
	machines[1].frameBuffer[0] = 1;
	machines[1].vram[0] = 1;
	recordPairFrame(&metrics, machines, machines + 1, 1);
	memset(machines[1].frameBuffer, 0, sizeof(machines[1].frameBuffer));
	recordPairFrame(&metrics, machines, machines + 1, 2);
	machines[1].frameBuffer[0] = 1;
	machines[1].vram[0] = 0;
	recordPairFrame(&metrics, machines, machines + 1, 3);
	machines[1].frameBuffer[0] = 0;
	machines[1].vram[0] = 1;
	recordPairFrame(&metrics, machines, machines + 1, 4);
	assert(metrics.firstMatch[0] == 2 && metrics.firstMatch[1] == 3);
	assert(metrics.maxPixels == 1 && metrics.maxPixelsFrame == 3);
	assert(metrics.maxVramBytes == 1 && metrics.maxVramBytesFrame == 4);
	free(machines);
	testF000Control();
	testAudioComparison();
	testContinuousAudioComparison();
	testNeutralizeBootDisplay();
	puts("BIOS pair comparison tests passed");
	return 0;
}
