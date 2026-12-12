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

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
static void reduceFlickerNeon(struct SwkLcdPresentation* presentation,
	const uint16_t* frameBuffer, unsigned machine) {
	const uint16x8_t pixelMask = vdupq_n_u16(3);
	const uint8x8_t zero = vdup_n_u8(0);
	const uint8x8_t one = vdup_n_u8(1);
	const uint8x8_t reduction = vdup_n_u8((uint8_t) presentation->flickerReduction);
	size_t i = 0;
	for (; i + 8 <= GAMATE_WIDTH * GAMATE_HEIGHT; i += 8) {
		uint8x8_t raw = vmovn_u16(vandq_u16(vld1q_u16(frameBuffer + i), pixelMask));
		uint8_t* pixelHistory = presentation->flickerPixel[machine] + i;
		uint8_t* pendingHistory = presentation->flickerPending[machine] + i;
		uint8_t* countHistory = presentation->flickerPendingFrames[machine] + i;
		if (presentation->flickerSnap[machine]) {
			vst1_u8(pixelHistory, raw);
			vst1_u8(countHistory, zero);
			continue;
		}
		uint8x8_t pixel = vld1_u8(pixelHistory);
		uint8x8_t pending = vld1_u8(pendingHistory);
		uint8x8_t count = vld1_u8(countHistory);
		uint8x8_t rising = vcge_u8(raw, pixel);
		uint8x8_t matching = vand_u8(vcgt_u8(count, zero), vceq_u8(pending, raw));
		uint8x8_t incremented = vadd_u8(count, one);
		uint8x8_t accepted = vand_u8(matching, vcgt_u8(incremented, reduction));
		uint8x8_t changed = vorr_u8(rising, accepted);
		uint8x8_t nextPixel = vbsl_u8(changed, raw, pixel);
		uint8x8_t nextCount = vbsl_u8(vorr_u8(changed, matching), zero, count);
		nextCount = vbsl_u8(vand_u8(matching, vmvn_u8(accepted)), incremented, nextCount);
		uint8x8_t newPending = vmvn_u8(vorr_u8(rising, matching));
		nextCount = vbsl_u8(newPending, one, nextCount);
		vst1_u8(pixelHistory, nextPixel);
		vst1_u8(pendingHistory, vbsl_u8(newPending, raw, pending));
		vst1_u8(countHistory, nextCount);
	}
	for (; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
		reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3);
}
#endif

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

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
static void renderFlickerOutputNeon(struct SwkLcdPresentation* presentation,
	unsigned machine, uint16_t* output, const uint16_t palette[4]) {
	const uint16x8_t index1 = vdupq_n_u16(1);
	const uint16x8_t index2 = vdupq_n_u16(2);
	const uint16x8_t index3 = vdupq_n_u16(3);
	const uint16x8_t shade1 = vdupq_n_u16(palette[1]);
	const uint16x8_t shade2 = vdupq_n_u16(palette[2]);
	const uint16x8_t shade3 = vdupq_n_u16(palette[3]);
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; i += 8) {
		uint16x8_t index = vmovl_u8(vld1_u8(presentation->flickerPixel[machine] + i));
		vst1q_u16(presentation->level[machine] + i, vshlq_n_u16(index, 8));
		uint16x8_t color = vdupq_n_u16(palette[0]);
		color = vbslq_u16(vceqq_u16(index, index1), shade1, color);
		color = vbslq_u16(vceqq_u16(index, index2), shade2, color);
		color = vbslq_u16(vceqq_u16(index, index3), shade3, color);
		vst1q_u16(output + i, color);
	}
}
#endif

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
static void renderGhostingNeon(struct SwkLcdPresentation* presentation,
	const uint16_t* frameBuffer, unsigned machine, uint16_t* output) {
	const uint16x4_t pixelMask = vdup_n_u16(3);
	const uint16x4_t darkenRate = vdup_n_u16((uint16_t) presentation->darkenRate);
	const uint16x4_t fadeRate = vdup_n_u16((uint16_t) presentation->fadeRate);
	const int32x4_t zero = vdupq_n_s32(0);
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; i += 4) {
		uint16x4_t target = vshl_n_u16(vand_u16(vld1_u16(frameBuffer + i), pixelMask), 8);
		uint16x4_t current = vld1_u16(presentation->level[machine] + i);
		uint16x4_t next;
		if (presentation->lcdSnap[machine]) {
			next = target;
		} else {
			uint16x4_t rates = vbsl_u16(vcgt_u16(target, current), darkenRate, fadeRate);
			int16x4_t difference = vreinterpret_s16_u16(vsub_u16(target, current));
			int32x4_t product = vmull_s16(difference, vreinterpret_s16_u16(rates));
			uint32x4_t negative = vcltq_s32(product, zero);
			int32x4_t bias = vbslq_s32(negative, vdupq_n_s32(255), zero);
			int32x4_t step = vshrq_n_s32(vaddq_s32(product, bias), 8);
			int32x4_t oldLevel = vmovl_s16(vreinterpret_s16_u16(current));
			int32x4_t targetLevel = vmovl_s16(vreinterpret_s16_u16(target));
			int32x4_t nextLevel = vbslq_s32(vceqq_s32(step, zero), targetLevel,
				vaddq_s32(oldLevel, step));
			next = vmovn_u32(vreinterpretq_u32_s32(nextLevel));
		}
		vst1_u16(presentation->level[machine] + i, next);
		uint16_t levels[4];
		vst1_u16(levels, next);
		for (unsigned lane = 0; lane < 4; ++lane)
			output[i + lane] = presentation->shades[levels[lane]];
	}
}
#endif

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
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
		if (presentation->flickerReduction <= 254) {
			reduceFlickerNeon(presentation, frameBuffer, machine);
			renderFlickerOutputNeon(presentation, machine, output, palette);
			presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
			return;
		}
#endif
		for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
			uint8_t pixel = reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3);
			presentation->level[machine][i] = pixel * 256;
			output[i] = palette[pixel];
		}
		presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
		return;
	}
	if (!presentation->flickerReduction) {
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
		if (presentation->darkenRate <= 256 && presentation->fadeRate <= 256) {
			renderGhostingNeon(presentation, frameBuffer, machine, output);
			presentation->lcdSnap[machine] = presentation->flickerSnap[machine] = false;
			return;
		}
#endif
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
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
	if (presentation->flickerReduction && presentation->flickerReduction <= 254)
		reduceFlickerNeon(presentation, frameBuffer, machine);
#endif
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
		uint8_t pixel = !presentation->flickerReduction ? frameBuffer[i] & 3 :
			presentation->flickerReduction <= 254 ? presentation->flickerPixel[machine][i] :
			reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3);
#else
		uint8_t pixel = reduceFlickerPixel(presentation, machine, i, frameBuffer[i] & 3);
#endif
		int target = pixel * 256;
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
