/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "memorymap.h"
#include "terminus-font.h"

#include <stdio.h>
#include <string.h>

enum { MAP_TITLE_HEIGHT = 22, MAP_ROW_HEIGHT = 18, MAP_PADDING = 8, MAP_BYTES_PER_ROW = 8 };

struct MemorySection {
	uint32_t start, end;
	const char* label;
	Uint8 red, green, blue;
};

static const struct MemorySection sections[] = {
	{ 0x0000, 0x2000, "RAM [0000-1FFF]", 39, 52, 66 },
	{ 0x2000, 0x4000, "SYSTEM [2000-3FFF]", 49, 47, 64 },
	{ 0x4000, 0x5000, "I/O [4000-4FFF]", 40, 60, 54 },
	{ 0x5000, 0x6000, "VIDEO/UART [5000-5FFF]", 67, 54, 40 },
	{ 0x6000, 0xE000, "CARTRIDGE [6000-DFFF]", 40, 54, 74 },
	{ 0xE000, 0x10000, "BIOS [E000-FFFF]", 66, 45, 55 }
};

static void setColor(SDL_Renderer* renderer, Uint8 red, Uint8 green, Uint8 blue) {
	SDL_SetRenderDrawColor(renderer, red, green, blue, 255);
}

static size_t sectionRows(const struct MemorySection* section) {
	return (section->end - section->start) / MAP_BYTES_PER_ROW;
}

size_t standaloneMemoryMapTotalRows(void) {
	size_t rows = 0;
	for (size_t i = 0; i < sizeof(sections) / sizeof(*sections); ++i)
		rows += 1 + sectionRows(&sections[i]);
	return rows;
}

size_t standaloneMemoryMapFirstRow(const struct StandaloneMemoryMap* map) {
	return map->firstRow;
}

size_t standaloneMemoryMapVisibleRows(SDL_Rect panel) {
	if (panel.h <= MAP_TITLE_HEIGHT) return 0;
	return (size_t) (panel.h - MAP_TITLE_HEIGHT) / MAP_ROW_HEIGHT;
}

size_t standaloneMemoryMapMaximumScroll(SDL_Rect panel) {
	size_t visible = standaloneMemoryMapVisibleRows(panel);
	return standaloneMemoryMapTotalRows() > visible ? standaloneMemoryMapTotalRows() - visible : 0;
}

static void clampScroll(struct StandaloneMemoryMap* map, SDL_Rect panel) {
	size_t maximum = standaloneMemoryMapMaximumScroll(panel);
	if (map->firstRow > maximum) map->firstRow = maximum;
}

void standaloneMemoryMapInit(struct StandaloneMemoryMap* map) {
	map->enabled = false;
	map->firstRow = 0;
}

void standaloneMemoryMapSetEnabled(struct StandaloneMemoryMap* map, bool enabled) {
	map->enabled = enabled;
	if (!enabled) map->firstRow = 0;
}

bool standaloneMemoryMapIsEnabled(const struct StandaloneMemoryMap* map) {
	return map->enabled;
}

static void scrollBy(struct StandaloneMemoryMap* map, int64_t amount, SDL_Rect panel) {
	size_t maximum = standaloneMemoryMapMaximumScroll(panel);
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

bool standaloneMemoryMapHandleEvent(struct StandaloneMemoryMap* map, const SDL_Event* event,
	SDL_Rect panel, int mouseX, int mouseY) {
	if (!map->enabled || mouseX < panel.x || mouseX >= panel.x + panel.w ||
		mouseY < panel.y || mouseY >= panel.y + panel.h) return false;
	if (event->type == SDL_MOUSEWHEEL) {
		int direction = event->wheel.y;
		if (event->wheel.direction == SDL_MOUSEWHEEL_FLIPPED) direction = -direction;
		int64_t delta = (int64_t) direction * 3;
		scrollBy(map, -delta, panel);
		return true;
	}
	if (event->type != SDL_KEYDOWN || event->key.repeat) return false;
	size_t page = standaloneMemoryMapVisibleRows(panel);
	if (!page) page = 1;
	switch (event->key.keysym.sym) {
	case SDLK_PAGEUP: scrollBy(map, -(int64_t) page, panel); return true;
	case SDLK_PAGEDOWN: scrollBy(map, (int64_t) page, panel); return true;
	case SDLK_HOME: map->firstRow = 0; return true;
	case SDLK_END: map->firstRow = standaloneMemoryMapMaximumScroll(panel); return true;
	default: return false;
	}
}

static void drawDataRow(SDL_Renderer* renderer, const struct Gamate* gamate,
	const struct MemorySection* section, uint16_t address, SDL_Rect line) {
	setColor(renderer, section->red, section->green, section->blue);
	SDL_RenderFillRect(renderer, &line);
	char text[64];
	int offset = snprintf(text, sizeof(text), "%04X: ", address);
	for (unsigned i = 0; i < MAP_BYTES_PER_ROW && offset > 0 &&
		(size_t) offset + 4 < sizeof(text); ++i) {
		int written = snprintf(text + offset, sizeof(text) - (size_t) offset,
			"%02X%s", gamatePeek(gamate, (uint16_t) (address + i)),
			i + 1 == MAP_BYTES_PER_ROW ? "" : " ");
		if (written < 0) return;
		offset += written;
	}
	standaloneTerminusFontDrawText(renderer, text, line.x + MAP_PADDING,
		line.y + 1, false, 229, 234, 240);
}

void standaloneMemoryMapDraw(SDL_Renderer* renderer, const struct StandaloneMemoryMap* map,
	const struct Gamate* gamate, SDL_Rect panel) {
	if (!map->enabled || panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	setColor(renderer, 27, 32, 41);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 87, 99, 116);
	SDL_RenderDrawRect(renderer, &panel);
	SDL_Rect titleBar = { panel.x + 1, panel.y + 1, panel.w - 2, MAP_TITLE_HEIGHT - 1 };
	setColor(renderer, 31, 37, 48);
	SDL_RenderFillRect(renderer, &titleBar);
	standaloneTerminusFontDrawText(renderer, "CPU MEMORY MAP", panel.x + MAP_PADDING,
		panel.y + 3, true, 241, 244, 249);
	SDL_Rect divider = { panel.x + 1, panel.y + MAP_TITLE_HEIGHT, panel.w - 2, 1 };
	setColor(renderer, 87, 99, 116);
	SDL_RenderFillRect(renderer, &divider);

	struct StandaloneMemoryMap bounded = *map;
	clampScroll(&bounded, panel);
	size_t visible = standaloneMemoryMapVisibleRows(panel);
	size_t lineIndex = 0;
	int y = panel.y + MAP_TITLE_HEIGHT;
	for (size_t sectionIndex = 0; sectionIndex < sizeof(sections) / sizeof(*sections) &&
		lineIndex < bounded.firstRow + visible; ++sectionIndex) {
		const struct MemorySection* section = &sections[sectionIndex];
		if (lineIndex >= bounded.firstRow) {
			SDL_Rect line = { panel.x + 1, y, panel.w - 2, MAP_ROW_HEIGHT };
			setColor(renderer, section->red, section->green, section->blue);
			SDL_RenderFillRect(renderer, &line);
			standaloneTerminusFontDrawText(renderer, section->label,
				panel.x + MAP_PADDING, y + 1, true, 244, 239, 216);
			y += MAP_ROW_HEIGHT;
		}
		lineIndex++;
		for (size_t row = 0; row < sectionRows(section) &&
			lineIndex < bounded.firstRow + visible; ++row, ++lineIndex) {
			if (lineIndex < bounded.firstRow) continue;
			SDL_Rect line = { panel.x + 1, y, panel.w - 2, MAP_ROW_HEIGHT };
			drawDataRow(renderer, gamate, section,
				(uint16_t) (section->start + row * MAP_BYTES_PER_ROW), line);
			y += MAP_ROW_HEIGHT;
		}
	}
}
