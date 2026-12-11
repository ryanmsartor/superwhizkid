/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "gamate/gamate.h"
#include "../../shared/auto-profiles.h"

#include <SDL.h>
#include <ctype.h>
#include <errno.h>
#include <dirent.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

extern const uint8_t embeddedSwkBios[GAMATE_BIOS_SIZE];

enum { PALETTE_ORIGINAL, PALETTE_ACCURATE, PALETTE_GREYSCALE, PALETTE_RGB,
	PALETTE_CUSTOM, PALETTE_AUTO };
enum { AUDIO_STEREO, AUDIO_MONO, AUDIO_SPEAKER };
struct Config {
	unsigned palette, contrast, audio;
	unsigned custom[5][3];
};

enum { MENU_GAME, MENU_SETTINGS, MENU_DEBUG, MENU_ABOUT, MENU_COUNT };
enum { MENU_BAR_HEIGHT = 26, MENU_TILE_HEIGHT = 20, MENU_ENTRY_HEIGHT = 22,
	MENU_DROPDOWN_WIDTH = 120, MENU_FONT_SCALE = 2, MENU_TILE_GAP = 2,
	MENU_LEFT_PADDING = 8, MENU_SCALE_SUBMENU = 0, MENU_ACTION_NONE = 0,
	MENU_ACTION_PAUSE = 1, MENU_ACTION_RESET = 2, MENU_ACTION_LOAD = 3,
	MENU_ACTION_SCALE_BASE = 100 };
struct Menu {
	int active, submenu, hoveredEntry, hoveredSubentry;
};

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif
struct BrowserEntry {
	char* name;
	bool directory;
};
struct Browser {
	char directory[PATH_MAX];
	struct BrowserEntry* entries;
	size_t count, selected, top;
	char message[96];
};

static const char* const menuTitles[MENU_COUNT] = { "GAME", "SETTINGS", "DEBUG", "ABOUT" };
static const char* const menuEntries[MENU_COUNT][5] = {
	{ "PAUSE", "RESET", "LOAD GAME" },
	{ "WINDOW SCALE", "ITEM A", "ITEM B", "ITEM C", "ITEM D" },
	{ "ITEM A", "ITEM B", "ITEM C" },
	{ "VERSION", "CREDITS" }
};
static const unsigned menuEntryCounts[MENU_COUNT] = { 3, 5, 3, 2 };
static const char* const menuScaleEntries[] = { "1X", "2X", "3X", "4X", "5X", "6X" };
static const unsigned menuScaleCount = sizeof(menuScaleEntries) / sizeof(*menuScaleEntries);

static const uint8_t menuGlyphs[26][6] = {
	{ 0x0e, 0x11, 0x11, 0x1f, 0x11, 0x11 }, { 0x1e, 0x11, 0x11, 0x1e, 0x11, 0x1e },
	{ 0x0e, 0x11, 0x10, 0x10, 0x11, 0x0e }, { 0x1c, 0x12, 0x11, 0x11, 0x12, 0x1c },
	{ 0x1f, 0x10, 0x10, 0x1c, 0x10, 0x1f }, { 0x1f, 0x10, 0x10, 0x1c, 0x10, 0x10 },
	{ 0x0e, 0x11, 0x10, 0x13, 0x11, 0x0f }, { 0x11, 0x11, 0x11, 0x1f, 0x11, 0x11 },
	{ 0x1f, 0x04, 0x04, 0x04, 0x04, 0x1f }, { 0x1f, 0x02, 0x02, 0x02, 0x12, 0x0c },
	{ 0x11, 0x11, 0x12, 0x1c, 0x12, 0x11 }, { 0x10, 0x10, 0x10, 0x10, 0x10, 0x1f },
	{ 0x1b, 0x15, 0x15, 0x15, 0x11, 0x11 }, { 0x11, 0x19, 0x15, 0x13, 0x11, 0x11 },
	{ 0x0e, 0x11, 0x11, 0x11, 0x11, 0x0e }, { 0x1e, 0x11, 0x11, 0x1e, 0x10, 0x10 },
	{ 0x0e, 0x11, 0x11, 0x15, 0x12, 0x0d }, { 0x1e, 0x11, 0x11, 0x1e, 0x11, 0x11 },
	{ 0x0e, 0x11, 0x08, 0x06, 0x11, 0x0e }, { 0x1f, 0x04, 0x04, 0x04, 0x04, 0x04 },
	{ 0x11, 0x11, 0x11, 0x11, 0x11, 0x0e }, { 0x11, 0x11, 0x11, 0x11, 0x0a, 0x04 },
	{ 0x11, 0x11, 0x11, 0x15, 0x15, 0x0a }, { 0x11, 0x11, 0x0a, 0x04, 0x0a, 0x11 },
	{ 0x11, 0x0a, 0x04, 0x04, 0x04, 0x04 }, { 0x1f, 0x01, 0x02, 0x0c, 0x10, 0x1f }
};
static const uint8_t menuDigits[10][6] = {
	{ 0x0e, 0x11, 0x13, 0x15, 0x19, 0x0e }, { 0x04, 0x0c, 0x04, 0x04, 0x04, 0x0e },
	{ 0x0e, 0x11, 0x01, 0x02, 0x04, 0x1f }, { 0x1e, 0x01, 0x01, 0x0e, 0x01, 0x1e },
	{ 0x02, 0x06, 0x0a, 0x12, 0x1f, 0x02 }, { 0x1f, 0x10, 0x1e, 0x01, 0x11, 0x0e },
	{ 0x0e, 0x10, 0x1e, 0x11, 0x11, 0x0e }, { 0x1f, 0x01, 0x02, 0x04, 0x08, 0x08 },
	{ 0x0e, 0x11, 0x0e, 0x11, 0x11, 0x0e }, { 0x0e, 0x11, 0x11, 0x0f, 0x01, 0x0e }
};

enum { BROWSER_KEEP_OPEN, BROWSER_GAME_LOADED };

static const char* menuEntryLabel(int menu, unsigned entry, bool paused) {
	if (menu == MENU_GAME && entry == 0 && paused) return "RESUME";
	return menuEntries[menu][entry];
}

static void setColor(SDL_Renderer* renderer, Uint8 r, Uint8 g, Uint8 b) {
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
}

static void drawMenuText(SDL_Renderer* renderer, const char* text, int x, int y,
	Uint8 r, Uint8 g, Uint8 b) {
	static const uint8_t dot[6] = { 0, 0, 0, 0, 0x04, 0x04 };
	static const uint8_t dash[6] = { 0, 0, 0x0e, 0, 0, 0 };
	static const uint8_t underscore[6] = { 0, 0, 0, 0, 0, 0x1f };
	static const uint8_t slash[6] = { 0x01, 0x02, 0x02, 0x04, 0x08, 0x08 };
	static const uint8_t backslash[6] = { 0x10, 0x08, 0x08, 0x04, 0x02, 0x02 };
	static const uint8_t colon[6] = { 0, 0x04, 0x04, 0, 0x04, 0x04 };
	static const uint8_t openParen[6] = { 0x02, 0x04, 0x08, 0x08, 0x04, 0x02 };
	static const uint8_t closeParen[6] = { 0x08, 0x04, 0x02, 0x02, 0x04, 0x08 };
	setColor(renderer, r, g, b);
	for (; *text; ++text, x += 6 * MENU_FONT_SCALE) {
		unsigned char c = (unsigned char) toupper((unsigned char) *text);
		if (c == ' ') continue;
		const uint8_t* glyph = c >= 'A' && c <= 'Z' ? menuGlyphs[c - 'A'] :
			c >= '0' && c <= '9' ? menuDigits[c - '0'] :
			c == '.' ? dot : c == '-' ? dash : c == '_' ? underscore :
			c == '/' ? slash : c == '\\' ? backslash : c == ':' ? colon :
			c == '(' ? openParen : c == ')' ? closeParen : NULL;
		if (!glyph) continue;
		for (int row = 0; row < 6; ++row) for (int col = 0; col < 5; ++col) {
			if (glyph[row] & (1u << (4 - col))) {
				SDL_Rect pixel = { x + col * MENU_FONT_SCALE, y + row * MENU_FONT_SCALE,
					MENU_FONT_SCALE, MENU_FONT_SCALE };
				SDL_RenderFillRect(renderer, &pixel);
			}
		}
	}
}

static int menuTextWidth(const char* text) {
	size_t length = strlen(text);
	return length ? (int) (length * 6 * MENU_FONT_SCALE - MENU_FONT_SCALE) : 0;
}

static int menuTileWidth(int menu) {
	return menuTextWidth(menuTitles[menu]) + 12;
}

static SDL_Rect menuTileRect(int menu) {
	int x = MENU_LEFT_PADDING;
	for (int i = 0; i < menu; ++i) x += menuTileWidth(i) + MENU_TILE_GAP;
	return (SDL_Rect) { x, 3, menuTileWidth(menu), MENU_TILE_HEIGHT };
}

static int menuLayoutWidth(void) {
	SDL_Rect last = menuTileRect(MENU_COUNT - 1);
	int width = last.x + last.w + MENU_LEFT_PADDING;
	SDL_Rect settings = menuTileRect(MENU_SETTINGS);
	int settingsMenuWidth = menuTextWidth("WINDOW SCALE") + 20;
	if (settingsMenuWidth < MENU_DROPDOWN_WIDTH) settingsMenuWidth = MENU_DROPDOWN_WIDTH;
	int submenuWidth = settings.x + settingsMenuWidth + MENU_DROPDOWN_WIDTH + 4;
	return submenuWidth > width ? submenuWidth : width;
}

static int menuAt(int x, int y) {
	for (int i = 0; i < MENU_COUNT; ++i) {
		SDL_Rect tile = menuTileRect(i);
		if (x >= tile.x && x < tile.x + tile.w &&
			y >= tile.y && y < tile.y + tile.h) return i;
	}
	return -1;
}

static SDL_Rect menuDropdownRect(int menu, int windowWidth, bool paused) {
	SDL_Rect tile = menuTileRect(menu);
	int textWidth = 0;
	for (unsigned i = 0; i < menuEntryCounts[menu]; ++i) {
		int itemWidth = menuTextWidth(menuEntryLabel(menu, i, paused));
		if (itemWidth > textWidth) textWidth = itemWidth;
	}
	int desiredWidth = textWidth + 20;
	if (desiredWidth < MENU_DROPDOWN_WIDTH) desiredWidth = MENU_DROPDOWN_WIDTH;
	int width = windowWidth < desiredWidth ? windowWidth : desiredWidth;
	int x = tile.x;
	if (x + width > windowWidth) x = windowWidth - width;
	if (x < 0) x = 0;
	return (SDL_Rect) { x, MENU_BAR_HEIGHT, width,
		(int) menuEntryCounts[menu] * MENU_ENTRY_HEIGHT + 4 };
}

static SDL_Rect menuScaleSubmenuRect(int windowWidth) {
	SDL_Rect parent = menuDropdownRect(MENU_SETTINGS, windowWidth, false);
	int width = MENU_DROPDOWN_WIDTH;
	int x = parent.x + parent.w;
	if (x + width > windowWidth) x = parent.x - width;
	if (x < 0) x = 0;
	return (SDL_Rect) { x, parent.y + 2, width,
		(int) menuScaleCount * MENU_ENTRY_HEIGHT + 4 };
}

static int handleMenuClick(struct Menu* menu, int x, int y, int windowWidth, bool paused) {
	int clicked = menuAt(x, y);
	if (clicked >= 0) {
		menu->active = menu->active == clicked ? -1 : clicked;
		menu->submenu = -1;
		menu->hoveredEntry = menu->hoveredSubentry = -1;
		return MENU_ACTION_NONE;
	}
	if (menu->active >= 0) {
		SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
		if (x >= dropdown.x && x < dropdown.x + dropdown.w &&
			y >= dropdown.y && y < dropdown.y + dropdown.h) {
			int entry = (y - dropdown.y - 2) / MENU_ENTRY_HEIGHT;
			if (entry < 0 || entry >= (int) menuEntryCounts[menu->active]) {
				menu->active = -1;
				menu->submenu = -1;
				menu->hoveredEntry = menu->hoveredSubentry = -1;
				return MENU_ACTION_NONE;
			}
			menu->hoveredEntry = entry;
			menu->hoveredSubentry = -1;
			if (menu->active == MENU_SETTINGS && entry == 0) {
				menu->submenu = MENU_SCALE_SUBMENU;
				return MENU_ACTION_NONE;
			}
			if (menu->active == MENU_GAME) {
				menu->active = -1;
				menu->submenu = -1;
				menu->hoveredEntry = menu->hoveredSubentry = -1;
				return entry == 0 ? MENU_ACTION_PAUSE : entry == 1 ?
					MENU_ACTION_RESET : MENU_ACTION_LOAD;
			}
			menu->active = -1;
			menu->submenu = -1;
			menu->hoveredEntry = menu->hoveredSubentry = -1;
			return MENU_ACTION_NONE;
		}
		if (menu->submenu == MENU_SCALE_SUBMENU) {
			SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
			if (x >= submenu.x && x < submenu.x + submenu.w &&
				y >= submenu.y && y < submenu.y + submenu.h) {
				int entry = (y - submenu.y - 2) / MENU_ENTRY_HEIGHT;
				if (entry >= 0 && entry < (int) menuScaleCount) {
					menu->active = -1;
					menu->submenu = -1;
					menu->hoveredEntry = menu->hoveredSubentry = -1;
					return MENU_ACTION_SCALE_BASE + entry + 1;
				}
			}
		}
	}
	menu->active = -1;
	menu->submenu = -1;
	menu->hoveredEntry = menu->hoveredSubentry = -1;
	return MENU_ACTION_NONE;
}

static void handleMenuMotion(struct Menu* menu, int x, int y, int windowWidth, bool paused) {
	if (menu->active < 0) return;
	SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
	if (menu->active == MENU_SETTINGS && menu->submenu == MENU_SCALE_SUBMENU) {
		SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
		if (x >= submenu.x && x < submenu.x + submenu.w &&
			y >= submenu.y + 2 && y < submenu.y + 2 + (int) menuScaleCount * MENU_ENTRY_HEIGHT) {
			menu->hoveredEntry = 0;
			menu->hoveredSubentry = (y - submenu.y - 2) / MENU_ENTRY_HEIGHT;
			return;
		}
	}
	menu->hoveredSubentry = -1;
	if (x >= dropdown.x && x < dropdown.x + dropdown.w && y >= dropdown.y + 2 &&
		y < dropdown.y + 2 + (int) menuEntryCounts[menu->active] * MENU_ENTRY_HEIGHT) {
		menu->hoveredEntry = (y - dropdown.y - 2) / MENU_ENTRY_HEIGHT;
		if (menu->active == MENU_SETTINGS && menu->hoveredEntry == 0) {
			menu->submenu = MENU_SCALE_SUBMENU;
			return;
		}
		menu->submenu = -1;
		return;
	}
	menu->hoveredEntry = -1;
	menu->submenu = -1;
}

static void drawMenu(SDL_Renderer* renderer, const struct Menu* menu, int windowWidth,
	bool paused) {
	SDL_Rect bar = { 0, 0, windowWidth, MENU_BAR_HEIGHT };
	setColor(renderer, 30, 34, 44);
	SDL_RenderFillRect(renderer, &bar);
	for (int i = 0; i < MENU_COUNT; ++i) {
		SDL_Rect tile = menuTileRect(i);
		setColor(renderer, i == menu->active ? 68 : 48,
			i == menu->active ? 105 : 54, i == menu->active ? 145 : 66);
		SDL_RenderFillRect(renderer, &tile);
		drawMenuText(renderer, menuTitles[i], tile.x + 6,
			tile.y + (tile.h - 6 * MENU_FONT_SCALE) / 2, 240, 243, 248);
	}
	if (menu->active >= 0) {
		SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
		setColor(renderer, 38, 43, 55);
		SDL_RenderFillRect(renderer, &dropdown);
		setColor(renderer, 83, 91, 108);
		SDL_RenderDrawRect(renderer, &dropdown);
		for (unsigned i = 0; i < menuEntryCounts[menu->active]; ++i) {
			int y = MENU_BAR_HEIGHT + 2 + (int) i * MENU_ENTRY_HEIGHT;
			if ((int) i == menu->hoveredEntry) {
				SDL_Rect highlight = { dropdown.x + 1, y, dropdown.w - 2, MENU_ENTRY_HEIGHT };
				setColor(renderer, 68, 81, 101);
				SDL_RenderFillRect(renderer, &highlight);
			}
			drawMenuText(renderer, menuEntryLabel(menu->active, i, paused), dropdown.x + 8,
				y + (MENU_ENTRY_HEIGHT - 6 * MENU_FONT_SCALE) / 2,
				220, 225, 233);
		}
	}
	if (menu->active == MENU_SETTINGS && menu->submenu == MENU_SCALE_SUBMENU) {
		SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
		setColor(renderer, 38, 43, 55);
		SDL_RenderFillRect(renderer, &submenu);
		setColor(renderer, 83, 91, 108);
		SDL_RenderDrawRect(renderer, &submenu);
		for (unsigned i = 0; i < menuScaleCount; ++i) {
			int y = submenu.y + 2 + (int) i * MENU_ENTRY_HEIGHT;
			if ((int) i == menu->hoveredSubentry) {
				SDL_Rect highlight = { submenu.x + 1, y, submenu.w - 2, MENU_ENTRY_HEIGHT };
				setColor(renderer, 68, 81, 101);
				SDL_RenderFillRect(renderer, &highlight);
			}
			drawMenuText(renderer, menuScaleEntries[i], submenu.x + 8,
				y + (MENU_ENTRY_HEIGHT - 6 * MENU_FONT_SCALE) / 2, 220, 225, 233);
		}
	}
}

static SDL_Rect gameDestinationRect(int windowWidth, int windowHeight) {
	int availableHeight = windowHeight - MENU_BAR_HEIGHT;
	if (availableHeight < 1) availableHeight = 1;
	float scaleX = (float) windowWidth / GAMATE_WIDTH;
	float scaleY = (float) availableHeight / GAMATE_HEIGHT;
	float scale = scaleX < scaleY ? scaleX : scaleY;
	int width = (int) (GAMATE_WIDTH * scale);
	int height = (int) (GAMATE_HEIGHT * scale);
	return (SDL_Rect) { (windowWidth - width) / 2,
		MENU_BAR_HEIGHT + (availableHeight - height) / 2, width, height };
}

static void drawPausedBadge(SDL_Renderer* renderer, const SDL_Rect* gameRect) {
	int width = menuTextWidth("PAUSED") + 20;
	int height = 6 * MENU_FONT_SCALE + 16;
	SDL_Rect badge = { gameRect->x + (gameRect->w - width) / 2,
		gameRect->y + (gameRect->h - height) / 2, width, height };
	setColor(renderer, 24, 29, 39);
	SDL_RenderFillRect(renderer, &badge);
	setColor(renderer, 91, 105, 126);
	SDL_RenderDrawRect(renderer, &badge);
	drawMenuText(renderer, "PAUSED", badge.x + 10,
		badge.y + (badge.h - 6 * MENU_FONT_SCALE) / 2, 240, 243, 248);
}

static unsigned numberOption(const char* value, unsigned min, unsigned max, unsigned fallback) {
	char* end;
	unsigned long n = strtoul(value, &end, 10);
	return *value && !*end && n >= min && n <= max ? (unsigned) n : fallback;
}

static bool customOption(struct Config* config, const char* key, const char* value) {
	static const char* colors[] = { "shade0", "shade1", "shade2", "shade3", "ink" };
	static const char* channels[] = { "red", "green", "blue" };
	static const unsigned defaults[5][3] = {
		{31, 63, 31}, {21, 42, 21}, {10, 21, 10}, {0, 0, 0}, {0, 0, 0}
	};
	char name[64];
	for (unsigned i = 0; i < 5; i++) for (unsigned j = 0; j < 3; j++) {
		snprintf(name, sizeof(name), "superwhizkid_custom_%s_%s", colors[i], channels[j]);
		if (!strcmp(key, name)) {
			config->custom[i][j] = numberOption(value, 0, j == 1 ? 63 : 31, defaults[i][j]);
			return true;
		}
	}
	return false;
}

static uint32_t cartridgeCrc32(const uint8_t* data, size_t size) {
	uint32_t crc = 0xffffffff;
	for (size_t i = 0; i < size; i++) {
		crc ^= data[i];
		for (unsigned bit = 0; bit < 8; bit++)
			crc = (crc >> 1) ^ (0xedb88320u & (uint32_t) -(int32_t) (crc & 1));
	}
	return ~crc;
}

static void buildPalette(const struct Config* config, uint32_t crc, uint16_t output[4]) {
	static const uint16_t palettes[4][5] = {
		{0xce93, 0x8ceb, 0x5327, 0x1102, 0x0040},
		{0x8c6a, 0x6348, 0x3208, 0x1906, 0x0848},
		{0xffff, 0xad55, 0x52aa, 0x0000, 0x0000},
		{0xd654, 0xebf1, 0x2b47, 0x5c19, 0x0000}
	};
	uint16_t custom[5];
	const uint16_t* colors = palettes[0];
	if (config->palette < 4) colors = palettes[config->palette];
	else if (config->palette == PALETTE_CUSTOM) {
		for (unsigned i = 0; i < 5; i++)
			custom[i] = (uint16_t) (config->custom[i][0] << 11 | config->custom[i][1] << 5 | config->custom[i][2]);
		colors = custom;
	} else {
		for (size_t i = 0; i < sizeof(autoProfiles) / sizeof(*autoProfiles); i++)
			if (autoProfiles[i].crc32 == crc) { colors = autoProfiles[i].colors; break; }
	}
	output[0] = colors[0];
	for (unsigned i = 1; i < 4; i++) {
		unsigned result = 0;
		for (unsigned c = 0; c < 3; c++) {
			unsigned shift = c == 0 ? 11 : c == 1 ? 5 : 0;
			unsigned mask = c == 1 ? 63 : 31;
			int bg = (colors[0] >> shift) & mask;
			int ink = (colors[i] >> shift) & mask;
			int end = (colors[4] >> shift) & mask;
			int v;
			if (config->contrast <= 8) v = bg + (ink - bg) * (int) config->contrast / 8;
			else {
				unsigned weight = 2 * (16 - config->contrast) + (config->contrast == 15);
				v = (ink * (int) weight + end * (int) (16 - weight)) / 16;
			}
			result |= (unsigned) v << shift;
		}
		output[i] = (uint16_t) result;
	}
}

static bool createConfig(const char* path) {
	static const char defaults[] =
		"superwhizkid_palette = \"original\"\n"
		"superwhizkid_contrast = \"8\"\n"
		"superwhizkid_audio_output = \"stereo\"\n"
		"superwhizkid_tap_latch = \"off\"\n"
		"superwhizkid_lcd_ghosting = \"off\"\n"
		"superwhizkid_flicker_reduction = \"off\"\n"
		"superwhizkid_debug_full_framebuffer = \"off\"\n"
		"superwhizkid_bios = \"umc\"\n"
		"superwhizkid_skip_intro = \"off\"\n"
		"superwhizkid_dual_mode = \"off\"\n"
		"superwhizkid_dual_screen = \"1P\"\n"
		"superwhizkid_composite_controls = \"specialized\"\n"
		"superwhizkid_custom_shade0_red = \"31\"\n"
		"superwhizkid_custom_shade0_green = \"63\"\n"
		"superwhizkid_custom_shade0_blue = \"31\"\n"
		"superwhizkid_custom_shade1_red = \"21\"\n"
		"superwhizkid_custom_shade1_green = \"42\"\n"
		"superwhizkid_custom_shade1_blue = \"21\"\n"
		"superwhizkid_custom_shade2_red = \"10\"\n"
		"superwhizkid_custom_shade2_green = \"21\"\n"
		"superwhizkid_custom_shade2_blue = \"10\"\n"
		"superwhizkid_custom_shade3_red = \"0\"\n"
		"superwhizkid_custom_shade3_green = \"0\"\n"
		"superwhizkid_custom_shade3_blue = \"0\"\n"
		"superwhizkid_custom_ink_red = \"0\"\n"
		"superwhizkid_custom_ink_green = \"0\"\n"
		"superwhizkid_custom_ink_blue = \"0\"\n";
	FILE* file = fopen(path, "wx");
	if (!file) {
		if (errno == EEXIST) return true;
		perror(path);
		return false;
	}
	bool ok = fputs(defaults, file) >= 0;
	if (fclose(file)) ok = false;
	if (!ok) {
		fprintf(stderr, "Could not write default config: %s\n", path);
		remove(path);
	}
	return ok;
}

static char* trim(char* text) {
	while (isspace((unsigned char) *text)) text++;
	char* end = text + strlen(text);
	while (end > text && isspace((unsigned char) end[-1])) *--end = '\0';
	return text;
}

static bool loadConfig(const char* path, struct Config* config) {
	FILE* file = fopen(path, "r");
	if (!file) { perror(path); return false; }
	char line[4096];
	unsigned number = 0;
	bool ok = true;
	while (fgets(line, sizeof(line), file)) {
		number++;
		if (!strchr(line, '\n') && !feof(file)) {
			fprintf(stderr, "Config line %u is too long\n", number);
			ok = false;
			break;
		}
		char* key = trim(line);
		if (!*key || *key == '#') continue;
		char* separator = strchr(key, '=');
		if (!separator) { fprintf(stderr, "Invalid config line %u\n", number); ok = false; break; }
		*separator = '\0';
		key = trim(key);
		char* value = trim(separator + 1);
		size_t length = strlen(value);
		if (length >= 2 && value[0] == '"' && value[length - 1] == '"') {
			value[length - 1] = '\0';
			value++;
		}
		if (!strcmp(key, "superwhizkid_audio_output")) {
			config->audio = !strcmp(value, "mono") ? AUDIO_MONO :
				!strcmp(value, "speaker") ? AUDIO_SPEAKER : AUDIO_STEREO;
		} else if (!strcmp(key, "superwhizkid_contrast")) {
			config->contrast = numberOption(value, 1, 16, 8);
		} else if (!strcmp(key, "superwhizkid_palette")) {
			config->palette = !strcmp(value, "accurate") ? PALETTE_ACCURATE :
				!strcmp(value, "greyscale") ? PALETTE_GREYSCALE :
				!strcmp(value, "yellow_rgb") ? PALETTE_RGB :
				!strcmp(value, "custom") ? PALETTE_CUSTOM :
				!strcmp(value, "auto") ? PALETTE_AUTO : PALETTE_ORIGINAL;
		} else if (customOption(config, key, value)) {
			/* Custom channels are retained even when another palette is selected. */
		} else if (!strncmp(key, "superwhizkid_", 13)) {
			fprintf(stderr, "Config option %s=%s is not supported by standalone\n", key, value);
		}
	}
	if (ferror(file)) { perror(path); ok = false; }
	if (fclose(file)) { perror(path); ok = false; }
	return ok;
}

static uint8_t* readFile(const char* path, size_t* size) {
	FILE* file = fopen(path, "rb");
	if (!file) return NULL;
	if (fseek(file, 0, SEEK_END)) { fclose(file); return NULL; }
	long length = ftell(file);
	if (length <= 0 || fseek(file, 0, SEEK_SET)) { fclose(file); return NULL; }
	uint8_t* data = malloc((size_t) length);
	if (!data || fread(data, 1, (size_t) length, file) != (size_t) length) {
		free(data);
		fclose(file);
		return NULL;
	}
	fclose(file);
	*size = (size_t) length;
	return data;
}

static void browserClearEntries(struct Browser* browser) {
	for (size_t i = 0; i < browser->count; ++i) free(browser->entries[i].name);
	free(browser->entries);
	browser->entries = NULL;
	browser->count = 0;
	browser->selected = browser->top = 0;
}

static bool browserAddEntry(struct Browser* browser, const char* name, bool directory) {
	struct BrowserEntry* entries = realloc(browser->entries,
		(browser->count + 1) * sizeof(*browser->entries));
	if (!entries) return false;
	browser->entries = entries;
	size_t length = strlen(name) + 1;
	char* copy = malloc(length);
	if (!copy) return false;
	memcpy(copy, name, length);
	browser->entries[browser->count++] = (struct BrowserEntry) { copy, directory };
	return true;
}

static int compareBrowserEntries(const void* left, const void* right) {
	const struct BrowserEntry* a = left;
	const struct BrowserEntry* b = right;
	if (a->directory != b->directory) return a->directory ? -1 : 1;
	if (!strcmp(a->name, "..")) return !strcmp(b->name, "..") ? 0 : -1;
	if (!strcmp(b->name, "..")) return 1;
	return strcasecmp(a->name, b->name);
}

static bool isCartridgeFile(const char* name) {
	const char* extension = strrchr(name, '.');
	return extension && (!strcasecmp(extension, ".bin") || !strcasecmp(extension, ".gam"));
}

static void browserRefresh(struct Browser* browser) {
	browserClearEntries(browser);
	browser->message[0] = '\0';
	DIR* directory = opendir(browser->directory);
	if (!directory) {
		snprintf(browser->message, sizeof(browser->message), "CANNOT OPEN FOLDER");
		return;
	}
	if (strcmp(browser->directory, "/") && !browserAddEntry(browser, "..", true)) {
		snprintf(browser->message, sizeof(browser->message), "OUT OF MEMORY");
		closedir(directory);
		return;
	}
	struct dirent* entry;
	while ((entry = readdir(directory))) {
		if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..") ||
			entry->d_name[0] == '.') continue;
		char path[PATH_MAX];
		int length = snprintf(path, sizeof(path), "%s%s%s", browser->directory,
			strcmp(browser->directory, "/") ? "/" : "", entry->d_name);
		if (length < 0 || (size_t) length >= sizeof(path)) continue;
		struct stat info;
		if (stat(path, &info)) continue;
		bool isDirectory = S_ISDIR(info.st_mode);
		if (!isDirectory && (!S_ISREG(info.st_mode) || !isCartridgeFile(entry->d_name))) continue;
		if (!browserAddEntry(browser, entry->d_name, isDirectory)) {
			snprintf(browser->message, sizeof(browser->message), "OUT OF MEMORY");
			break;
		}
	}
	closedir(directory);
	if (browser->count > 1)
		qsort(browser->entries, browser->count, sizeof(*browser->entries), compareBrowserEntries);
	if (!browser->count && !browser->message[0])
		snprintf(browser->message, sizeof(browser->message), "NO GAMES OR FOLDERS");
}

static void browserSetInitialDirectory(struct Browser* browser) {
	memset(browser, 0, sizeof(*browser));
	if (!getcwd(browser->directory, sizeof(browser->directory)))
		snprintf(browser->directory, sizeof(browser->directory), ".");
	browserRefresh(browser);
}

static void browserGoParent(struct Browser* browser) {
	if (!strcmp(browser->directory, "/")) return;
	char* slash = strrchr(browser->directory, '/');
	if (!slash) {
		snprintf(browser->directory, sizeof(browser->directory), ".");
	} else if (slash == browser->directory) {
		browser->directory[1] = '\0';
	} else {
		*slash = '\0';
	}
	browserRefresh(browser);
}

static void browserEnterDirectory(struct Browser* browser, const char* name) {
	if (!strcmp(name, "..")) {
		browserGoParent(browser);
		return;
	}
	char path[PATH_MAX];
	int length = snprintf(path, sizeof(path), "%s%s%s", browser->directory,
		strcmp(browser->directory, "/") ? "/" : "", name);
	if (length < 0 || (size_t) length >= sizeof(path)) {
		snprintf(browser->message, sizeof(browser->message), "FOLDER PATH TOO LONG");
		return;
	}
	memcpy(browser->directory, path, (size_t) length + 1);
	browserRefresh(browser);
}

static int browserActivate(struct Browser* browser, struct Gamate* gamate,
	const uint8_t* bios, size_t biosSize, struct Config* config, uint32_t* crc,
	uint16_t palette[4]) {
	if (browser->selected >= browser->count) return BROWSER_KEEP_OPEN;
	struct BrowserEntry* entry = &browser->entries[browser->selected];
	if (entry->directory) {
		browserEnterDirectory(browser, entry->name);
		return BROWSER_KEEP_OPEN;
	}
	char path[PATH_MAX];
	int length = snprintf(path, sizeof(path), "%s%s%s", browser->directory,
		strcmp(browser->directory, "/") ? "/" : "", entry->name);
	if (length < 0 || (size_t) length >= sizeof(path)) {
		snprintf(browser->message, sizeof(browser->message), "GAME PATH TOO LONG");
		return BROWSER_KEEP_OPEN;
	}
	size_t romSize = 0;
	uint8_t* rom = readFile(path, &romSize);
	if (!rom) {
		snprintf(browser->message, sizeof(browser->message), "CANNOT READ GAME");
		return BROWSER_KEEP_OPEN;
	}
	bool loaded = gamateLoad(gamate, rom, romSize, bios, biosSize);
	if (loaded) {
		*crc = cartridgeCrc32(rom, romSize);
		buildPalette(config, *crc, palette);
		browser->message[0] = '\0';
	} else {
		snprintf(browser->message, sizeof(browser->message), "INVALID GAME FILE");
	}
	free(rom);
	return loaded ? BROWSER_GAME_LOADED : BROWSER_KEEP_OPEN;
}

static void browserEnsureVisible(struct Browser* browser, unsigned visibleRows) {
	if (!visibleRows) visibleRows = 1;
	if (browser->selected < browser->top) browser->top = browser->selected;
	if (browser->selected >= browser->top + visibleRows)
		browser->top = browser->selected - visibleRows + 1;
}

static void drawBrowserText(SDL_Renderer* renderer, const char* text, int x, int y,
	int maxWidth, Uint8 r, Uint8 g, Uint8 b, bool keepTail) {
	char clipped[256];
	size_t length = strlen(text);
	size_t maxChars = maxWidth > 0 ? (size_t) maxWidth / (6 * MENU_FONT_SCALE) : 0;
	if (maxChars >= sizeof(clipped)) maxChars = sizeof(clipped) - 1;
	const char* start = text;
	if (length > maxChars) {
		if (keepTail) start += length - maxChars;
		length = maxChars;
	}
	memcpy(clipped, start, length);
	clipped[length] = '\0';
	drawMenuText(renderer, clipped, x, y, r, g, b);
}

static void browserLayout(int windowWidth, int windowHeight, SDL_Rect* panel,
	int* listTop, unsigned* visibleRows) {
	int width = windowWidth - 16;
	int height = windowHeight - MENU_BAR_HEIGHT - 16;
	if (width < 1) width = 1;
	if (height < 1) height = 1;
	*panel = (SDL_Rect) { 8, MENU_BAR_HEIGHT + 8, width, height };
	*listTop = panel->y + 58;
	int listHeight = panel->y + panel->h - 42 - *listTop;
	*visibleRows = listHeight > 0 ? (unsigned) (listHeight / MENU_ENTRY_HEIGHT) : 1;
}

static void drawBrowser(SDL_Renderer* renderer, struct Browser* browser,
	int windowWidth, int windowHeight) {
	SDL_Rect panel;
	int listTop;
	unsigned visibleRows;
	browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
	browserEnsureVisible(browser, visibleRows);
	setColor(renderer, 31, 36, 47);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 83, 91, 108);
	SDL_RenderDrawRect(renderer, &panel);
	drawMenuText(renderer, "LOAD GAME", panel.x + 10, panel.y + 8, 240, 243, 248);
	drawBrowserText(renderer, browser->directory, panel.x + 10, panel.y + 30,
		panel.w - 20, 174, 185, 201, true);
	setColor(renderer, 60, 67, 80);
	SDL_RenderDrawLine(renderer, panel.x + 8, panel.y + 50, panel.x + panel.w - 8, panel.y + 50);
	for (unsigned row = 0; row < visibleRows; ++row) {
		size_t index = browser->top + row;
		if (index >= browser->count) break;
		int y = listTop + (int) row * MENU_ENTRY_HEIGHT;
		if (index == browser->selected) {
			SDL_Rect highlight = { panel.x + 4, y, panel.w - 8, MENU_ENTRY_HEIGHT };
			setColor(renderer, 68, 81, 101);
			SDL_RenderFillRect(renderer, &highlight);
		}
		bool isDirectory = browser->entries[index].directory;
		const char* prefix = isDirectory ? "DIR " : "ROM ";
		drawMenuText(renderer, prefix, panel.x + 10, y + 3,
			isDirectory ? 238 : 169, isDirectory ? 222 : 220, isDirectory ? 142 : 174);
		drawBrowserText(renderer, browser->entries[index].name,
			panel.x + 10 + menuTextWidth(prefix) + 8, y + 3,
			panel.w - 20 - menuTextWidth(prefix) - 8, 220, 225, 233, false);
	}
	if (browser->message[0])
		drawBrowserText(renderer, browser->message, panel.x + 10, panel.y + panel.h - 34,
			panel.w - 20, 238, 173, 124, false);
	else
		drawMenuText(renderer, "ENTER OPEN ESC CANCEL", panel.x + 10,
			panel.y + panel.h - 34, 174, 185, 201);
}

static int browserMouseEntry(struct Browser* browser, int windowWidth, int windowHeight,
	int x, int y) {
	SDL_Rect panel;
	int listTop;
	unsigned visibleRows;
	browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
	if (x < panel.x || x >= panel.x + panel.w || y < listTop ||
		y >= listTop + (int) visibleRows * MENU_ENTRY_HEIGHT) return -1;
	size_t index = browser->top + (unsigned) ((y - listTop) / MENU_ENTRY_HEIGHT);
	return index < browser->count ? (int) index : -1;
}

static uint8_t readButtons(void) {
	const Uint8* keys = SDL_GetKeyboardState(NULL);
	const SDL_Scancode mapping[8] = { SDL_SCANCODE_UP, SDL_SCANCODE_DOWN,
		SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT, SDL_SCANCODE_X, SDL_SCANCODE_Z,
		SDL_SCANCODE_RETURN, SDL_SCANCODE_RSHIFT };
	uint8_t buttons = 0xff;
	for (unsigned i = 0; i < 8; ++i)
		if (keys[mapping[i]]) buttons &= (uint8_t) ~(1u << i);
	return buttons;
}

int main(int argc, char** argv) {
	const char* configPath = NULL;
	const char* biosPath = NULL;
	const char* cartridgePath = NULL;
	const char* positional[2];
	unsigned positionalCount = 0;
	bool invalidArgs = false;
	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "--config") && i + 1 < argc && !configPath)
			configPath = argv[++i];
		else if (!strcmp(argv[i], "--bios") && i + 1 < argc && !biosPath)
			biosPath = argv[++i];
		else if (!strcmp(argv[i], "--game") && i + 1 < argc && !cartridgePath)
			cartridgePath = argv[++i];
		else if (argv[i][0] != '-' && positionalCount < 2)
			positional[positionalCount++] = argv[i];
		else {
			invalidArgs = true;
			break;
		}
	}
	if (positionalCount && (biosPath || cartridgePath)) invalidArgs = true;
	if (positionalCount == 1) biosPath = positional[0];
	if (positionalCount == 2) {
		biosPath = positional[0];
		cartridgePath = positional[1];
	}
	if (invalidArgs) {
		fprintf(stderr, "Usage: %s [--config FILE] [--bios BIOS] [--game CARTRIDGE] "
			"[BIOS [CARTRIDGE]]\n", argv[0]);
		return 2;
	}
	struct Config config = { .contrast = 8, .custom = {
		{31, 63, 31}, {21, 42, 21}, {10, 21, 10}, {0, 0, 0}, {0, 0, 0} } };
	char* basePath = NULL;
	char* implicitPath = NULL;
	if (!configPath) {
		basePath = SDL_GetBasePath();
		if (!basePath) {
			fprintf(stderr, "Could not find executable directory: %s\n", SDL_GetError());
			return 1;
		}
		size_t length = strlen(basePath) + sizeof("superwhizkid.opt");
		implicitPath = malloc(length);
		if (implicitPath) snprintf(implicitPath, length, "%ssuperwhizkid.opt", basePath);
		SDL_free(basePath);
		if (!implicitPath) { fprintf(stderr, "Out of memory\n"); return 1; }
		configPath = implicitPath;
	}
	bool configOk = createConfig(configPath) && loadConfig(configPath, &config);
	free(implicitPath);
	if (!configOk) return 1;
	size_t biosSize = GAMATE_BIOS_SIZE, romSize = 0;
	uint8_t* biosFile = NULL;
	const uint8_t* bios = embeddedSwkBios;
	if (!biosPath) {
		fprintf(stderr, "Using embedded SWK BIOS.\n");
	} else {
		size_t candidateSize = 0;
		biosFile = readFile(biosPath, &candidateSize);
		if (biosFile && candidateSize == GAMATE_BIOS_SIZE) {
			bios = biosFile;
			biosSize = candidateSize;
		} else {
			fprintf(stderr, "Could not load a valid BIOS from %s; using embedded SWK BIOS.\n",
				biosPath);
			free(biosFile);
			biosFile = NULL;
		}
	}
	uint8_t* rom = cartridgePath ? readFile(cartridgePath, &romSize) : NULL;
	if (cartridgePath && !rom) {
		fprintf(stderr, "Could not read cartridge: %s\n", cartridgePath);
		free(biosFile);
		return 1;
	}
	struct Gamate g;
	gamateInit(&g);
	bool loaded = rom && gamateLoad(&g, rom, romSize, bios, biosSize);
	uint32_t crc = loaded ? cartridgeCrc32(rom, romSize) : 0;
	if (rom && !loaded) {
		fprintf(stderr, "Could not load cartridge.\n");
		free(biosFile);
		free(rom);
		gamateFree(&g);
		return 1;
	}
	/* Keep the BIOS for cartridges selected later in the file browser. */
	free(rom);
	if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
		fprintf(stderr, "SDL initialization failed: %s\n", SDL_GetError());
		free(biosFile);
		gamateFree(&g);
		return 1;
	}
	SDL_Window* window = SDL_CreateWindow("superwhizkid v" SUPERWHIZKID_VERSION,
		SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
		GAMATE_WIDTH * 4, GAMATE_HEIGHT * 4 + MENU_BAR_HEIGHT, SDL_WINDOW_RESIZABLE);
	if (window) SDL_SetWindowMinimumSize(window, menuLayoutWidth(), GAMATE_HEIGHT + MENU_BAR_HEIGHT);
	SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "nearest");
	SDL_Renderer* renderer = window ? SDL_CreateRenderer(window, -1, 0) : NULL;
	SDL_Texture* texture = renderer ? SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB565,
		SDL_TEXTUREACCESS_STREAMING, GAMATE_WIDTH, GAMATE_HEIGHT) : NULL;
	if (!texture) {
		fprintf(stderr, "Could not create display: %s\n", SDL_GetError());
		if (renderer) SDL_DestroyRenderer(renderer);
		if (window) SDL_DestroyWindow(window);
		SDL_Quit();
		free(biosFile);
		gamateFree(&g);
		return 1;
	}
	int windowWidth, windowHeight;
	SDL_GetWindowSize(window, &windowWidth, &windowHeight);
	SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
	int logicalWidth = windowWidth, logicalHeight = windowHeight;
	SDL_AudioSpec desired = { 0 };
	desired.freq = 48000;
	desired.format = AUDIO_S16SYS;
	desired.channels = 2;
	desired.samples = 1024;
	SDL_AudioDeviceID audio = SDL_OpenAudioDevice(NULL, 0, &desired, NULL, 0);
	if (!audio) fprintf(stderr, "Audio unavailable: %s\n", SDL_GetError());
	else SDL_PauseAudioDevice(audio, 0);
	int16_t samples[2048 * 2];
	gamateSetAudio(&g, samples, 2048, 48000);
	uint16_t pixels[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t palette[4];
	buildPalette(&config, crc, palette);
	int32_t speakerBass = 0, speakerTreble[2] = { 0, 0 };
	bool running = true, paused = false;
	struct Menu menu = { .active = -1, .submenu = -1,
		.hoveredEntry = -1, .hoveredSubentry = -1 };
	struct Browser browser;
	browserSetInitialDirectory(&browser);
	bool browserOpen = !loaded, browserWasPaused = false;
	if (browserOpen) paused = true;
	uint64_t nextFrame = SDL_GetPerformanceCounter();
	const uint64_t frequency = SDL_GetPerformanceFrequency();
	while (running) {
		SDL_Event event;
		while (SDL_PollEvent(&event)) {
			if (event.type == SDL_QUIT) running = false;
			if (event.type == SDL_WINDOWEVENT &&
				(event.window.event == SDL_WINDOWEVENT_SIZE_CHANGED ||
				 event.window.event == SDL_WINDOWEVENT_RESIZED)) {
				SDL_GetWindowSize(window, &windowWidth, &windowHeight);
				if (windowWidth > 0 && windowHeight > 0 &&
					(windowWidth != logicalWidth || windowHeight != logicalHeight)) {
					SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
					logicalWidth = windowWidth;
					logicalHeight = windowHeight;
				}
			}
			if (browserOpen) {
				if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) {
					int index = browserMouseEntry(&browser, windowWidth, windowHeight,
						event.button.x, event.button.y);
					if (index >= 0) {
						browser.selected = (size_t) index;
						if (event.button.clicks >= 2 &&
							browserActivate(&browser, &g, bios, biosSize, &config, &crc, palette) ==
								BROWSER_GAME_LOADED) {
							loaded = true;
							browserOpen = false;
							paused = false;
							speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
							if (audio) SDL_ClearQueuedAudio(audio);
						}
					}
				}
				if (event.type == SDL_KEYDOWN && !event.key.repeat) {
					if (event.key.keysym.sym == SDLK_ESCAPE) {
						browserOpen = false;
						if (loaded) paused = browserWasPaused;
						else running = false;
					} else if (event.key.keysym.sym == SDLK_UP && browser.count) {
					if (browser.selected) browser.selected--;
					else browser.selected = browser.count - 1;
				} else if (event.key.keysym.sym == SDLK_DOWN && browser.count) {
					browser.selected = (browser.selected + 1) % browser.count;
					} else if (event.key.keysym.sym == SDLK_BACKSPACE ||
						event.key.keysym.sym == SDLK_LEFT || event.key.keysym.sym == SDLK_z) {
					browserGoParent(&browser);
					} else if ((event.key.keysym.sym == SDLK_RETURN ||
						event.key.keysym.sym == SDLK_x || event.key.keysym.sym == SDLK_SPACE) &&
						browser.count) {
					if (browserActivate(&browser, &g, bios, biosSize, &config, &crc, palette) ==
						BROWSER_GAME_LOADED) {
						loaded = true;
						browserOpen = false;
						paused = false;
						speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
						if (audio) SDL_ClearQueuedAudio(audio);
					}
				}
				}
				continue;
			}
			if (event.type == SDL_MOUSEMOTION)
				handleMenuMotion(&menu, event.motion.x, event.motion.y, windowWidth, paused);
			if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) {
				int action = handleMenuClick(&menu, event.button.x, event.button.y,
					windowWidth, paused);
				if (action == MENU_ACTION_PAUSE) {
					paused = !paused;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENU_ACTION_RESET) {
					gamateReset(&g);
					paused = false;
					speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action > MENU_ACTION_SCALE_BASE) {
					int scale = action - MENU_ACTION_SCALE_BASE;
					int width = GAMATE_WIDTH * scale;
					if (width < menuLayoutWidth()) width = menuLayoutWidth();
					SDL_SetWindowSize(window, width, GAMATE_HEIGHT * scale + MENU_BAR_HEIGHT);
				} else if (action == MENU_ACTION_LOAD) {
					browserWasPaused = paused;
					paused = true;
					if (audio) SDL_ClearQueuedAudio(audio);
					browserRefresh(&browser);
					browserOpen = true;
				}
			}
			if (event.type == SDL_KEYDOWN && !event.key.repeat) {
				if (event.key.keysym.sym == SDLK_ESCAPE) {
					if (menu.active >= 0) {
						menu.active = -1;
						menu.submenu = -1;
						menu.hoveredEntry = menu.hoveredSubentry = -1;
					}
					else running = false;
				}
				if (event.key.keysym.sym == SDLK_F10) {
					menu.active = menu.active == MENU_GAME ? -1 : MENU_GAME;
					menu.submenu = -1;
					menu.hoveredEntry = menu.hoveredSubentry = -1;
				}
				if (event.key.keysym.sym == SDLK_p) {
					paused = !paused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_F2) {
					gamateReset(&g);
					paused = false;
					speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_q && config.contrast > 1) {
					config.contrast--;
					buildPalette(&config, crc, palette);
				}
				if (event.key.keysym.sym == SDLK_w && config.contrast < 16) {
					config.contrast++;
					buildPalette(&config, crc, palette);
				}
			}
		}
		g.buttons = readButtons();
		if (!paused) {
			gamateRunFrame(&g);
			size_t frames = g.audioCount < g.audioCapacity ? g.audioCount : g.audioCapacity;
			if (config.audio != AUDIO_STEREO) {
				for (size_t i = 0; i < frames; i++) {
					int32_t mixed = ((int32_t) samples[i * 2] + samples[i * 2 + 1]) / 2;
					if (config.audio == AUDIO_SPEAKER) {
						speakerBass += (mixed - speakerBass) * 1262 / 32768;
						mixed -= speakerBass;
						for (unsigned stage = 0; stage < 2; stage++) {
							speakerTreble[stage] += (mixed - speakerTreble[stage]) * 17828 / 32768;
							mixed = speakerTreble[stage];
						}
						int32_t driven = mixed * 13 / 8;
						int32_t sign = driven < 0 ? -1 : 1;
						int32_t magnitude = driven < 0 ? -driven : driven;
						if (magnitude > 15360) {
							int32_t excess = magnitude - 15360;
							magnitude = 15360 + excess * 15360 / (excess + 15360);
						}
						mixed = magnitude * sign;
					}
					if (mixed > 32767) mixed = 32767;
					if (mixed < -32768) mixed = -32768;
					samples[i * 2] = samples[i * 2 + 1] = (int16_t) mixed;
				}
			}
			if (audio && SDL_GetQueuedAudioSize(audio) < 48000 * 4 / 5)
				SDL_QueueAudio(audio, samples, (Uint32) (frames * 4));
		}
		for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
			pixels[i] = palette[g.frameBuffer[i] & 3];
		SDL_UpdateTexture(texture, NULL, pixels, GAMATE_WIDTH * sizeof(*pixels));
		setColor(renderer, 40, 44, 54);
		SDL_RenderClear(renderer);
		SDL_GetWindowSize(window, &windowWidth, &windowHeight);
		if (windowWidth > 0 && windowHeight > 0) {
			if (windowWidth != logicalWidth || windowHeight != logicalHeight) {
				SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
				logicalWidth = windowWidth;
				logicalHeight = windowHeight;
			}
			SDL_Rect gameRect = gameDestinationRect(windowWidth, windowHeight);
			SDL_RenderCopy(renderer, texture, NULL, &gameRect);
			if (paused) drawPausedBadge(renderer, &gameRect);
			drawMenu(renderer, &menu, windowWidth, paused);
				if (browserOpen) drawBrowser(renderer, &browser, windowWidth, windowHeight);
		}
		SDL_RenderPresent(renderer);
		nextFrame += frequency * GAMATE_CLOCKS_PER_FRAME / 4433000;
		uint64_t now = SDL_GetPerformanceCounter();
		if (nextFrame > now) SDL_Delay((Uint32) ((nextFrame - now) * 1000 / frequency));
		else if (now - nextFrame > frequency / 4) nextFrame = now;
	}
	if (audio) SDL_CloseAudioDevice(audio);
	SDL_DestroyTexture(texture);
	SDL_DestroyRenderer(renderer);
	SDL_DestroyWindow(window);
	SDL_Quit();
	browserClearEntries(&browser);
	free(biosFile);
	gamateFree(&g);
	return 0;
}
