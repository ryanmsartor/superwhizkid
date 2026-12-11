/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "terminus-font.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern const unsigned char terminusRegularBdf[];
extern const unsigned long terminusRegularBdfSize;
extern const unsigned char terminusBoldBdf[];
extern const unsigned long terminusBoldBdfSize;

enum { ASCII_FIRST = 32, ASCII_LAST = 126, ASCII_GLYPH_COUNT = ASCII_LAST - ASCII_FIRST + 1 };

static uint8_t glyphs[2][ASCII_GLYPH_COUNT][TERMINUS_FONT_HEIGHT];
static bool glyphPresent[2][ASCII_GLYPH_COUNT];
static bool initialized;

static void parseFont(const unsigned char* source, size_t sourceSize, unsigned weight) {
	char* text = malloc(sourceSize + 1);
	if (!text) return;
	memcpy(text, source, sourceSize);
	text[sourceSize] = '\0';
	int ascent = 12;
	int encoding = -1, width = 0, height = 0, xOffset = 0, yOffset = 0;
	uint8_t bitmap[TERMINUS_FONT_HEIGHT] = { 0 };
	unsigned bitmapRow = 0;
	bool inGlyph = false, inBitmap = false;
	char* save = NULL;
	for (char* line = strtok_r(text, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
		line[strcspn(line, "\r")] = '\0';
		if (!strncmp(line, "FONT_ASCENT ", 12)) {
			sscanf(line + 12, "%d", &ascent);
		} else if (!strncmp(line, "STARTCHAR ", 10)) {
			inGlyph = true;
			inBitmap = false;
			encoding = -1;
			memset(bitmap, 0, sizeof(bitmap));
		} else if (inGlyph && !strncmp(line, "ENCODING ", 9)) {
			sscanf(line + 9, "%d", &encoding);
		} else if (inGlyph && !strncmp(line, "BBX ", 4)) {
			sscanf(line + 4, "%d %d %d %d", &width, &height, &xOffset, &yOffset);
		} else if (inGlyph && !strcmp(line, "BITMAP")) {
			inBitmap = true;
			bitmapRow = 0;
		} else if (inGlyph && !strcmp(line, "ENDCHAR")) {
			if (encoding >= ASCII_FIRST && encoding <= ASCII_LAST &&
				width <= TERMINUS_FONT_WIDTH && height <= TERMINUS_FONT_HEIGHT) {
				unsigned index = (unsigned) (encoding - ASCII_FIRST);
				uint8_t* glyph = glyphs[weight][index];
				glyphPresent[weight][index] = true;
				int top = ascent - (yOffset + height);
				for (int row = 0; row < height && row < (int) bitmapRow; ++row) {
					int screenY = top + row;
					if (screenY < 0 || screenY >= TERMINUS_FONT_HEIGHT) continue;
					for (int col = 0; col < width; ++col) {
						int screenX = xOffset + col;
						if (screenX < 0 || screenX >= TERMINUS_FONT_WIDTH) continue;
						if (bitmap[row] & (1u << (7 - col)))
							glyph[screenY] |= (uint8_t) (1u << (7 - screenX));
					}
				}
			}
			inGlyph = inBitmap = false;
		} else if (inGlyph && inBitmap && bitmapRow < TERMINUS_FONT_HEIGHT) {
			char* end = NULL;
			unsigned long bits = strtoul(line, &end, 16);
			if (end != line) bitmap[bitmapRow++] = (uint8_t) bits;
		}
	}
	free(text);
}

void standaloneTerminusFontInit(void) {
	if (initialized) return;
	parseFont(terminusRegularBdf, terminusRegularBdfSize, 0);
	parseFont(terminusBoldBdf, terminusBoldBdfSize, 1);
	for (int c = ASCII_FIRST; c <= ASCII_LAST; ++c) {
		unsigned index = (unsigned) (c - ASCII_FIRST);
		if (!glyphPresent[0][index])
			memcpy(glyphs[0][index], glyphs[0]['?' - ASCII_FIRST], TERMINUS_FONT_HEIGHT);
		if (!glyphPresent[1][index])
			memcpy(glyphs[1][index], glyphs[1]['?' - ASCII_FIRST], TERMINUS_FONT_HEIGHT);
	}
	initialized = true;
}

void standaloneTerminusFontDrawText(SDL_Renderer* renderer, const char* text,
	int x, int y, bool bold, Uint8 r, Uint8 g, Uint8 b) {
	standaloneTerminusFontInit();
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
	unsigned weight = bold ? 1 : 0;
	for (const unsigned char* c = (const unsigned char*) text; *c; ++c, x += TERMINUS_FONT_WIDTH) {
		unsigned index = *c >= ASCII_FIRST && *c <= ASCII_LAST ? *c - ASCII_FIRST : '?' - ASCII_FIRST;
		for (int row = 0; row < TERMINUS_FONT_HEIGHT; ++row) {
			for (int col = 0; col < TERMINUS_FONT_WIDTH; ++col) {
				if (!(glyphs[weight][index][row] & (1u << (7 - col)))) continue;
				SDL_Rect pixel = { x + col, y + row, 1, 1 };
				SDL_RenderFillRect(renderer, &pixel);
			}
		}
	}
}

int standaloneTerminusFontTextWidth(const char* text) {
	return (int) strlen(text) * TERMINUS_FONT_WIDTH;
}
