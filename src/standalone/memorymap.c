/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "memorymap.h"
#include "terminus-font.h"

#include <stdio.h>
#include <string.h>

enum {
	MAP_TITLE_HEIGHT = 22,
	MAP_ROW_HEIGHT = 18,
	MAP_PADDING = 8,
	MAP_BYTES_PER_ROW = 8,
	MAP_SCROLLBAR_WIDTH = 8,
	MAP_SCROLLBAR_GAP = 2,
	MAP_CONTENT_SCROLLBAR_GAP = 14,
	MAP_SCROLLBAR_MIN_THUMB = 18
};

struct MemorySection {
	uint32_t start, end;
	char label[48];
	Uint8 red, green, blue;
};

static size_t buildSections(const struct Gamate* gamate, struct MemorySection* sections) {
	static const struct MemorySection fixed[] = {
		{ 0x0000, 0x2000, "RAM [0000-1FFF]", 39, 52, 66 },
		{ 0x2000, 0x4000, "SYSTEM [2000-3FFF]", 49, 47, 64 },
		{ 0x4000, 0x5000, "I/O [4000-4FFF]", 40, 60, 54 },
		{ 0x5000, 0x6000, "VIDEO/UART [5000-5FFF]", 67, 54, 40 },
		{ 0x6000, 0xA000, "", 40, 54, 74 },
		{ 0xA000, 0xE000, "", 56, 45, 76 },
		{ 0xE000, 0x10000, "BIOS [E000-FFFF]", 66, 45, 55 }
	};
	memcpy(sections, fixed, sizeof(fixed));
	if (!gamate || gamate->mapper == GAMATE_MAPPER_PLAIN) {
		snprintf(sections[4].label, sizeof(sections[4].label), "CARTRIDGE ROM [6000-9FFF]");
		snprintf(sections[5].label, sizeof(sections[5].label), "CARTRIDGE ROM [A000-DFFF]");
	} else if (gamate->mapper == GAMATE_MAPPER_4IN1) {
		size_t fixedBank = gamateRomOffset(gamate, 0x6000) / 0x4000;
		size_t switchableBank = gamateRomOffset(gamate, 0xA000) / 0x4000;
		snprintf(sections[4].label, sizeof(sections[4].label),
			"4-IN-1 LOWER BANK [%02zX]", fixedBank);
		snprintf(sections[5].label, sizeof(sections[5].label),
			"4-IN-1 UPPER BANK [%02zX]", switchableBank);
	} else {
		size_t switchableBank = gamateRomOffset(gamate, 0xA000) / 0x4000;
		snprintf(sections[4].label, sizeof(sections[4].label), "FIXED CART BANK [00]");
		snprintf(sections[5].label, sizeof(sections[5].label),
			"SWAPPABLE CART BANK [%02zX]", switchableBank);
	}
	return sizeof(fixed) / sizeof(*fixed);
}

static void setColor(SDL_Renderer* renderer, Uint8 red, Uint8 green, Uint8 blue) {
	SDL_SetRenderDrawColor(renderer, red, green, blue, 255);
}

static size_t sectionRows(const struct MemorySection* section) {
	return (section->end - section->start) / MAP_BYTES_PER_ROW;
}

size_t standaloneMemoryMapTotalRows(void) {
	struct MemorySection sections[7];
	size_t count = buildSections(NULL, sections);
	size_t rows = 0;
	for (size_t i = 0; i < count; ++i)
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

static SDL_Rect scrollbarTrack(SDL_Rect panel) {
	return (SDL_Rect) { panel.x + panel.w - MAP_SCROLLBAR_WIDTH - MAP_SCROLLBAR_GAP - 2,
		panel.y + MAP_TITLE_HEIGHT + 2, MAP_SCROLLBAR_WIDTH,
		panel.h - MAP_TITLE_HEIGHT - 4 };
}

static SDL_Rect scrollbarThumb(const struct StandaloneMemoryMap* map, SDL_Rect panel) {
	SDL_Rect track = scrollbarTrack(panel);
	if (track.h <= 0) return (SDL_Rect) { track.x, track.y, track.w, 0 };
	size_t totalRows = standaloneMemoryMapTotalRows();
	size_t visibleRows = standaloneMemoryMapVisibleRows(panel);
	int thumbHeight = totalRows ? (int) ((uint64_t) track.h * visibleRows / totalRows) : track.h;
	if (thumbHeight < MAP_SCROLLBAR_MIN_THUMB) thumbHeight = MAP_SCROLLBAR_MIN_THUMB;
	if (thumbHeight > track.h) thumbHeight = track.h;
	size_t maximum = standaloneMemoryMapMaximumScroll(panel);
	size_t first = map->firstRow > maximum ? maximum : map->firstRow;
	int travel = track.h - thumbHeight;
	int thumbOffset = maximum ? (int) ((uint64_t) travel * first / maximum) : 0;
	return (SDL_Rect) { track.x, track.y + thumbOffset, track.w, thumbHeight };
}

static void scrollThumbToY(struct StandaloneMemoryMap* map, int y, SDL_Rect panel) {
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
	size_t maximum = standaloneMemoryMapMaximumScroll(panel);
	map->firstRow = (size_t) ((uint64_t) maximum * (unsigned) offset / (unsigned) travel);
}

static void clampScroll(struct StandaloneMemoryMap* map, SDL_Rect panel) {
	size_t maximum = standaloneMemoryMapMaximumScroll(panel);
	if (map->firstRow > maximum) map->firstRow = maximum;
}

void standaloneMemoryMapInit(struct StandaloneMemoryMap* map) {
	map->enabled = false;
	map->scrollbarDragging = false;
	map->scrollbarDragOffset = 0;
	map->firstRow = 0;
}

void standaloneMemoryMapSetEnabled(struct StandaloneMemoryMap* map, bool enabled) {
	map->enabled = enabled;
	if (!enabled) {
		map->firstRow = 0;
		map->scrollbarDragging = false;
	}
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
	struct MemorySection sections[7];
	size_t sectionCount = buildSections(gamate, sections);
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
	int bodyTop = panel.y + MAP_TITLE_HEIGHT;
	for (size_t sectionIndex = 0; sectionIndex < sectionCount &&
		lineIndex < bounded.firstRow + visible; ++sectionIndex) {
		const struct MemorySection* section = &sections[sectionIndex];
		if (lineIndex > bounded.firstRow && lineIndex < bounded.firstRow + visible) {
			int y = bodyTop + (int) (lineIndex - bounded.firstRow) * MAP_ROW_HEIGHT;
			SDL_Rect line = { panel.x + 1, y,
				panel.w - 2 - MAP_CONTENT_SCROLLBAR_GAP, MAP_ROW_HEIGHT };
			setColor(renderer, section->red, section->green, section->blue);
			SDL_RenderFillRect(renderer, &line);
			standaloneTerminusFontDrawText(renderer, section->label,
				panel.x + MAP_PADDING, y + 1, true, 244, 239, 216);
		}
		lineIndex++;
		for (size_t row = 0; row < sectionRows(section) &&
			lineIndex < bounded.firstRow + visible; ++row, ++lineIndex) {
			if (lineIndex <= bounded.firstRow) continue;
			int y = bodyTop + (int) (lineIndex - bounded.firstRow) * MAP_ROW_HEIGHT;
			SDL_Rect line = { panel.x + 1, y,
				panel.w - 2 - MAP_CONTENT_SCROLLBAR_GAP, MAP_ROW_HEIGHT };
			drawDataRow(renderer, gamate, section,
				(uint16_t) (section->start + row * MAP_BYTES_PER_ROW), line);
		}
	}

	/* Keep the current section visible; let the following label push it away. */
	size_t activeSection = 0, nextHeaderRow = SIZE_MAX;
	size_t sectionRow = 0;
	for (size_t i = 0; i < sectionCount; ++i) {
		if (sectionRow <= bounded.firstRow) {
			activeSection = i;
		} else {
		nextHeaderRow = sectionRow;
			break;
		}
		sectionRow += 1 + sectionRows(&sections[i]);
	}
	int stickyY = bodyTop;
	if (nextHeaderRow != SIZE_MAX) {
		int nextY = bodyTop + (int) (nextHeaderRow - bounded.firstRow) * MAP_ROW_HEIGHT;
		if (nextY < bodyTop + MAP_ROW_HEIGHT) stickyY = nextY - MAP_ROW_HEIGHT;
	}
	SDL_Rect bodyClip = { panel.x + 1, bodyTop, panel.w - 2, panel.h - MAP_TITLE_HEIGHT - 1 };
	SDL_RenderSetClipRect(renderer, &bodyClip);
	const struct MemorySection* current = &sections[activeSection];
	SDL_Rect sticky = { panel.x + 1, stickyY,
		panel.w - 2 - MAP_CONTENT_SCROLLBAR_GAP, MAP_ROW_HEIGHT };
	setColor(renderer, current->red, current->green, current->blue);
	SDL_RenderFillRect(renderer, &sticky);
	standaloneTerminusFontDrawText(renderer, current->label,
		panel.x + MAP_PADDING, stickyY + 1, true, 244, 239, 216);
	SDL_RenderSetClipRect(renderer, NULL);

	SDL_Rect track = scrollbarTrack(panel);
	if (track.w > 0 && track.h > 0) {
		setColor(renderer, 21, 25, 32);
		SDL_RenderFillRect(renderer, &track);
		uint64_t totalRows = standaloneMemoryMapTotalRows();
		uint64_t cumulativeRows = 0;
		for (size_t i = 0; i < sectionCount; ++i) {
			uint64_t sectionRowCount = 1 + sectionRows(&sections[i]);
			int y0 = track.y + (int) ((uint64_t) track.h * cumulativeRows / totalRows);
			cumulativeRows += sectionRowCount;
			int y1 = track.y + (int) ((uint64_t) track.h * cumulativeRows / totalRows);
			if (y1 <= y0) y1 = y0 + 1;
			if (y1 > track.y + track.h) y1 = track.y + track.h;
			SDL_Rect segment = { track.x, y0, track.w, y1 - y0 };
			setColor(renderer, sections[i].red, sections[i].green, sections[i].blue);
			SDL_RenderFillRect(renderer, &segment);
		}
		SDL_Rect thumb = scrollbarThumb(&bounded, panel);
		setColor(renderer, 205, 211, 220);
		SDL_RenderFillRect(renderer, &thumb);
		setColor(renderer, 242, 245, 249);
		SDL_RenderDrawRect(renderer, &thumb);
	}
}
