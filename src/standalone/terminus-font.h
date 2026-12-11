/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_TERMINUS_FONT_H
#define SUPERWHIZKID_STANDALONE_TERMINUS_FONT_H

#include <SDL.h>

#include <stdbool.h>

enum { TERMINUS_FONT_WIDTH = 8, TERMINUS_FONT_HEIGHT = 16 };

void standaloneTerminusFontInit(void);
void standaloneTerminusFontDrawText(SDL_Renderer* renderer, const char* text,
	int x, int y, bool bold, Uint8 r, Uint8 g, Uint8 b);
int standaloneTerminusFontTextWidth(const char* text);

#endif
