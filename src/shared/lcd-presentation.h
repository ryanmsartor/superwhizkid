/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_LCD_PRESENTATION_H
#define SUPERWHIZKID_LCD_PRESENTATION_H

#include "gamate/gamate.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { SWK_PRESENTATION_MACHINES = 2, SWK_PRESENTATION_LEVELS = 3 * 256 + 1 };

struct SwkLcdPresentation {
	uint16_t level[SWK_PRESENTATION_MACHINES][GAMATE_WIDTH * GAMATE_HEIGHT];
	uint8_t flickerPixel[SWK_PRESENTATION_MACHINES][GAMATE_WIDTH * GAMATE_HEIGHT];
	uint8_t flickerPending[SWK_PRESENTATION_MACHINES][GAMATE_WIDTH * GAMATE_HEIGHT];
	uint8_t flickerPendingFrames[SWK_PRESENTATION_MACHINES][GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t shades[SWK_PRESENTATION_LEVELS];
	unsigned flickerReduction, darkenRate, fadeRate;
	bool lcdSnap[SWK_PRESENTATION_MACHINES];
	bool flickerSnap[SWK_PRESENTATION_MACHINES];
};

void swkLcdPresentationInit(struct SwkLcdPresentation* presentation);
void swkLcdPresentationSetFilters(struct SwkLcdPresentation* presentation,
	unsigned flickerReduction, unsigned darkenRate, unsigned fadeRate);
bool swkLcdPresentationIsRaw(const struct SwkLcdPresentation* presentation);
void swkLcdPresentationSnap(struct SwkLcdPresentation* presentation, unsigned machine);
void swkLcdPresentationSeedRaw(struct SwkLcdPresentation* presentation, unsigned machine,
	const uint16_t* frameBuffer);
void swkLcdPresentationBuildShades(struct SwkLcdPresentation* presentation,
	const uint16_t palette[4]);
void swkLcdPresentationRender(struct SwkLcdPresentation* presentation,
	const uint16_t* frameBuffer, unsigned machine, uint16_t* output, const uint16_t palette[4]);

#endif
