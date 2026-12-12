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
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
		frame[i] = (uint16_t) (i & 3);
	swkLcdPresentationRender(&presentation, frame, 0, output, palette);
	for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
		assert(output[i] == palette[frame[i] & 3]);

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

static void referenceDebugBox(uint16_t* output, unsigned x, unsigned y, unsigned width,
	unsigned height, unsigned verticalWrap, uint16_t color) {
	unsigned left = (x - 1) & 0xFF;
	unsigned right = (x + width) & 0xFF;
	unsigned top = (y + verticalWrap - 1) % verticalWrap;
	unsigned bottom = (y + height) % verticalWrap;
	for (unsigned i = 0; i < width + 2; ++i) {
		unsigned px = (x + i - 1) & 0xFF;
		output[top * SWK_DEBUG_FRAMEBUFFER_WIDTH + px] = color;
		output[bottom * SWK_DEBUG_FRAMEBUFFER_WIDTH + px] = color;
	}
	for (unsigned i = 0; i < height; ++i) {
		unsigned py = (y + i) % verticalWrap;
		output[py * SWK_DEBUG_FRAMEBUFFER_WIDTH + left] = color;
		output[py * SWK_DEBUG_FRAMEBUFFER_WIDTH + right] = color;
	}
}

static void referenceDebugRender(const struct Gamate* display, const uint16_t palette[4],
	uint16_t output[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT]) {
	for (unsigned y = 0; y < SWK_DEBUG_FRAMEBUFFER_HEIGHT; ++y) {
		for (unsigned x = 0; x < SWK_DEBUG_FRAMEBUFFER_WIDTH; ++x) {
			unsigned offset = (y * 32 + (x >> 3)) << 1;
			unsigned shift = 7 - (x & 7);
			unsigned plane0 = display->vram[offset] >> shift & 1;
			unsigned plane1 = display->vram[offset + 1] >> shift & 1;
			unsigned shade = display->swapPlanes ? plane1 | plane0 << 1 : plane0 | plane1 << 1;
			output[y * SWK_DEBUG_FRAMEBUFFER_WIDTH + x] = palette[shade];
		}
	}
	unsigned firstLine = 0;
	if (display->window) {
		referenceDebugBox(output, 0, 0xD0, GAMATE_WIDTH, 0x10, 256, 0xFFE0);
		firstLine = 0x10;
	}
	if (display->scrollY < 0xC8) {
		referenceDebugBox(output, display->scrollX, (display->scrollY + firstLine) % 0xC8,
			GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 0xC8, 0xF800);
	} else if (display->scrollY & 8) {
		referenceDebugBox(output, display->scrollX, firstLine,
			GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 256, 0xF800);
	} else {
		unsigned first = display->scrollY & 7;
		unsigned fixedLines = 8 - first;
		if (!firstLine) {
			referenceDebugBox(output, 0, 0xF8 + first, GAMATE_WIDTH, fixedLines, 256, 0xFFE0);
			referenceDebugBox(output, display->scrollX, 0, GAMATE_WIDTH,
				GAMATE_HEIGHT - fixedLines, 256, 0xF800);
		} else {
			referenceDebugBox(output, display->scrollX, firstLine - fixedLines,
				GAMATE_WIDTH, GAMATE_HEIGHT - firstLine, 256, 0xF800);
		}
	}
}

static void testDebugFramebufferAgainstScalarReference(void) {
	static struct Gamate display;
	static uint16_t actual[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT];
	static uint16_t expected[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT];
	static const uint16_t palette[4] = { 0x0000, 0x4A69, 0xA534, 0xFFFF };
	static const uint8_t scrollY[] = { 0x00, 0x07, 0x08, 0xC8, 0xC9, 0xCF, 0xD0, 0xFF };
	uint32_t random = 0xD06B6A7A;
	for (unsigned configuration = 0; configuration < sizeof(scrollY); ++configuration) {
		for (size_t i = 0; i < sizeof(display.vram); ++i) {
			random ^= random << 13;
			random ^= random >> 17;
			random ^= random << 5;
			display.vram[i] = random;
		}
		display.swapPlanes = configuration & 1;
		display.window = configuration & 2;
		display.scrollX = (uint8_t) (configuration * 37);
		display.scrollY = scrollY[configuration];
		swkDebugRenderFullFramebuffer(&display, palette, actual);
		referenceDebugRender(&display, palette, expected);
		assert(!memcmp(actual, expected, sizeof(actual)));
	}
}

int main(void) {
	testTapLatch();
	testPalettes();
	testAudioPresentation();
	testLcdPresentation();
	testLcdNeonAgainstScalarReference();
	testDebugFramebuffer();
	testDebugFramebufferAgainstScalarReference();
	return 0;
}
