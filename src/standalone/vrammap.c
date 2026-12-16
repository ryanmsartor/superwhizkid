/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "vrammap.h"
#include "terminus-font.h"

#include <stdio.h>
#include <string.h>

enum {
	MAP_PADDING = 8,
	MAP_BYTES_PER_ROW = 8,
	MAP_SCROLLBAR_WIDTH = 8,
	MAP_SCROLLBAR_GAP = 2,
	MAP_CONTENT_SCROLLBAR_GAP = 14,
	MAP_SCROLLBAR_MIN_THUMB = 18
};

#define MAP_TITLE_HEIGHT (standaloneTerminusFontHeight() + 6)
#define MAP_ROW_HEIGHT (standaloneTerminusFontHeight() + 2)

static void setColor(SDL_Renderer* renderer, Uint8 red, Uint8 green, Uint8 blue) {
	SDL_SetRenderDrawColor(renderer, red, green, blue, 255);
}

static SDL_Rect scrollbarTrack(SDL_Rect panel) {
	return (SDL_Rect) { panel.x + panel.w - MAP_SCROLLBAR_WIDTH - MAP_SCROLLBAR_GAP - 2,
		panel.y + MAP_TITLE_HEIGHT + 2, MAP_SCROLLBAR_WIDTH,
		panel.h - MAP_TITLE_HEIGHT - 4 };
}

size_t standaloneVramMapTotalRows(void) {
	return STANDALONE_VRAM_SIZE / MAP_BYTES_PER_ROW;
}

size_t standaloneVramMapVisibleRows(SDL_Rect panel) {
	int dataHeight = panel.h - MAP_TITLE_HEIGHT - MAP_ROW_HEIGHT;
	return dataHeight > 0 ? (size_t) dataHeight / MAP_ROW_HEIGHT : 0;
}

size_t standaloneVramMapMaximumScroll(SDL_Rect panel) {
	size_t total = standaloneVramMapTotalRows();
	size_t visible = standaloneVramMapVisibleRows(panel);
	return total > visible ? total - visible : 0;
}

size_t standaloneVramMapFirstRow(const struct StandaloneVramMap* map) {
	return map->firstRow;
}

static SDL_Rect scrollbarThumb(const struct StandaloneVramMap* map, SDL_Rect panel) {
	SDL_Rect track = scrollbarTrack(panel);
	if (track.h <= 0) return (SDL_Rect) { track.x, track.y, track.w, 0 };
	size_t total = standaloneVramMapTotalRows();
	size_t visible = standaloneVramMapVisibleRows(panel);
	int height = (int) ((uint64_t) track.h * visible / total);
	if (height < MAP_SCROLLBAR_MIN_THUMB) height = MAP_SCROLLBAR_MIN_THUMB;
	if (height > track.h) height = track.h;
	size_t maximum = standaloneVramMapMaximumScroll(panel);
	size_t first = map->firstRow > maximum ? maximum : map->firstRow;
	int travel = track.h - height;
	int offset = maximum ? (int) ((uint64_t) travel * first / maximum) : 0;
	return (SDL_Rect) { track.x, track.y + offset, track.w, height };
}

static void clampScroll(struct StandaloneVramMap* map, SDL_Rect panel) {
	size_t maximum = standaloneVramMapMaximumScroll(panel);
	if (map->firstRow > maximum) map->firstRow = maximum;
}

static void scrollThumbToY(struct StandaloneVramMap* map, int y, SDL_Rect panel) {
	SDL_Rect track = scrollbarTrack(panel);
	SDL_Rect thumb = scrollbarThumb(map, panel);
	int travel = track.h - thumb.h;
	if (travel <= 0) {
		map->firstRow = 0;
		return;
	}
	int offset = y - map->scrollbarDragOffset - track.y;
	if (offset < 0) offset = 0;
	if (offset > travel) offset = travel;
	size_t maximum = standaloneVramMapMaximumScroll(panel);
	map->firstRow = (size_t) ((uint64_t) maximum * (unsigned) offset / (unsigned) travel);
}

void standaloneVramMapInit(struct StandaloneVramMap* map) {
	map->enabled = false;
	map->scrollbarDragging = false;
	map->scrollbarDragOffset = 0;
	map->firstRow = 0;
}

void standaloneVramMapSetEnabled(struct StandaloneVramMap* map, bool enabled) {
	map->enabled = enabled;
	if (!enabled) {
		map->firstRow = 0;
		map->scrollbarDragging = false;
	}
}

bool standaloneVramMapIsEnabled(const struct StandaloneVramMap* map) {
	return map->enabled;
}

int standaloneVramMapWidth(void) {
	return 29 * standaloneTerminusFontWidth() + 2 * MAP_PADDING +
		MAP_CONTENT_SCROLLBAR_GAP + 2;
}

static void scrollBy(struct StandaloneVramMap* map, int64_t amount, SDL_Rect panel) {
	size_t maximum = standaloneVramMapMaximumScroll(panel);
	if (amount < 0) {
		uint64_t backward = (uint64_t) -amount;
		map->firstRow = backward > map->firstRow ? 0 : map->firstRow - (size_t) backward;
	} else {
		size_t forward = (uint64_t) amount > SIZE_MAX ? SIZE_MAX : (size_t) amount;
		map->firstRow = forward > maximum - (map->firstRow > maximum ? maximum : map->firstRow) ?
			maximum : map->firstRow + forward;
	}
	clampScroll(map, panel);
}

bool standaloneVramMapHandleEvent(struct StandaloneVramMap* map, const SDL_Event* event,
	SDL_Rect panel, int mouseX, int mouseY) {
	if (!map->enabled) return false;
	if (event->type == SDL_MOUSEBUTTONUP && event->button.button == SDL_BUTTON_LEFT &&
		map->scrollbarDragging) {
		map->scrollbarDragging = false;
		return true;
	}
	if (event->type == SDL_MOUSEMOTION && map->scrollbarDragging) {
		scrollThumbToY(map, event->motion.y, panel);
		return true;
	}
	if (event->type == SDL_MOUSEBUTTONDOWN && event->button.button == SDL_BUTTON_LEFT) {
		SDL_Rect track = scrollbarTrack(panel);
		if (event->button.x >= track.x - MAP_SCROLLBAR_GAP &&
			event->button.x < track.x + track.w + MAP_SCROLLBAR_GAP &&
			event->button.y >= track.y && event->button.y < track.y + track.h) {
			SDL_Rect thumb = scrollbarThumb(map, panel);
			map->scrollbarDragging = true;
			if (event->button.y >= thumb.y && event->button.y < thumb.y + thumb.h)
				map->scrollbarDragOffset = event->button.y - thumb.y;
			else {
				map->scrollbarDragOffset = thumb.h / 2;
				scrollThumbToY(map, event->button.y, panel);
			}
			return true;
		}
	}
	if (mouseX < panel.x || mouseX >= panel.x + panel.w ||
		mouseY < panel.y || mouseY >= panel.y + panel.h) return false;
	if (event->type == SDL_MOUSEWHEEL) {
		int direction = event->wheel.y;
		if (event->wheel.direction == SDL_MOUSEWHEEL_FLIPPED) direction = -direction;
		scrollBy(map, -(int64_t) direction * 3, panel);
		return true;
	}
	if (event->type != SDL_KEYDOWN || event->key.repeat) return false;
	size_t page = standaloneVramMapVisibleRows(panel);
	if (!page) page = 1;
	switch (event->key.keysym.sym) {
	case SDLK_PAGEUP: scrollBy(map, -(int64_t) page, panel); return true;
	case SDLK_PAGEDOWN: scrollBy(map, (int64_t) page, panel); return true;
	case SDLK_HOME: map->firstRow = 0; return true;
	case SDLK_END: map->firstRow = standaloneVramMapMaximumScroll(panel); return true;
	default: return false;
	}
}

void standaloneVramMapBuildHighlights(const struct Gamate* gamate,
	uint8_t highlights[STANDALONE_VRAM_SIZE]) {
	memset(highlights, STANDALONE_VRAM_MAP_UNHIGHLIGHTED, STANDALONE_VRAM_SIZE);
	for (unsigned line = 0; line < GAMATE_HEIGHT; ++line) {
		uint8_t sourceX, sourceY;
		bool fixedWindow;
		if (!gamateDisplaySourcePosition(gamate, line, &sourceX, &sourceY, &fixedWindow)) continue;
		uint8_t highlight = fixedWindow ? STANDALONE_VRAM_MAP_FIXED_WINDOW :
			STANDALONE_VRAM_MAP_SCROLLABLE;
		for (unsigned x = 0; x < GAMATE_WIDTH; ++x) {
			unsigned sourcePixelX = (sourceX + x) & 0xFF;
			size_t logicalAddress = (size_t) sourceY * 0x20 + (sourcePixelX >> 3);
			size_t physicalAddress = logicalAddress << 1;
			for (unsigned plane = 0; plane < 2; ++plane) {
				size_t address = physicalAddress | plane;
				if (highlight == STANDALONE_VRAM_MAP_FIXED_WINDOW ||
					highlights[address] != STANDALONE_VRAM_MAP_FIXED_WINDOW)
					highlights[address] = highlight;
			}
		}
	}
}

void standaloneVramMapDraw(SDL_Renderer* renderer, const struct StandaloneVramMap* map,
	const struct Gamate* gamate, SDL_Rect panel) {
	if (!map->enabled || panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	uint8_t highlights[STANDALONE_VRAM_SIZE];
	standaloneVramMapBuildHighlights(gamate, highlights);
	setColor(renderer, 27, 32, 41);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 87, 99, 116);
	SDL_RenderDrawRect(renderer, &panel);
	SDL_Rect title = { panel.x + 1, panel.y + 1, panel.w - 2, MAP_TITLE_HEIGHT - 1 };
	setColor(renderer, 31, 37, 48);
	SDL_RenderFillRect(renderer, &title);
	standaloneTerminusFontDrawText(renderer, "VRAM MAP", panel.x + MAP_PADDING,
		panel.y + 3, true, 241, 244, 249);
	SDL_Rect divider = { panel.x + 1, panel.y + MAP_TITLE_HEIGHT, panel.w - 2, 1 };
	setColor(renderer, 87, 99, 116);
	SDL_RenderFillRect(renderer, &divider);

	SDL_Rect content = { panel.x + 1, panel.y + MAP_TITLE_HEIGHT,
		panel.w - 2 - MAP_CONTENT_SCROLLBAR_GAP, panel.h - MAP_TITLE_HEIGHT - 1 };
	setColor(renderer, 42, 48, 59);
	SDL_RenderFillRect(renderer, &content);
	SDL_Rect section = { content.x, content.y, content.w, MAP_ROW_HEIGHT };
	setColor(renderer, 40, 61, 73);
	SDL_RenderFillRect(renderer, &section);
	standaloneTerminusFontDrawText(renderer, "VRAM [0000-3FFF]",
		panel.x + MAP_PADDING, section.y + 1, true, 244, 239, 216);

	struct StandaloneVramMap bounded = *map;
	clampScroll(&bounded, panel);
	size_t visible = standaloneVramMapVisibleRows(panel);
	for (size_t row = 0; row < visible && bounded.firstRow + row < standaloneVramMapTotalRows(); ++row) {
		uint16_t address = (uint16_t) ((bounded.firstRow + row) * MAP_BYTES_PER_ROW);
		int y = panel.y + MAP_TITLE_HEIGHT + MAP_ROW_HEIGHT + (int) row * MAP_ROW_HEIGHT;
		SDL_Rect line = { content.x, y, content.w, MAP_ROW_HEIGHT };
		setColor(renderer, 27, 32, 41);
		SDL_RenderFillRect(renderer, &line);
		char prefix[8];
		snprintf(prefix, sizeof(prefix), "%04X:", address);
		standaloneTerminusFontDrawText(renderer, prefix, panel.x + MAP_PADDING,
			y + 1, false, 229, 234, 240);
		for (unsigned i = 0; i < MAP_BYTES_PER_ROW; ++i) {
			unsigned byteAddress = address + i;
			int x = panel.x + MAP_PADDING + 6 * standaloneTerminusFontWidth() +
				(int) i * 3 * standaloneTerminusFontWidth();
			Uint8 red = 0, green = 0, blue = 0;
			if (highlights[byteAddress] == STANDALONE_VRAM_MAP_SCROLLABLE) {
				red = 154; green = 34; blue = 40;
			} else if (highlights[byteAddress] == STANDALONE_VRAM_MAP_FIXED_WINDOW) {
				red = 125; green = 95; blue = 0;
			}
			if (red || green || blue) {
				SDL_Rect cell = { x, y, 2 * standaloneTerminusFontWidth(), MAP_ROW_HEIGHT };
				setColor(renderer, red, green, blue);
				SDL_RenderFillRect(renderer, &cell);
			}
			char value[3];
			snprintf(value, sizeof(value), "%02X", gamate->vram[byteAddress]);
			standaloneTerminusFontDrawText(renderer, value, x, y + 1,
				false, 229, 234, 240);
		}
	}

	SDL_Rect track = scrollbarTrack(panel);
	if (track.w > 0 && track.h > 0) {
		setColor(renderer, 21, 25, 32);
		SDL_RenderFillRect(renderer, &track);
		SDL_Rect thumb = scrollbarThumb(&bounded, panel);
		setColor(renderer, 205, 211, 220);
		SDL_RenderFillRect(renderer, &thumb);
		setColor(renderer, 242, 245, 249);
		SDL_RenderDrawRect(renderer, &thumb);
	}
}
