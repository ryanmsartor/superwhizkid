/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "menubar.h"
#include "font.h"


enum { MENU_GAME, MENU_SETTINGS, MENU_DEBUG, MENU_ABOUT, MENU_COUNT };
enum { MENU_TILE_HEIGHT = 20, MENU_DROPDOWN_WIDTH = 120, MENU_TILE_GAP = 2,
	MENU_LEFT_PADDING = 8, MENU_SCALE_SUBMENU = 0 };

static void setMenuColor(SDL_Renderer* renderer, Uint8 r, Uint8 g, Uint8 b) {
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
}

static const char* const menuTitles[MENU_COUNT] = { "GAME", "SETTINGS", "DEBUG", "ABOUT" };
static const char* const menuEntries[MENU_COUNT][5] = {
	{ "PAUSE", "RESET", "LOAD GAME" },
	{ "WINDOW SCALE", "ITEM A", "ITEM B", "ITEM C", "ITEM D" },
	{ "ITEM A", "ITEM B", "ITEM C" },
	{ "VERSION", "CREDITS" }
};
static const unsigned menuEntryCounts[MENU_COUNT] = { 3, 5, 3, 2 };
static const char* const menuScaleEntries[] = {
	"1X", "2X", "3X", "4X", "5X", "6X", "FULL SCREEN"
};
static const unsigned menuScaleCount = sizeof(menuScaleEntries) / sizeof(*menuScaleEntries);

static const char* menuEntryLabel(int menu, unsigned entry, bool paused) {
	if (menu == MENU_GAME && entry == 0 && paused) return "RESUME";
	return menuEntries[menu][entry];
}

static int menuTileWidth(int menu) {
	return standaloneFontTextWidth(menuTitles[menu]) + 12;
}

static int menuScaleSubmenuWidth(void) {
	int width = standaloneFontTextWidth("FULL SCREEN") + 20;
	return width < MENU_DROPDOWN_WIDTH ? MENU_DROPDOWN_WIDTH : width;
}

static SDL_Rect menuTileRect(int menu) {
	int x = MENU_LEFT_PADDING;
	for (int i = 0; i < menu; ++i) x += menuTileWidth(i) + MENU_TILE_GAP;
	return (SDL_Rect) { x, 3, menuTileWidth(menu), MENU_TILE_HEIGHT };
}

int menubarMinimumWidth(void) {
	SDL_Rect last = menuTileRect(MENU_COUNT - 1);
	int width = last.x + last.w + MENU_LEFT_PADDING;
	SDL_Rect settings = menuTileRect(MENU_SETTINGS);
	int settingsMenuWidth = standaloneFontTextWidth("WINDOW SCALE") + 20;
	if (settingsMenuWidth < MENU_DROPDOWN_WIDTH) settingsMenuWidth = MENU_DROPDOWN_WIDTH;
	int submenuWidth = settings.x + settingsMenuWidth + menuScaleSubmenuWidth() + 4;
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
		int itemWidth = standaloneFontTextWidth(menuEntryLabel(menu, i, paused));
		if (itemWidth > textWidth) textWidth = itemWidth;
	}
	int desiredWidth = textWidth + 20;
	if (desiredWidth < MENU_DROPDOWN_WIDTH) desiredWidth = MENU_DROPDOWN_WIDTH;
	int width = windowWidth < desiredWidth ? windowWidth : desiredWidth;
	int x = tile.x;
	if (x + width > windowWidth) x = windowWidth - width;
	if (x < 0) x = 0;
	return (SDL_Rect) { x, MENUBAR_HEIGHT, width,
		(int) menuEntryCounts[menu] * MENUBAR_ENTRY_HEIGHT + 4 };
}

static SDL_Rect menuScaleSubmenuRect(int windowWidth) {
	SDL_Rect parent = menuDropdownRect(MENU_SETTINGS, windowWidth, false);
	int width = menuScaleSubmenuWidth();
	int x = parent.x + parent.w;
	if (x + width > windowWidth) x = parent.x - width;
	if (x < 0) x = 0;
	return (SDL_Rect) { x, parent.y + 2, width,
		(int) menuScaleCount * MENUBAR_ENTRY_HEIGHT + 4 };
}

int menubarHandleClick(struct Menubar* menu, int x, int y, int windowWidth, bool paused) {
	int clicked = menuAt(x, y);
	if (clicked >= 0) {
		menu->active = menu->active == clicked ? -1 : clicked;
		menu->submenu = -1;
		menu->hoveredEntry = menu->hoveredSubentry = -1;
		return MENUBAR_ACTION_NONE;
	}
	if (menu->active >= 0) {
		SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
		if (x >= dropdown.x && x < dropdown.x + dropdown.w &&
			y >= dropdown.y && y < dropdown.y + dropdown.h) {
			int entry = (y - dropdown.y - 2) / MENUBAR_ENTRY_HEIGHT;
			if (entry < 0 || entry >= (int) menuEntryCounts[menu->active]) {
				menu->active = -1;
				menu->submenu = -1;
				menu->hoveredEntry = menu->hoveredSubentry = -1;
				return MENUBAR_ACTION_NONE;
			}
			menu->hoveredEntry = entry;
			menu->hoveredSubentry = -1;
			if (menu->active == MENU_SETTINGS && entry == 0) {
				menu->submenu = MENU_SCALE_SUBMENU;
				return MENUBAR_ACTION_NONE;
			}
			if (menu->active == MENU_GAME) {
				menu->active = -1;
				menu->submenu = -1;
				menu->hoveredEntry = menu->hoveredSubentry = -1;
				return entry == 0 ? MENUBAR_ACTION_PAUSE : entry == 1 ?
					MENUBAR_ACTION_RESET : MENUBAR_ACTION_LOAD;
			}
			menu->active = -1;
			menu->submenu = -1;
			menu->hoveredEntry = menu->hoveredSubentry = -1;
			return MENUBAR_ACTION_NONE;
		}
		if (menu->submenu == MENU_SCALE_SUBMENU) {
			SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
			if (x >= submenu.x && x < submenu.x + submenu.w &&
				y >= submenu.y && y < submenu.y + submenu.h) {
				int entry = (y - submenu.y - 2) / MENUBAR_ENTRY_HEIGHT;
				if (entry >= 0 && entry < (int) menuScaleCount) {
					menu->active = -1;
					menu->submenu = -1;
					menu->hoveredEntry = menu->hoveredSubentry = -1;
					return entry == (int) menuScaleCount - 1 ? MENUBAR_ACTION_FULLSCREEN :
						MENUBAR_ACTION_SCALE_BASE + entry + 1;
				}
			}
		}
	}
	menu->active = -1;
	menu->submenu = -1;
	menu->hoveredEntry = menu->hoveredSubentry = -1;
	return MENUBAR_ACTION_NONE;
}

void menubarHandleMotion(struct Menubar* menu, int x, int y, int windowWidth, bool paused) {
	if (menu->active < 0) return;
	SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
	if (menu->active == MENU_SETTINGS && menu->submenu == MENU_SCALE_SUBMENU) {
		SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
		if (x >= submenu.x && x < submenu.x + submenu.w &&
			y >= submenu.y + 2 && y < submenu.y + 2 + (int) menuScaleCount * MENUBAR_ENTRY_HEIGHT) {
			menu->hoveredEntry = 0;
			menu->hoveredSubentry = (y - submenu.y - 2) / MENUBAR_ENTRY_HEIGHT;
			return;
		}
	}
	menu->hoveredSubentry = -1;
	if (x >= dropdown.x && x < dropdown.x + dropdown.w && y >= dropdown.y + 2 &&
		y < dropdown.y + 2 + (int) menuEntryCounts[menu->active] * MENUBAR_ENTRY_HEIGHT) {
		menu->hoveredEntry = (y - dropdown.y - 2) / MENUBAR_ENTRY_HEIGHT;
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

void menubarDraw(SDL_Renderer* renderer, const struct Menubar* menu, int windowWidth,
	bool paused) {
	SDL_Rect bar = { 0, 0, windowWidth, MENUBAR_HEIGHT };
	setMenuColor(renderer, 30, 34, 44);
	SDL_RenderFillRect(renderer, &bar);
	for (int i = 0; i < MENU_COUNT; ++i) {
		SDL_Rect tile = menuTileRect(i);
		setMenuColor(renderer, i == menu->active ? 68 : 48,
			i == menu->active ? 105 : 54, i == menu->active ? 145 : 66);
		SDL_RenderFillRect(renderer, &tile);
		standaloneFontDrawText(renderer, menuTitles[i], tile.x + 6,
			tile.y + (tile.h - 6 * STANDALONE_FONT_SCALE) / 2, 240, 243, 248);
	}
	if (menu->active >= 0) {
		SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth, paused);
		setMenuColor(renderer, 38, 43, 55);
		SDL_RenderFillRect(renderer, &dropdown);
		setMenuColor(renderer, 83, 91, 108);
		SDL_RenderDrawRect(renderer, &dropdown);
		for (unsigned i = 0; i < menuEntryCounts[menu->active]; ++i) {
			int y = MENUBAR_HEIGHT + 2 + (int) i * MENUBAR_ENTRY_HEIGHT;
			if ((int) i == menu->hoveredEntry) {
				SDL_Rect highlight = { dropdown.x + 1, y, dropdown.w - 2, MENUBAR_ENTRY_HEIGHT };
				setMenuColor(renderer, 68, 81, 101);
				SDL_RenderFillRect(renderer, &highlight);
			}
			standaloneFontDrawText(renderer, menuEntryLabel(menu->active, i, paused), dropdown.x + 8,
				y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2,
				220, 225, 233);
		}
	}
	if (menu->active == MENU_SETTINGS && menu->submenu == MENU_SCALE_SUBMENU) {
		SDL_Rect submenu = menuScaleSubmenuRect(windowWidth);
		setMenuColor(renderer, 38, 43, 55);
		SDL_RenderFillRect(renderer, &submenu);
		setMenuColor(renderer, 83, 91, 108);
		SDL_RenderDrawRect(renderer, &submenu);
		for (unsigned i = 0; i < menuScaleCount; ++i) {
			int y = submenu.y + 2 + (int) i * MENUBAR_ENTRY_HEIGHT;
			if ((int) i == menu->hoveredSubentry) {
				SDL_Rect highlight = { submenu.x + 1, y, submenu.w - 2, MENUBAR_ENTRY_HEIGHT };
				setMenuColor(renderer, 68, 81, 101);
				SDL_RenderFillRect(renderer, &highlight);
			}
			standaloneFontDrawText(renderer, menuScaleEntries[i], submenu.x + 8,
				y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2, 220, 225, 233);
		}
	}
}


void menubarInit(struct Menubar* menubar) {
	menubar->active = menubar->submenu = -1;
	menubar->hoveredEntry = menubar->hoveredSubentry = -1;
}

bool menubarIsOpen(const struct Menubar* menubar) {
	return menubar->active >= 0;
}

void menubarClose(struct Menubar* menubar) {
	menubar->active = menubar->submenu = -1;
	menubar->hoveredEntry = menubar->hoveredSubentry = -1;
}

void menubarToggleGame(struct Menubar* menubar) {
	menubar->active = menubar->active == MENU_GAME ? -1 : MENU_GAME;
	menubar->submenu = -1;
	menubar->hoveredEntry = menubar->hoveredSubentry = -1;
}
