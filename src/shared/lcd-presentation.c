/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "lcd-presentation.h"

#include <string.h>

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#endif

static uint16_t blend565(uint16_t a, uint16_t b, unsigned t) {
	unsigned r = ((a >> 11) * (256 - t) + (b >> 11) * t) >> 8;
	unsigned g = (((a >> 5) & 63) * (256 - t) + ((b >> 5) & 63) * t) >> 8;
	unsigned bl = ((a & 31) * (256 - t) + (b & 31) * t) >> 8;
	return (uint16_t) (r << 11 | g << 5 | bl);
}

void swkLcdPresentationInit(struct SwkLcdPresentation* presentation) {
	memset(presentation, 0, sizeof(*presentation));
	presentation->darkenRate = 256;
	presentation->fadeRate = 256;
	for (unsigned machine = 0; machine < SWK_PRESENTATION_MACHINES; ++machine)
		presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = true;
}

void swkLcdPresentationSetFilters(struct SwkLcdPresentation* presentation,
	unsigned flickerReduction, unsigned darkenRate, unsigned fadeRate) {
	if (presentation->flickerReduction != flickerReduction)
		for (unsigned machine = 0; machine < SWK_PRESENTATION_MACHINES; ++machine)
			presentation->flickerSnap[machine] = true;
	presentation->flickerReduction = flickerReduction;
	presentation->darkenRate = darkenRate;
	presentation->fadeRate = fadeRate;
}

bool swkLcdPresentationIsRaw(const struct SwkLcdPresentation* presentation) {
	return !presentation->flickerReduction && presentation->darkenRate == 256 &&
		presentation->fadeRate == 256;
}

void swkLcdPresentationSnap(struct SwkLcdPresentation* presentation, unsigned machine) {
	if (machine >= SWK_PRESENTATION_MACHINES) return;
	presentation->lcdSnap[machine] = true;
	presentation->flickerSnap[machine] = true;
}

void swkLcdPresentationSeedRaw(struct SwkLcdPresentation* presentation, unsigned machine,
	const uint16_t* frameBuffer) {
	if (machine >= SWK_PRESENTATION_MACHINES) return;
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
		uint8_t raw = frameBuffer[i] & 3;
		presentation->flickerPixel[machine][i] = raw;
		presentation->flickerPendingFrames[machine][i] = 0;
		presentation->level[machine][i] = raw * 256;
	}
	presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
}

void swkLcdPresentationBuildShades(struct SwkLcdPresentation* presentation,
	const uint16_t palette[4]) {
	for (unsigned i = 0; i < SWK_PRESENTATION_LEVELS; ++i)
		presentation->shades[i] = i == 3 * 256 ? palette[3] :
			blend565(palette[i >> 8], palette[(i >> 8) + 1], i & 255);
}

/* Frontend presentation history; it does not modify the emulated LCD state. */
static uint8_t reduceFlickerPixel(struct SwkLcdPresentation* presentation,
	unsigned machine, size_t i, uint8_t raw) {
	if (presentation->flickerSnap[machine]) {
		presentation->flickerPixel[machine][i] = raw;
		presentation->flickerPendingFrames[machine][i] = 0;
	} else if (raw >= presentation->flickerPixel[machine][i]) {
		presentation->flickerPixel[machine][i] = raw;
		presentation->flickerPendingFrames[machine][i] = 0;
	} else if (presentation->flickerPendingFrames[machine][i] &&
		presentation->flickerPending[machine][i] == raw &&
		++presentation->flickerPendingFrames[machine][i] > presentation->flickerReduction) {
		presentation->flickerPixel[machine][i] = raw;
		presentation->flickerPendingFrames[machine][i] = 0;
	} else if (!presentation->flickerPendingFrames[machine][i] ||
		presentation->flickerPending[machine][i] != raw) {
		presentation->flickerPending[machine][i] = raw;
		presentation->flickerPendingFrames[machine][i] = 1;
	}
	return presentation->flickerPixel[machine][i];
}

static void renderRaw(const uint16_t* frameBuffer, uint16_t* output,
	const uint16_t palette[4]) {
	size_t i = 0;
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
	const uint16x8_t pixelMask = vdupq_n_u16(3);
	const uint16x8_t shade1 = vdupq_n_u16(palette[1]);
	const uint16x8_t shade2 = vdupq_n_u16(palette[2]);
	const uint16x8_t shade3 = vdupq_n_u16(palette[3]);
	const uint16x8_t index1 = vdupq_n_u16(1);
	const uint16x8_t index2 = vdupq_n_u16(2);
	const uint16x8_t index3 = vdupq_n_u16(3);
	for (; i + 8 <= GAMATE_WIDTH * GAMATE_HEIGHT; i += 8) {
		uint16x8_t index = vandq_u16(vld1q_u16(frameBuffer + i), pixelMask);
		uint16x8_t color = vdupq_n_u16(palette[0]);
		color = vbslq_u16(vceqq_u16(index, index1), shade1, color);
		color = vbslq_u16(vceqq_u16(index, index2), shade2, color);
		color = vbslq_u16(vceqq_u16(index, index3), shade3, color);
		vst1q_u16(output + i, color);
	}
#endif
	for (; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
		output[i] = palette[frameBuffer[i] & 3];
}

void swkLcdPresentationRender(struct SwkLcdPresentation* presentation,
	const uint16_t* frameBuffer, unsigned machine, uint16_t* output, const uint16_t palette[4]) {
	if (machine >= SWK_PRESENTATION_MACHINES) return;
	if (swkLcdPresentationIsRaw(presentation)) {
		renderRaw(frameBuffer, output, palette);
		presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
		return;
	}
	if (presentation->flickerReduction && presentation->darkenRate == 256 &&
		presentation->fadeRate == 256) {
		for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
			uint8_t pixel = reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3);
			presentation->level[machine][i] = pixel * 256;
			output[i] = palette[pixel];
		}
		presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
		return;
	}
	if (!presentation->flickerReduction) {
		for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
			int target = (frameBuffer[i] & 3) * 256;
			int level = presentation->level[machine][i];
			int rate = target > level ? (int) presentation->darkenRate :
				(int) presentation->fadeRate;
			int step = (target - level) * rate / 256;
			level = presentation->lcdSnap[machine] || !step ? target : level + step;
			presentation->level[machine][i] = (uint16_t) level;
			output[i] = presentation->shades[level];
		}
		presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
		return;
	}
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
		int target = reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3) * 256;
		int level = presentation->level[machine][i];
		int rate = target > level ? (int) presentation->darkenRate :
			(int) presentation->fadeRate;
		int step = (target - level) * rate / 256;
		level = presentation->lcdSnap[machine] || !step ? target : level + step;
		presentation->level[machine][i] = (uint16_t) level;
		output[i] = presentation->shades[level];
	}
	presentation->lcdSnap[machine] = false;
	presentation->flickerSnap[machine] = false;
}
