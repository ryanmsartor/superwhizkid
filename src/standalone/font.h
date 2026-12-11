/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_FONT_H
#define SUPERWHIZKID_STANDALONE_FONT_H

#include <SDL.h>

enum { STANDALONE_FONT_SCALE = 2 };

int standaloneFontTextWidth(const char* text);
void standaloneFontDrawText(SDL_Renderer* renderer, const char* text, int x, int y,
	Uint8 r, Uint8 g, Uint8 b);
void standaloneFontDrawTextAlpha(SDL_Renderer* renderer, const char* text, int x, int y,
	Uint8 r, Uint8 g, Uint8 b, Uint8 alpha);

#endif
