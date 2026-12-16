/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_TERMINUS_FONT_H
#define SUPERWHIZKID_STANDALONE_TERMINUS_FONT_H

#include <SDL.h>

#include <stdbool.h>

enum StandaloneTerminusFontSize {
	STANDALONE_TERMINUS_FONT_6X12,
	STANDALONE_TERMINUS_FONT_8X14,
	STANDALONE_TERMINUS_FONT_8X16,
	STANDALONE_TERMINUS_FONT_10X18,
	STANDALONE_TERMINUS_FONT_10X20,
	STANDALONE_TERMINUS_FONT_COUNT
};

void standaloneTerminusFontInit(void);
void standaloneTerminusFontSetSize(enum StandaloneTerminusFontSize size);
enum StandaloneTerminusFontSize standaloneTerminusFontGetSize(void);
int standaloneTerminusFontWidth(void);
int standaloneTerminusFontHeight(void);
void standaloneTerminusFontDrawText(SDL_Renderer* renderer, const char* text,
	int x, int y, bool bold, Uint8 r, Uint8 g, Uint8 b);
int standaloneTerminusFontTextWidth(const char* text);

#endif
