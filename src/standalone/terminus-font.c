/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "terminus-font.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern const unsigned char terminusU12nBdf[];
extern const unsigned long terminusU12nBdfSize;
extern const unsigned char terminusU14nBdf[];
extern const unsigned long terminusU14nBdfSize;
extern const unsigned char terminusU14bBdf[];
extern const unsigned long terminusU14bBdfSize;
extern const unsigned char terminusU16nBdf[];
extern const unsigned long terminusU16nBdfSize;
extern const unsigned char terminusU16bBdf[];
extern const unsigned long terminusU16bBdfSize;
extern const unsigned char terminusU18nBdf[];
extern const unsigned long terminusU18nBdfSize;
extern const unsigned char terminusU18bBdf[];
extern const unsigned long terminusU18bBdfSize;
extern const unsigned char terminusU20nBdf[];
extern const unsigned long terminusU20nBdfSize;
extern const unsigned char terminusU20bBdf[];
extern const unsigned long terminusU20bBdfSize;

enum {
	ASCII_FIRST = 32,
	ASCII_LAST = 126,
	ASCII_GLYPH_COUNT = ASCII_LAST - ASCII_FIRST + 1,
	MAX_FONT_HEIGHT = 20
};

struct FontSource {
	const unsigned char* regular;
	size_t regularSize;
	const unsigned char* bold;
	size_t boldSize;
	int width, height;
};

static struct FontSource fontSources[STANDALONE_TERMINUS_FONT_COUNT] = {
	{ terminusU12nBdf, 0, NULL, 0, 6, 12 },
	{ terminusU14nBdf, 0, terminusU14bBdf, 0, 8, 14 },
	{ terminusU16nBdf, 0, terminusU16bBdf, 0, 8, 16 },
	{ terminusU18nBdf, 0, terminusU18bBdf, 0, 10, 18 },
	{ terminusU20nBdf, 0, terminusU20bBdf, 0, 10, 20 }
};

static uint16_t glyphs[STANDALONE_TERMINUS_FONT_COUNT][2][ASCII_GLYPH_COUNT][MAX_FONT_HEIGHT];
static bool glyphPresent[STANDALONE_TERMINUS_FONT_COUNT][2][ASCII_GLYPH_COUNT];
static bool initialized;
static enum StandaloneTerminusFontSize selectedSize = STANDALONE_TERMINUS_FONT_8X16;

static void parseFont(const unsigned char* source, size_t sourceSize,
	enum StandaloneTerminusFontSize font, unsigned weight) {
	char* text = malloc(sourceSize + 1);
	if (!text) return;
	memcpy(text, source, sourceSize);
	text[sourceSize] = '\0';
	int ascent = fontSources[font].height - 2;
	int encoding = -1, width = 0, height = 0, xOffset = 0, yOffset = 0;
	uint32_t bitmap[MAX_FONT_HEIGHT] = { 0 };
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
				width >= 0 && width <= fontSources[font].width &&
				height >= 0 && height <= fontSources[font].height) {
				unsigned index = (unsigned) (encoding - ASCII_FIRST);
				uint16_t* glyph = glyphs[font][weight][index];
				glyphPresent[font][weight][index] = true;
				int top = ascent - (yOffset + height);
				int paddedWidth = ((width + 7) / 8) * 8;
				for (int row = 0; row < height && row < (int) bitmapRow; ++row) {
					int screenY = top + row;
					if (screenY < 0 || screenY >= fontSources[font].height) continue;
					for (int col = 0; col < width; ++col) {
						int screenX = xOffset + col;
						if (screenX < 0 || screenX >= fontSources[font].width) continue;
						if (bitmap[row] & (1u << (paddedWidth - 1 - col)))
							glyph[screenY] |= (uint16_t) (1u << screenX);
					}
				}
			}
			inGlyph = inBitmap = false;
		} else if (inGlyph && inBitmap && bitmapRow < MAX_FONT_HEIGHT) {
			char* end = NULL;
			unsigned long bits = strtoul(line, &end, 16);
			if (end != line) bitmap[bitmapRow++] = (uint32_t) bits;
		}
	}
	free(text);
}

void standaloneTerminusFontInit(void) {
	if (initialized) return;
	fontSources[STANDALONE_TERMINUS_FONT_6X12].regularSize = terminusU12nBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_8X14].regularSize = terminusU14nBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_8X14].boldSize = terminusU14bBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_8X16].regularSize = terminusU16nBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_8X16].boldSize = terminusU16bBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_10X18].regularSize = terminusU18nBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_10X18].boldSize = terminusU18bBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_10X20].regularSize = terminusU20nBdfSize;
	fontSources[STANDALONE_TERMINUS_FONT_10X20].boldSize = terminusU20bBdfSize;
	for (int font = 0; font < STANDALONE_TERMINUS_FONT_COUNT; ++font) {
		const struct FontSource* source = &fontSources[font];
		parseFont(source->regular, source->regularSize, (enum StandaloneTerminusFontSize) font, 0);
		if (source->bold)
			parseFont(source->bold, source->boldSize, (enum StandaloneTerminusFontSize) font, 1);
		for (int c = ASCII_FIRST; c <= ASCII_LAST; ++c) {
			unsigned index = (unsigned) (c - ASCII_FIRST);
			if (!glyphPresent[font][0][index])
				memcpy(glyphs[font][0][index], glyphs[font][0]['?' - ASCII_FIRST],
					MAX_FONT_HEIGHT * sizeof(uint16_t));
			if (!source->bold || !glyphPresent[font][1][index])
				memcpy(glyphs[font][1][index], source->bold ?
					glyphs[font][1]['?' - ASCII_FIRST] : glyphs[font][0][index],
					MAX_FONT_HEIGHT * sizeof(uint16_t));
		}
	}
	initialized = true;
}

void standaloneTerminusFontSetSize(enum StandaloneTerminusFontSize size) {
	if (size >= 0 && size < STANDALONE_TERMINUS_FONT_COUNT)
		selectedSize = size;
}

enum StandaloneTerminusFontSize standaloneTerminusFontGetSize(void) {
	return selectedSize;
}

int standaloneTerminusFontWidth(void) {
	return fontSources[selectedSize].width;
}

int standaloneTerminusFontHeight(void) {
	return fontSources[selectedSize].height;
}

void standaloneTerminusFontDrawText(SDL_Renderer* renderer, const char* text,
	int x, int y, bool bold, Uint8 r, Uint8 g, Uint8 b) {
	standaloneTerminusFontInit();
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
	unsigned font = (unsigned) selectedSize;
	unsigned weight = bold && fontSources[font].bold ? 1 : 0;
	int width = fontSources[font].width;
	int height = fontSources[font].height;
	for (const unsigned char* c = (const unsigned char*) text; *c; ++c, x += width) {
		unsigned index = *c >= ASCII_FIRST && *c <= ASCII_LAST ? *c - ASCII_FIRST : '?' - ASCII_FIRST;
		for (int row = 0; row < height; ++row) {
			for (int col = 0; col < width; ++col) {
				if (!(glyphs[font][weight][index][row] & (1u << col))) continue;
				SDL_Rect pixel = { x + col, y + row, 1, 1 };
				SDL_RenderFillRect(renderer, &pixel);
			}
		}
	}
}

int standaloneTerminusFontTextWidth(const char* text) {
	return (int) strlen(text) * standaloneTerminusFontWidth();
}
