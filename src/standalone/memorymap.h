/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_MEMORY_MAP_H
#define SUPERWHIZKID_STANDALONE_MEMORY_MAP_H

#include "core/gamate.h"

#include <SDL.h>

#include <stdbool.h>
#include <stddef.h>

/* Default 8x16 layout width; use standaloneMemoryMapWidth() at runtime. */
enum { STANDALONE_MEMORY_MAP_WIDTH = 264 };

struct StandaloneMemoryMap {
	bool enabled;
	bool condensed;
	bool scrollbarDragging;
	int scrollbarDragOffset;
	size_t firstRow;
};

void standaloneMemoryMapInit(struct StandaloneMemoryMap* map);
void standaloneMemoryMapSetEnabled(struct StandaloneMemoryMap* map, bool enabled);
bool standaloneMemoryMapIsEnabled(const struct StandaloneMemoryMap* map);
void standaloneMemoryMapSetCondensed(struct StandaloneMemoryMap* map, bool condensed);
bool standaloneMemoryMapIsCondensed(const struct StandaloneMemoryMap* map);
int standaloneMemoryMapWidth(void);
bool standaloneMemoryMapHandleEvent(struct StandaloneMemoryMap* map, const SDL_Event* event,
	SDL_Rect panel, int mouseX, int mouseY);
size_t standaloneMemoryMapTotalRows(const struct StandaloneMemoryMap* map);
size_t standaloneMemoryMapFirstRow(const struct StandaloneMemoryMap* map);
size_t standaloneMemoryMapVisibleRows(SDL_Rect panel);
size_t standaloneMemoryMapMaximumScroll(const struct StandaloneMemoryMap* map, SDL_Rect panel);
void standaloneMemoryMapDraw(SDL_Renderer* renderer, const struct StandaloneMemoryMap* map,
	const struct Gamate* gamate, SDL_Rect panel);

#endif
