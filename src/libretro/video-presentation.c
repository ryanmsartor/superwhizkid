/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "video-presentation.h"

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>

struct TransposedPixels {
	uint16x4_t column[4];
};

static struct TransposedPixels transpose4x4(const uint16_t* source, unsigned y, unsigned x) {
	uint16x4_t row0 = vld1_u16(source + y * GAMATE_WIDTH + x);
	uint16x4_t row1 = vld1_u16(source + (y + 1) * GAMATE_WIDTH + x);
	uint16x4_t row2 = vld1_u16(source + (y + 2) * GAMATE_WIDTH + x);
	uint16x4_t row3 = vld1_u16(source + (y + 3) * GAMATE_WIDTH + x);
	uint16x4x2_t rows01 = vtrn_u16(row0, row1);
	uint16x4x2_t rows23 = vtrn_u16(row2, row3);
	uint32x2x2_t columns02 = vtrn_u32(vreinterpret_u32_u16(rows01.val[0]),
		vreinterpret_u32_u16(rows23.val[0]));
	uint32x2x2_t columns13 = vtrn_u32(vreinterpret_u32_u16(rows01.val[1]),
		vreinterpret_u32_u16(rows23.val[1]));
	struct TransposedPixels result = {{
		vreinterpret_u16_u32(columns02.val[0]),
		vreinterpret_u16_u32(columns13.val[0]),
		vreinterpret_u16_u32(columns02.val[1]),
		vreinterpret_u16_u32(columns13.val[1])
	}};
	return result;
}

static uint16x4_t reverse4(uint16x4_t value) {
	return vrev64_u16(value);
}

static void composeBlock(const uint16_t* first, const uint16_t* second,
	uint16_t* output, unsigned y, unsigned x) {
	struct TransposedPixels left = transpose4x4(first, y, x);
	struct TransposedPixels right = transpose4x4(second, y, x);
	for (unsigned column = 0; column < 4; ++column) {
		uint16_t* leftRow = output + (x + column) * SWK_HEAD_TO_HEAD_WIDTH +
			GAMATE_HEIGHT - y - 4;
		uint16_t* rightRow = output + (GAMATE_WIDTH - 1 - (x + column)) *
			SWK_HEAD_TO_HEAD_WIDTH + GAMATE_HEIGHT + y;
		vst1_u16(leftRow, reverse4(left.column[column]));
		vst1_u16(rightRow, right.column[column]);
	}
}
#endif

void swkLibretroComposeHeadToHead(const uint16_t* first, const uint16_t* second,
	uint16_t* output) {
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
	unsigned y = 0;
	for (; y + 4 <= GAMATE_HEIGHT; y += 4)
		for (unsigned x = 0; x < GAMATE_WIDTH; x += 4)
			composeBlock(first, second, output, y, x);
	for (; y < GAMATE_HEIGHT; ++y) {
		for (unsigned x = 0; x < GAMATE_WIDTH; ++x) {
			unsigned leftX = GAMATE_HEIGHT - 1 - y;
			output[x * SWK_HEAD_TO_HEAD_WIDTH + leftX] = first[y * GAMATE_WIDTH + x];
			unsigned rightY = GAMATE_WIDTH - 1 - x;
			output[rightY * SWK_HEAD_TO_HEAD_WIDTH + GAMATE_HEIGHT + y] =
				second[y * GAMATE_WIDTH + x];
		}
	}
#else
	for (unsigned y = 0; y < GAMATE_HEIGHT; ++y) {
		for (unsigned x = 0; x < GAMATE_WIDTH; ++x) {
			unsigned leftX = GAMATE_HEIGHT - 1 - y;
			output[x * SWK_HEAD_TO_HEAD_WIDTH + leftX] = first[y * GAMATE_WIDTH + x];
			unsigned rightY = GAMATE_WIDTH - 1 - x;
			output[rightY * SWK_HEAD_TO_HEAD_WIDTH + GAMATE_HEIGHT + y] =
				second[y * GAMATE_WIDTH + x];
		}
	}
#endif
}
