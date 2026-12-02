/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */

#define main gamatebioscompare_main
#include "gamatebioscompare.c"
#undef main

#include <assert.h>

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
	free(machines);
	puts("BIOS pair comparison tests passed");
	return 0;
}
