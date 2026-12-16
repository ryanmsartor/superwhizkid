/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_VRAM_MAP_H
#define SUPERWHIZKID_STANDALONE_VRAM_MAP_H

#include "core/gamate.h"

#include <SDL.h>

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* Default 8x16 layout width; use standaloneVramMapWidth() at runtime. */
enum { STANDALONE_VRAM_MAP_WIDTH = 264, STANDALONE_VRAM_SIZE = 0x4000 };
enum StandaloneVramMapHighlight {
	STANDALONE_VRAM_MAP_UNHIGHLIGHTED,
	STANDALONE_VRAM_MAP_SCROLLABLE,
	STANDALONE_VRAM_MAP_FIXED_WINDOW
};

struct StandaloneVramMap {
	bool enabled;
	bool scrollbarDragging;
	int scrollbarDragOffset;
	size_t firstRow;
};

void standaloneVramMapInit(struct StandaloneVramMap* map);
void standaloneVramMapSetEnabled(struct StandaloneVramMap* map, bool enabled);
bool standaloneVramMapIsEnabled(const struct StandaloneVramMap* map);
int standaloneVramMapWidth(void);
bool standaloneVramMapHandleEvent(struct StandaloneVramMap* map, const SDL_Event* event,
	SDL_Rect panel, int mouseX, int mouseY);
size_t standaloneVramMapTotalRows(void);
size_t standaloneVramMapVisibleRows(SDL_Rect panel);
size_t standaloneVramMapMaximumScroll(SDL_Rect panel);
size_t standaloneVramMapFirstRow(const struct StandaloneVramMap* map);
void standaloneVramMapBuildHighlights(const struct Gamate* gamate,
	uint8_t highlights[STANDALONE_VRAM_SIZE]);
void standaloneVramMapDraw(SDL_Renderer* renderer, const struct StandaloneVramMap* map,
	const struct Gamate* gamate, SDL_Rect panel);

#endif
