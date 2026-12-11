/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "video-presentation.h"

#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

int main(void) {
	uint16_t first[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t second[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t actual[SWK_HEAD_TO_HEAD_WIDTH * SWK_HEAD_TO_HEAD_HEIGHT];
	uint16_t expected[SWK_HEAD_TO_HEAD_WIDTH * SWK_HEAD_TO_HEAD_HEIGHT];
	uint32_t random = 0x12345678;
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
		random = random * 1664525 + 1013904223;
		first[i] = random >> 16;
		random = random * 1664525 + 1013904223;
		second[i] = random >> 16;
	}
	memset(expected, 0xA5, sizeof(expected));
	for (unsigned y = 0; y < GAMATE_HEIGHT; ++y) {
		for (unsigned x = 0; x < GAMATE_WIDTH; ++x) {
			unsigned leftX = GAMATE_HEIGHT - 1 - y;
			expected[x * SWK_HEAD_TO_HEAD_WIDTH + leftX] =
				first[y * GAMATE_WIDTH + x];
			unsigned rightY = GAMATE_WIDTH - 1 - x;
			expected[rightY * SWK_HEAD_TO_HEAD_WIDTH + GAMATE_HEIGHT + y] =
				second[y * GAMATE_WIDTH + x];
		}
	}
	swkLibretroComposeHeadToHead(first, second, actual);
	assert(!memcmp(actual, expected, sizeof(actual)));
	puts("head-to-head NEON composition matches the scalar layout");
	return 0;
}
