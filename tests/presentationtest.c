/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "audio-presentation.h"
#include "core/gamate.h"
#include "debug-presentation.h"
#include "input-presentation.h"
#include "lcd-presentation.h"
#include "palette.h"

#include <assert.h>
#include <string.h>

static void testTapLatch(void) {
	struct SwkTapLatch latch;
	swkTapLatchReset(&latch);
	assert(latch.pendingPresses == 0);
	assert(swkTapLatchApply(&latch, 0xFF) == 0xFF);
	assert(swkTapLatchApply(&latch, 0xEF) == 0xEF);
	assert(latch.pendingPresses == 0x10);
	assert(swkTapLatchApply(&latch, 0xFF) == 0xEF);
	swkTapLatchReset(&latch);
	assert(swkTapLatchApply(&latch, 0xFF) == 0xFF);
}

static void testPalettes(void) {
	static const uint8_t check[] = "123456789";
	assert(swkCartridgeCrc32(check, sizeof(check) - 1) == 0xCBF43926);
	const struct AutoProfile* profile = (const struct AutoProfile*) 1;
	const uint16_t* original = swkSelectPalette(SWK_PALETTE_ORIGINAL, NULL, 0, &profile);
	assert(original && profile == NULL);
	assert(swkSelectPalette(SWK_PALETTE_AUTO, NULL, 0x12345678, &profile) == original);
	assert(profile == NULL);
	assert(swkSelectPalette(SWK_PALETTE_CUSTOM, NULL, 0, NULL) == original);
	const uint16_t custom[5] = { 0xFFFF, 0xAAAA, 0x5555, 0x0000, 0xF800 };
	assert(swkSelectPalette(SWK_PALETTE_CUSTOM, custom, 0, NULL) == custom);

	uint16_t output[4];
	swkBuildContrastPalette(custom, 0, output);
	assert(output[0] == custom[0] && output[1] == custom[1] &&
		output[2] == custom[2] && output[3] == custom[3]);
	swkBuildContrastPalette(custom, 8, output);
	assert(output[0] == custom[0] && output[1] == custom[1] &&
		output[2] == custom[2] && output[3] == custom[3]);
	swkBuildContrastPalette(custom, 16, output);
	assert(output[0] == custom[0] && output[1] == custom[4] &&
		output[2] == custom[4] && output[3] == custom[4]);
	swkBuildContrastPalette(custom, 17, output);
	assert(output[0] == custom[0] && output[1] == custom[1] && output[2] == custom[2]);
}

static void testAudioPresentation(void) {
	struct SwkAudioPresentation presentation;
	swkAudioPresentationInit(&presentation);
	int16_t samples[] = { 100, 300, -1000, -2001 };
	int16_t original[4];
	memcpy(original, samples, sizeof(samples));
	swkAudioPresentationRender(&presentation, samples, 2, SWK_AUDIO_OUTPUT_STEREO);
	assert(!memcmp(samples, original, sizeof(samples)));
	assert(presentation.speakerBass == 0);

	swkAudioPresentationRender(&presentation, samples, 2, SWK_AUDIO_OUTPUT_MONO);
	assert(samples[0] == 200 && samples[1] == 200);
	assert(samples[2] == -1500 && samples[3] == -1500);

	int16_t speakerSamples[] = { 30000, 30000, -30000, -30000 };
	swkAudioPresentationReset(&presentation);
	swkAudioPresentationRender(&presentation, speakerSamples, 2, SWK_AUDIO_OUTPUT_SPEAKER);
	assert(speakerSamples[0] == speakerSamples[1]);
	assert(speakerSamples[2] == speakerSamples[3]);
	assert(speakerSamples[0] < 30000 && speakerSamples[2] > -30000);
	assert(presentation.speakerBass != 0);
	swkAudioPresentationReset(&presentation);
	assert(presentation.speakerBass == 0 && presentation.speakerTreble[0] == 0 &&
		presentation.speakerTreble[1] == 0);
}

static void testLcdPresentation(void) {
	struct SwkLcdPresentation presentation;
	static uint16_t frame[GAMATE_WIDTH * GAMATE_HEIGHT];
	static uint16_t output[GAMATE_WIDTH * GAMATE_HEIGHT];
	static const uint16_t palette[4] = { 0x0000, 0xFFFF, 0x7BEF, 0xF800 };
	swkLcdPresentationInit(&presentation);
	assert(swkLcdPresentationIsRaw(&presentation));
	swkLcdPresentationBuildShades(&presentation, palette);
	frame[0] = 1;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(output[0] == palette[1]);
	assert(!presentation.lcdSnap[0] && !presentation.flickerSnap[0]);

	swkLcdPresentationSetFilters(&presentation, 0, 128, 128);
	assert(!swkLcdPresentationIsRaw(&presentation));
	swkLcdPresentationSnap(&presentation, 0);
	frame[0] = 0;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(presentation.level[0][0] == 0);
	frame[0] = 1;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(presentation.level[0][0] == 128);
	frame[0] = 3;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(presentation.level[0][0] == 448);
	assert(output[0] == presentation.shades[448]);

	swkLcdPresentationSnap(&presentation, 1);
	assert(presentation.lcdSnap[1] && presentation.flickerSnap[1]);
	frame[0] = 2;
	swkLcdPresentationSeedRaw(&presentation, 1, frame);
	assert(presentation.level[1][0] == 512 && presentation.flickerPixel[1][0] == 2);
	assert(!presentation.lcdSnap[1] && !presentation.flickerSnap[1]);

	swkLcdPresentationInit(&presentation);
	swkLcdPresentationBuildShades(&presentation, palette);
	swkLcdPresentationSetFilters(&presentation, 2, 256, 256);
	frame[0] = 3;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(output[0] == palette[3]);
	frame[0] = 1;
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(output[0] == palette[3]);
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(output[0] == palette[3]);
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	assert(output[0] == palette[1]);
}

static uint8_t referenceReduceFlicker(struct SwkLcdPresentation* presentation,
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

static void referenceLcdRender(struct SwkLcdPresentation* presentation,
	const uint16_t* frame, uint16_t* output, const uint16_t palette[4]) {
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
		uint8_t pixel = presentation->flickerReduction ?
			referenceReduceFlicker(presentation, 0, i, frame[i] & 3) : frame[i] & 3;
		if (presentation->flickerReduction && presentation->darkenRate == 256 &&
			presentation->fadeRate == 256) {
			presentation->level[0][i] = pixel * 256;
			output[i] = palette[pixel];
			continue;
		}
		int target = pixel * 256;
		int level = presentation->level[0][i];
		int rate = target > level ? (int) presentation->darkenRate :
			(int) presentation->fadeRate;
		int step = (target - level) * rate / 256;
		level = presentation->lcdSnap[0] || !step ? target : level + step;
		presentation->level[0][i] = (uint16_t) level;
		output[i] = presentation->shades[level];
	}
	presentation->lcdSnap[0] = false;
	presentation->flickerSnap[0] = false;
}

static void testLcdNeonAgainstScalarReference(void) {
	static struct SwkLcdPresentation actual, expected;
	static uint16_t frame[GAMATE_WIDTH * GAMATE_HEIGHT];
	static uint16_t actualOutput[GAMATE_WIDTH * GAMATE_HEIGHT];
	static uint16_t expectedOutput[GAMATE_WIDTH * GAMATE_HEIGHT];
	static const uint16_t palette[4] = { 0x0000, 0xFFFF, 0x7BEF, 0xF800 };
	static const unsigned filters[][3] = {
		{ 0, 224, 184 }, { 2, 256, 256 }, { 2, 224, 184 }
	};
	uint32_t random = 0xA51CE55D;
	for (size_t mode = 0; mode < sizeof(filters) / sizeof(*filters); ++mode) {
		swkLcdPresentationInit(&actual);
		swkLcdPresentationInit(&expected);
		swkLcdPresentationBuildShades(&actual, palette);
		swkLcdPresentationBuildShades(&expected, palette);
		swkLcdPresentationSetFilters(&actual, filters[mode][0], filters[mode][1], filters[mode][2]);
		swkLcdPresentationSetFilters(&expected, filters[mode][0], filters[mode][1], filters[mode][2]);
		for (unsigned frameNumber = 0; frameNumber < 64; ++frameNumber) {
			for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i) {
				random ^= random << 13;
				random ^= random >> 17;
				random ^= random << 5;
				frame[i] = random & 3;
			}
			swkLcdPresentationRender(&actual, frame, 0, actualOutput, palette);
			referenceLcdRender(&expected, frame, expectedOutput, palette);
			assert(!memcmp(actualOutput, expectedOutput, sizeof(actualOutput)));
			assert(!memcmp(&actual, &expected, sizeof(actual)));
		}
	}
}

static void testDebugFramebuffer(void) {
	struct Gamate display = { 0 };
	uint16_t output[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT];
	static const uint16_t palette[4] = { 0x1000, 0x2000, 0x3000, 0x4000 };
	display.vram[0] = 0x80;
	swkDebugRenderFullFramebuffer(&display, palette, output);
	assert(output[0] == palette[1]);
	assert(output[10 * SWK_DEBUG_FRAMEBUFFER_WIDTH + 10] == palette[0]);
	display.swapPlanes = true;
	display.vram[0] = 0x00;
	display.vram[1] = 0x80;
	swkDebugRenderFullFramebuffer(&display, palette, output);
	assert(output[0] == palette[1]);
}

int main(void) {
	testTapLatch();
	testPalettes();
	testAudioPresentation();
	testLcdPresentation();
	testLcdNeonAgainstScalarReference();
	testDebugFramebuffer();
	return 0;
}
