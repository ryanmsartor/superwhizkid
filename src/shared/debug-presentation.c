/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "debug-presentation.h"

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#endif

static void drawDebugBox(uint16_t* output, unsigned x, unsigned y, unsigned width,
	unsigned height, unsigned verticalWrap, uint16_t color) {
	unsigned left = (x - 1) & 0xFF;
	unsigned right = (x + width) & 0xFF;
	unsigned top = (y + verticalWrap - 1) % verticalWrap;
	unsigned bottom = (y + height) % verticalWrap;
	for (unsigned i = 0; i < width + 2; i++) {
		unsigned px = (x + i - 1) & 0xFF;
		output[top * SWK_DEBUG_FRAMEBUFFER_WIDTH + px] = color;
		output[bottom * SWK_DEBUG_FRAMEBUFFER_WIDTH + px] = color;
	}
	for (unsigned i = 0; i < height; i++) {
		unsigned py = (y + i) % verticalWrap;
		output[py * SWK_DEBUG_FRAMEBUFFER_WIDTH + left] = color;
		output[py * SWK_DEBUG_FRAMEBUFFER_WIDTH + right] = color;
	}
}

void swkDebugRenderFullFramebuffer(const struct Gamate* display,
	const uint16_t palette[4], uint16_t output[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT]) {
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
	const int8x8_t bitShifts = { -7, -6, -5, -4, -3, -2, -1, 0 };
	const uint8x8_t bitMask = vdup_n_u8(1);
	const uint16x8_t index1 = vdupq_n_u16(1);
	const uint16x8_t index2 = vdupq_n_u16(2);
	const uint16x8_t index3 = vdupq_n_u16(3);
	const uint16x8_t shade1 = vdupq_n_u16(palette[1]);
	const uint16x8_t shade2 = vdupq_n_u16(palette[2]);
	const uint16x8_t shade3 = vdupq_n_u16(palette[3]);
	for (unsigned y = 0; y < SWK_DEBUG_FRAMEBUFFER_HEIGHT; y++) {
		for (unsigned byteColumn = 0; byteColumn < SWK_DEBUG_FRAMEBUFFER_WIDTH / 8; ++byteColumn) {
			unsigned offset = (y * 32 + byteColumn) << 1;
			uint8x8_t plane0 = vand_u8(vshl_u8(vdup_n_u8(display->vram[offset]), bitShifts), bitMask);
			uint8x8_t plane1 = vand_u8(vshl_u8(vdup_n_u8(display->vram[offset + 1]), bitShifts), bitMask);
			uint8x8_t shade = display->swapPlanes ?
				vorr_u8(plane1, vshl_n_u8(plane0, 1)) :
				vorr_u8(plane0, vshl_n_u8(plane1, 1));
			uint16x8_t index = vmovl_u8(shade);
			uint16x8_t color = vdupq_n_u16(palette[0]);
			color = vbslq_u16(vceqq_u16(index, index1), shade1, color);
			color = vbslq_u16(vceqq_u16(index, index2), shade2, color);
			color = vbslq_u16(vceqq_u16(index, index3), shade3, color);
			vst1q_u16(output + y * SWK_DEBUG_FRAMEBUFFER_WIDTH + byteColumn * 8, color);
		}
	}
#else
	for (unsigned y = 0; y < SWK_DEBUG_FRAMEBUFFER_HEIGHT; y++) {
		for (unsigned x = 0; x < SWK_DEBUG_FRAMEBUFFER_WIDTH; x++) {
			unsigned offset = (y * 32 + (x >> 3)) << 1;
			unsigned shift = 7 - (x & 7);
			unsigned plane0 = display->vram[offset] >> shift & 1;
			unsigned plane1 = display->vram[offset + 1] >> shift & 1;
			unsigned shade = display->swapPlanes ? plane1 | plane0 << 1 : plane0 | plane1 << 1;
			output[y * SWK_DEBUG_FRAMEBUFFER_WIDTH + x] = palette[shade];
		}
	}
#endif

	const uint16_t mainOutline = 0xF800;
	const uint16_t windowOutline = 0xFFE0;
	unsigned firstLine = 0;
	if (display->window) {
		drawDebugBox(output, 0, 0xD0, GAMATE_WIDTH, 0x10, 256, windowOutline);
		firstLine = 0x10;
	}
	if (display->scrollY < 0xC8) {
		drawDebugBox(output, display->scrollX, (display->scrollY + firstLine) % 0xC8,
			GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 0xC8, mainOutline);
	} else if (display->scrollY & 8) {
		drawDebugBox(output, display->scrollX, firstLine,
			GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 256, mainOutline);
	} else {
		unsigned first = display->scrollY & 7;
		unsigned fixedLines = 8 - first;
		if (!firstLine) {
			drawDebugBox(output, 0, 0xF8 + first, GAMATE_WIDTH, fixedLines, 256, windowOutline);
			drawDebugBox(output, display->scrollX, 0, GAMATE_WIDTH,
				GAMATE_HEIGHT - fixedLines, 256, mainOutline);
		} else {
			drawDebugBox(output, display->scrollX, firstLine - fixedLines,
				GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 256, mainOutline);
		}
	}
}
