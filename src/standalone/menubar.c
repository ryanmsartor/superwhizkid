/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "menubar.h"
#include "font.h"

enum { MENU_GAME, MENU_VIDEO, MENU_AUDIO, MENU_CONTROLS, MENU_DEBUG, MENU_COUNT };
enum { SUBMENU_NONE = -1, SUBMENU_SCALE, SUBMENU_PALETTE, SUBMENU_CONTRAST,
	SUBMENU_GHOSTING, SUBMENU_FLICKER, SUBMENU_VOLUME, SUBMENU_AUDIO_OUTPUT, SUBMENU_BIOS,
	SUBMENU_MAX_FF_SPEED };
enum { MENU_TILE_HEIGHT = 20, MENU_DROPDOWN_WIDTH = 120, MENU_TILE_GAP = 2,
	MENU_LEFT_PADDING = 8 };
enum { CONTRAST_COLUMNS = 4, CONTRAST_ROWS = 4, CONTRAST_CELL_WIDTH = 22,
	CONTRAST_COLUMN_GAP = 24, CONTRAST_LEFT_PADDING = 8 };

static const char* const menuTitles[MENU_COUNT] = { "GAME", "VIDEO", "AUDIO", "CONTROLS", "DEBUG" };
static const char* const gameEntries[] = { "PAUSE", "RESET", "LOAD GAME", "BIOS", "MAX FF SPD" };
static const char* const videoEntries[] = {
	"WINDOW SCALE", "PALETTE", "CONTRAST", "LCD GHOSTING", "FLICKER REDUCTION",
	"CUSTOM PALETTE"
};
static const char* const audioEntries[] = { "VOLUME", "UNMUTE", "OUTPUT" };
static const char* const controlsEntries[] = { "KEYBOARD" };
static const char* const debugEntries[] = {
	"FULL FRAMEBUFFER", "MEMORY MAP", "CONDENSED MAP", "VRAM MAP",
	"SYSTEM STATE", "LCD/UART/AY"
};
static const char* const* const menuEntries[MENU_COUNT] = {
	gameEntries, videoEntries, audioEntries, controlsEntries, debugEntries
};
static const unsigned menuEntryCounts[MENU_COUNT] = {
	(unsigned) (sizeof(gameEntries) / sizeof(*gameEntries)),
	(unsigned) (sizeof(videoEntries) / sizeof(*videoEntries)),
	(unsigned) (sizeof(audioEntries) / sizeof(*audioEntries)),
	(unsigned) (sizeof(controlsEntries) / sizeof(*controlsEntries)),
	(unsigned) (sizeof(debugEntries) / sizeof(*debugEntries))
};
static const char* const scaleEntries[] = {
	"1X", "2X", "3X", "4X", "5X", "6X", "FULL SCREEN"
};
static const char* const paletteEntries[] = {
	"ORIGINAL", "AUTO", "GAMATE LCD", "GREYSCALE", "RGB", "CUSTOM"
};
static const char* const contrastEntries[] = {
	"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16"
};
static const char* const ghostingEntries[] = {
	"OFF", "VERY LIGHT", "LIGHT", "MEDIUM", "STRONG", "VERY STRONG"
};
static const char* const flickerEntries[] = {
	"OFF", "AUTO", "1 FRAME", "2 FRAMES", "3 FRAMES"
};
static const char* const volumeEntries[] = {
	"0%", "10%", "20%", "30%", "40%", "50%", "60%", "70%", "80%", "90%", "100%"
};
static const char* const audioOutputEntries[] = { "STEREO", "MONO", "BUILT-IN SPEAKER" };
static const char* const biosEntries[] = { "BUILT-IN", "BROWSE" };
static const char* const fastForwardSpeedEntries[] = { "2X", "3X", "4X", "6X", "8X", "NO LIMIT" };

struct SubmenuEntries {
	const char* const* labels;
	unsigned count;
};

static struct SubmenuEntries submenuEntries(int submenu) {
	switch (submenu) {
	case SUBMENU_SCALE:
		return (struct SubmenuEntries) { scaleEntries, sizeof(scaleEntries) / sizeof(*scaleEntries) };
	case SUBMENU_PALETTE:
		return (struct SubmenuEntries) { paletteEntries, sizeof(paletteEntries) / sizeof(*paletteEntries) };
	case SUBMENU_CONTRAST:
		return (struct SubmenuEntries) { contrastEntries, sizeof(contrastEntries) / sizeof(*contrastEntries) };
	case SUBMENU_GHOSTING:
		return (struct SubmenuEntries) { ghostingEntries, sizeof(ghostingEntries) / sizeof(*ghostingEntries) };
	case SUBMENU_FLICKER:
		return (struct SubmenuEntries) { flickerEntries, sizeof(flickerEntries) / sizeof(*flickerEntries) };
	case SUBMENU_VOLUME:
		return (struct SubmenuEntries) { volumeEntries, sizeof(volumeEntries) / sizeof(*volumeEntries) };
	case SUBMENU_AUDIO_OUTPUT:
		return (struct SubmenuEntries) { audioOutputEntries,
			sizeof(audioOutputEntries) / sizeof(*audioOutputEntries) };
	case SUBMENU_BIOS:
		return (struct SubmenuEntries) { biosEntries, sizeof(biosEntries) / sizeof(*biosEntries) };
	case SUBMENU_MAX_FF_SPEED:
		return (struct SubmenuEntries) { fastForwardSpeedEntries,
			sizeof(fastForwardSpeedEntries) / sizeof(*fastForwardSpeedEntries) };
	default:
		return (struct SubmenuEntries) { NULL, 0 };
	}
}

static void setMenuColor(SDL_Renderer* renderer, Uint8 r, Uint8 g, Uint8 b) {
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
}

static int menuTileWidth(int menu) {
	return standaloneFontTextWidth(menuTitles[menu]) + 12;
}

static SDL_Rect menuTileRect(int menu) {
	int x = MENU_LEFT_PADDING;
	for (int i = 0; i < menu; ++i) x += menuTileWidth(i) + MENU_TILE_GAP;
	return (SDL_Rect) { x, 3, menuTileWidth(menu), MENU_TILE_HEIGHT };
}

static int videoSubmenuForEntry(int entry) {
	switch (entry) {
	case 0: return SUBMENU_SCALE;
	case 1: return SUBMENU_PALETTE;
	case 2: return SUBMENU_CONTRAST;
	case 3: return SUBMENU_GHOSTING;
	case 4: return SUBMENU_FLICKER;
	default: return SUBMENU_NONE;
	}
}

static int audioSubmenuForEntry(int entry) {
	switch (entry) {
	case 0: return SUBMENU_VOLUME;
	case 2: return SUBMENU_AUDIO_OUTPUT;
	default: return SUBMENU_NONE;
	}
}

static int gameSubmenuForEntry(int entry) {
	return entry == 3 ? SUBMENU_BIOS : entry == 4 ? SUBMENU_MAX_FF_SPEED : SUBMENU_NONE;
}

int menubarMinimumWidth(void) {
	SDL_Rect last = menuTileRect(MENU_COUNT - 1);
	return last.x + last.w + MENU_LEFT_PADDING;
}

static int menuAt(int x, int y) {
	for (int i = 0; i < MENU_COUNT; ++i) {
		SDL_Rect tile = menuTileRect(i);
		if (x >= tile.x && x < tile.x + tile.w && y >= tile.y && y < tile.y + tile.h)
			return i;
	}
	return -1;
}

static SDL_Rect menuDropdownRect(int menu, int windowWidth) {
	SDL_Rect tile = menuTileRect(menu);
	int textWidth = 0;
	for (unsigned i = 0; i < menuEntryCounts[menu]; ++i) {
		int itemWidth = standaloneFontTextWidth(menuEntries[menu][i]);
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

static SDL_Rect submenuRect(const struct Menubar* menu, int windowWidth) {
	SDL_Rect parent = menuDropdownRect(menu->active, windowWidth);
	struct SubmenuEntries entries = submenuEntries(menu->submenu);
	if (menu->submenu == SUBMENU_CONTRAST) {
		int width = CONTRAST_LEFT_PADDING * 2 + CONTRAST_COLUMNS * CONTRAST_CELL_WIDTH +
			(CONTRAST_COLUMNS - 1) * CONTRAST_COLUMN_GAP;
		int x = parent.x + parent.w;
		if (x + width > windowWidth) x = parent.x - width;
		if (x < 0) x = 0;
		return (SDL_Rect) { x,
			parent.y + 2 + menu->hoveredEntry * MENUBAR_ENTRY_HEIGHT,
			width, CONTRAST_ROWS * MENUBAR_ENTRY_HEIGHT + 4 };
	}
	int textWidth = 0;
	for (unsigned i = 0; i < entries.count; ++i) {
		int width = standaloneFontTextWidth(entries.labels[i]);
		if (width > textWidth) textWidth = width;
	}
	int width = textWidth + 20;
	if (width < MENU_DROPDOWN_WIDTH) width = MENU_DROPDOWN_WIDTH;
	int x = parent.x + parent.w;
	if (x + width > windowWidth) x = parent.x - width;
	if (x < 0) x = 0;
	int headerHeight = menu->submenu == SUBMENU_PALETTE ? MENUBAR_ENTRY_HEIGHT : 0;
	return (SDL_Rect) { x, parent.y + 2 + menu->hoveredEntry * MENUBAR_ENTRY_HEIGHT,
		width, (int) entries.count * MENUBAR_ENTRY_HEIGHT + 4 + headerHeight };
}

static int contrastEntryAt(SDL_Rect rect, int x, int y) {
	int row = (y - rect.y - 2) / MENUBAR_ENTRY_HEIGHT;
	int relativeX = x - rect.x - CONTRAST_LEFT_PADDING;
	int columnStride = CONTRAST_CELL_WIDTH + CONTRAST_COLUMN_GAP;
	if (row < 0 || row >= CONTRAST_ROWS || relativeX < 0) return -1;
	int column = relativeX / columnStride;
	if (column >= CONTRAST_COLUMNS || relativeX % columnStride >= CONTRAST_CELL_WIDTH)
		return -1;
	return row * CONTRAST_COLUMNS + column;
}

static SDL_Rect paletteSubmenuCloseButton(SDL_Rect rect) {
	return (SDL_Rect) { rect.x + rect.w - 27, rect.y + 3, 22, 18 };
}

static void drawPaletteSubmenu(SDL_Renderer* renderer, SDL_Rect rect, int hovered,
	int selected) {
	setMenuColor(renderer, 38, 43, 55);
	SDL_RenderFillRect(renderer, &rect);
	setMenuColor(renderer, 83, 91, 108);
	SDL_RenderDrawRect(renderer, &rect);
	standaloneFontDrawText(renderer, "PALETTE", rect.x + 8,
		rect.y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2,
		240, 243, 248);
	int mouseX, mouseY;
	SDL_GetMouseState(&mouseX, &mouseY);
	SDL_Rect close = paletteSubmenuCloseButton(rect);
	bool closeHovered = mouseX >= close.x && mouseX < close.x + close.w &&
		mouseY >= close.y && mouseY < close.y + close.h;
	setMenuColor(renderer, closeHovered ? 112 : 58, closeHovered ? 65 : 68,
		closeHovered ? 75 : 80);
	SDL_RenderFillRect(renderer, &close);
	setMenuColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &close);
	standaloneFontDrawText(renderer, "X", close.x + 5, close.y + 3, 240, 243, 248);
	for (unsigned i = 0; i < sizeof(paletteEntries) / sizeof(*paletteEntries); ++i) {
		int y = rect.y + MENUBAR_ENTRY_HEIGHT + 2 + (int) i * MENUBAR_ENTRY_HEIGHT;
		if ((int) i == hovered) {
			SDL_Rect highlight = { rect.x + 1, y, rect.w - 2, MENUBAR_ENTRY_HEIGHT };
			setMenuColor(renderer, 68, 81, 101);
			SDL_RenderFillRect(renderer, &highlight);
		}
		bool active = (int) i == selected;
		standaloneFontDrawText(renderer, paletteEntries[i], rect.x + 8,
			y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2,
			active ? 169 : 220, active ? 220 : 225, active ? 174 : 233);
	}
}

static void closeMenu(struct Menubar* menu) {
	menu->active = SUBMENU_NONE;
	menu->submenu = SUBMENU_NONE;
	menu->hoveredEntry = menu->hoveredSubentry = -1;
}

int menubarHandleClick(struct Menubar* menu, int x, int y, int windowWidth, bool paused) {
	(void) paused;
	int clicked = menuAt(x, y);
	if (clicked >= 0) {
		if (menu->active == clicked) closeMenu(menu);
		else {
			menu->active = clicked;
			menu->submenu = SUBMENU_NONE;
			menu->hoveredEntry = menu->hoveredSubentry = -1;
		}
		return MENUBAR_ACTION_NONE;
	}
	if (menu->active < 0) return MENUBAR_ACTION_NONE;
	if (menu->active == MENU_VIDEO && menu->submenu == SUBMENU_PALETTE) {
		SDL_Rect submenu = submenuRect(menu, windowWidth);
		SDL_Rect close = paletteSubmenuCloseButton(submenu);
		if (x >= close.x && x < close.x + close.w && y >= close.y && y < close.y + close.h) {
			closeMenu(menu);
			return MENUBAR_ACTION_NONE;
		}
	}
	SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth);
	if (x >= dropdown.x && x < dropdown.x + dropdown.w &&
		y >= dropdown.y + 2 && y < dropdown.y + dropdown.h - 2) {
		int entry = (y - dropdown.y - 2) / MENUBAR_ENTRY_HEIGHT;
		if (entry < 0 || entry >= (int) menuEntryCounts[menu->active]) {
			closeMenu(menu);
			return MENUBAR_ACTION_NONE;
		}
		if (menu->active == MENU_GAME) {
			int submenu = gameSubmenuForEntry(entry);
			if (submenu != SUBMENU_NONE) {
				menu->hoveredEntry = entry;
				menu->submenu = submenu;
				return MENUBAR_ACTION_NONE;
			}
			closeMenu(menu);
			return entry == 0 ? MENUBAR_ACTION_PAUSE : entry == 1 ?
				MENUBAR_ACTION_RESET : MENUBAR_ACTION_LOAD;
		}
		if (menu->active == MENU_VIDEO) {
			int submenu = videoSubmenuForEntry(entry);
			if (submenu != SUBMENU_NONE) {
				menu->hoveredEntry = entry;
				menu->submenu = submenu;
				return MENUBAR_ACTION_NONE;
			}
			closeMenu(menu);
			return MENUBAR_ACTION_CUSTOM_PALETTE;
		}
		if (menu->active == MENU_AUDIO) {
			int submenu = audioSubmenuForEntry(entry);
			if (submenu != SUBMENU_NONE) {
				menu->hoveredEntry = entry;
				menu->submenu = submenu;
				return MENUBAR_ACTION_NONE;
			}
			closeMenu(menu);
			return MENUBAR_ACTION_MUTE_TOGGLE;
		}
		if (menu->active == MENU_CONTROLS) {
			closeMenu(menu);
			return MENUBAR_ACTION_CONTROLS;
		}
		if (menu->active == MENU_DEBUG) {
			closeMenu(menu);
			return entry == 0 ? MENUBAR_ACTION_DEBUG_FULL_FRAMEBUFFER :
				entry == 1 ? MENUBAR_ACTION_DEBUG_MEMORY_MAP :
				entry == 2 ? MENUBAR_ACTION_DEBUG_CONDENSED_MAP :
				entry == 3 ? MENUBAR_ACTION_DEBUG_VRAM_MAP :
				entry == 4 ? MENUBAR_ACTION_DEBUG_SYSTEM_STATE :
				entry == 5 ? MENUBAR_ACTION_DEBUG_LCD_UART_AY : MENUBAR_ACTION_NONE;
		}
		closeMenu(menu);
		return MENUBAR_ACTION_NONE;
	}
	if ((menu->active == MENU_VIDEO || menu->active == MENU_AUDIO ||
		(menu->active == MENU_GAME && menu->submenu != SUBMENU_NONE)) &&
		menu->submenu != SUBMENU_NONE) {
		struct SubmenuEntries entries = submenuEntries(menu->submenu);
		SDL_Rect submenu = submenuRect(menu, windowWidth);
		int headerHeight = menu->submenu == SUBMENU_PALETTE ? MENUBAR_ENTRY_HEIGHT : 0;
		if (x >= submenu.x && x < submenu.x + submenu.w &&
			y >= submenu.y + 2 + headerHeight && y < submenu.y + submenu.h - 2) {
			int entry = menu->submenu == SUBMENU_CONTRAST ? contrastEntryAt(submenu, x, y) :
				(y - submenu.y - 2 - headerHeight) / MENUBAR_ENTRY_HEIGHT;
			if (entry >= 0 && entry < (int) entries.count) {
				int action = MENUBAR_ACTION_NONE;
				switch (menu->submenu) {
				case SUBMENU_SCALE: action = entry == 6 ? MENUBAR_ACTION_FULLSCREEN :
					MENUBAR_ACTION_SCALE_BASE + entry + 1; break;
				case SUBMENU_PALETTE: action = MENUBAR_ACTION_PALETTE_BASE + entry; break;
				case SUBMENU_CONTRAST: action = MENUBAR_ACTION_CONTRAST_BASE + entry + 1; break;
				case SUBMENU_GHOSTING: action = MENUBAR_ACTION_GHOSTING_BASE + entry; break;
				case SUBMENU_FLICKER: action = MENUBAR_ACTION_FLICKER_BASE + entry; break;
				case SUBMENU_VOLUME: action = MENUBAR_ACTION_VOLUME_BASE + entry * 10; break;
				case SUBMENU_AUDIO_OUTPUT: action = MENUBAR_ACTION_AUDIO_OUTPUT_BASE + entry; break;
				case SUBMENU_BIOS: action = entry == 0 ? MENUBAR_ACTION_BIOS_BUILTIN :
					MENUBAR_ACTION_BIOS_BROWSE; break;
				case SUBMENU_MAX_FF_SPEED: action = MENUBAR_ACTION_MAX_FF_SPEED_BASE + entry; break;
				default: break;
				}
				closeMenu(menu);
				return action;
			}
		}
	}
	closeMenu(menu);
	return MENUBAR_ACTION_NONE;
}

void menubarHandleMotion(struct Menubar* menu, int x, int y, int windowWidth, bool paused) {
	(void) paused;
	if (menu->active < 0) return;
	SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth);
	if (x >= dropdown.x && x < dropdown.x + dropdown.w && y >= dropdown.y + 2 &&
		y < dropdown.y + dropdown.h - 2) {
		menu->hoveredEntry = (y - dropdown.y - 2) / MENUBAR_ENTRY_HEIGHT;
		menu->hoveredSubentry = -1;
		menu->submenu = menu->active == MENU_VIDEO ? videoSubmenuForEntry(menu->hoveredEntry) :
			menu->active == MENU_AUDIO ? audioSubmenuForEntry(menu->hoveredEntry) :
			menu->active == MENU_GAME ? gameSubmenuForEntry(menu->hoveredEntry) : SUBMENU_NONE;
		return;
	}
	if ((menu->active == MENU_VIDEO || menu->active == MENU_AUDIO ||
		(menu->active == MENU_GAME && menu->submenu != SUBMENU_NONE)) &&
		menu->submenu != SUBMENU_NONE) {
		struct SubmenuEntries entries = submenuEntries(menu->submenu);
		SDL_Rect submenu = submenuRect(menu, windowWidth);
		int headerHeight = menu->submenu == SUBMENU_PALETTE ? MENUBAR_ENTRY_HEIGHT : 0;
		if (x >= submenu.x && x < submenu.x + submenu.w &&
			y >= submenu.y && y < submenu.y + headerHeight + 2) {
			menu->hoveredSubentry = -1;
			return;
		}
		int rows = menu->submenu == SUBMENU_CONTRAST ? CONTRAST_ROWS : (int) entries.count;
		if (x >= submenu.x && x < submenu.x + submenu.w && y >= submenu.y + 2 &&
			y < submenu.y + 2 + headerHeight + rows * MENUBAR_ENTRY_HEIGHT) {
			menu->hoveredSubentry = menu->submenu == SUBMENU_CONTRAST ?
				contrastEntryAt(submenu, x, y) :
				(y - submenu.y - 2 - headerHeight) / MENUBAR_ENTRY_HEIGHT;
			return;
		}
	}
	menu->hoveredEntry = menu->hoveredSubentry = -1;
	menu->submenu = SUBMENU_NONE;
}

static void drawDropdown(SDL_Renderer* renderer, SDL_Rect rect,
	const char* const* labels, unsigned count, int hovered, int selected,
	int selectedSecond, int selectedThird, int selectedFourth, int selectedFifth,
	int selectedSixth) {
	setMenuColor(renderer, 38, 43, 55);
	SDL_RenderFillRect(renderer, &rect);
	setMenuColor(renderer, 83, 91, 108);
	SDL_RenderDrawRect(renderer, &rect);
	for (unsigned i = 0; i < count; ++i) {
		int y = rect.y + 2 + (int) i * MENUBAR_ENTRY_HEIGHT;
		if ((int) i == hovered) {
			SDL_Rect highlight = { rect.x + 1, y, rect.w - 2, MENUBAR_ENTRY_HEIGHT };
			setMenuColor(renderer, 68, 81, 101);
			SDL_RenderFillRect(renderer, &highlight);
		}
		bool active = (int) i == selected || (int) i == selectedSecond ||
			(int) i == selectedThird || (int) i == selectedFourth ||
			(int) i == selectedFifth || (int) i == selectedSixth;
		standaloneFontDrawText(renderer, labels[i], rect.x + 8,
			y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2,
			active ? 169 : 220, active ? 220 : 225, active ? 174 : 233);
	}
}

static void drawContrastGrid(SDL_Renderer* renderer, SDL_Rect rect, int hovered, int selected) {
	setMenuColor(renderer, 38, 43, 55);
	SDL_RenderFillRect(renderer, &rect);
	setMenuColor(renderer, 83, 91, 108);
	SDL_RenderDrawRect(renderer, &rect);
	for (int entry = 0; entry < CONTRAST_ROWS * CONTRAST_COLUMNS; ++entry) {
		int row = entry / CONTRAST_COLUMNS;
		int column = entry % CONTRAST_COLUMNS;
		int cellX = rect.x + CONTRAST_LEFT_PADDING +
			column * (CONTRAST_CELL_WIDTH + CONTRAST_COLUMN_GAP);
		int y = rect.y + 2 + row * MENUBAR_ENTRY_HEIGHT;
		if (entry == hovered) {
			SDL_Rect highlight = { cellX, y, CONTRAST_CELL_WIDTH, MENUBAR_ENTRY_HEIGHT };
			setMenuColor(renderer, 68, 81, 101);
			SDL_RenderFillRect(renderer, &highlight);
		}
		bool active = entry == selected;
		int labelWidth = standaloneFontTextWidth(contrastEntries[entry]);
		standaloneFontDrawText(renderer, contrastEntries[entry],
			cellX + CONTRAST_CELL_WIDTH - labelWidth,
			y + (MENUBAR_ENTRY_HEIGHT - 6 * STANDALONE_FONT_SCALE) / 2,
			active ? 169 : 220, active ? 220 : 225, active ? 174 : 233);
	}
}

void menubarDraw(SDL_Renderer* renderer, const struct Menubar* menu, int windowWidth,
	bool paused) {
	(void) paused;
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
		SDL_Rect dropdown = menuDropdownRect(menu->active, windowWidth);
		if (menu->active == MENU_AUDIO) {
			const char* audioDisplayEntries[] = { "VOLUME", menu->muted ? "UNMUTE" : "MUTE", "OUTPUT" };
			drawDropdown(renderer, dropdown, audioDisplayEntries,
				menuEntryCounts[menu->active], menu->hoveredEntry,
				menu->muted ? 1 : -1, -1, -1, -1, -1, -1);
		} else drawDropdown(renderer, dropdown, menuEntries[menu->active],
			menuEntryCounts[menu->active], menu->hoveredEntry,
			menu->active == MENU_DEBUG && menu->fullFramebuffer ? 0 : -1,
			menu->active == MENU_DEBUG && menu->memoryMap ? 1 : -1,
			menu->active == MENU_DEBUG && menu->condensedMemoryMap ? 2 : -1,
			menu->active == MENU_DEBUG && menu->vramMap ? 3 : -1,
			menu->active == MENU_DEBUG && menu->systemState ? 4 : -1,
			menu->active == MENU_DEBUG && menu->lcdUartAy ? 5 : -1);
	}
	if ((menu->active == MENU_VIDEO || menu->active == MENU_AUDIO ||
		(menu->active == MENU_GAME && menu->submenu != SUBMENU_NONE)) &&
		menu->submenu != SUBMENU_NONE) {
		struct SubmenuEntries entries = submenuEntries(menu->submenu);
		SDL_Rect submenu = submenuRect(menu, windowWidth);
		if (menu->submenu == SUBMENU_PALETTE)
			drawPaletteSubmenu(renderer, submenu, menu->hoveredSubentry,
				menu->selectedPalette);
		else if (menu->submenu == SUBMENU_CONTRAST)
			drawContrastGrid(renderer, submenu, menu->hoveredSubentry,
				menu->selectedContrast);
		else {
			int selected = menu->submenu == SUBMENU_CONTRAST ? menu->selectedContrast :
				menu->submenu == SUBMENU_GHOSTING ? menu->selectedGhosting :
				menu->submenu == SUBMENU_FLICKER ? menu->selectedFlicker :
				menu->submenu == SUBMENU_VOLUME ?
					(menu->selectedVolume >= 0 ? menu->selectedVolume / 10 : -1) :
				menu->submenu == SUBMENU_AUDIO_OUTPUT ? menu->selectedAudioOutput :
				menu->submenu == SUBMENU_MAX_FF_SPEED ? menu->selectedFastForwardSpeed : -1;
			drawDropdown(renderer, submenu, entries.labels, entries.count,
				menu->hoveredSubentry, selected, -1, -1, -1, -1, -1);
		}
	}
}

void menubarInit(struct Menubar* menubar) {
	menubar->active = menubar->submenu = -1;
	menubar->hoveredEntry = menubar->hoveredSubentry = -1;
	menubar->selectedPalette = menubar->selectedContrast = -1;
	menubar->selectedGhosting = menubar->selectedFlicker = -1;
	menubar->selectedVolume = menubar->selectedAudioOutput = -1;
	menubar->selectedFastForwardSpeed = -1;
	menubar->muted = false;
	menubar->fullFramebuffer = false;
	menubar->memoryMap = false;
	menubar->condensedMemoryMap = false;
	menubar->vramMap = false;
	menubar->systemState = false;
	menubar->lcdUartAy = false;
}

bool menubarIsOpen(const struct Menubar* menubar) {
	return menubar->active >= 0;
}

void menubarClose(struct Menubar* menubar) {
	closeMenu(menubar);
}

void menubarToggleGame(struct Menubar* menubar) {
	menubar->active = menubar->active == MENU_GAME ? -1 : MENU_GAME;
	menubar->submenu = -1;
	menubar->hoveredEntry = menubar->hoveredSubentry = -1;
}

void menubarSetVideoSelection(struct Menubar* menubar, int palette, int contrast,
	int ghosting, int flicker) {
	menubar->selectedPalette = palette;
	menubar->selectedContrast = contrast;
	menubar->selectedGhosting = ghosting;
	menubar->selectedFlicker = flicker;
}

void menubarSetAudioSelection(struct Menubar* menubar, int volume, int output, bool muted) {
	menubar->selectedVolume = volume;
	menubar->selectedAudioOutput = output;
	menubar->muted = muted;
}

void menubarSetFastForwardSpeed(struct Menubar* menubar, int speed) {
	menubar->selectedFastForwardSpeed = speed;
}

void menubarSetDebugSelection(struct Menubar* menubar, bool fullFramebuffer, bool memoryMap,
	bool condensedMemoryMap, bool vramMap, bool systemState, bool lcdUartAy) {
	menubar->fullFramebuffer = fullFramebuffer;
	menubar->memoryMap = memoryMap;
	menubar->condensedMemoryMap = condensedMemoryMap;
	menubar->vramMap = vramMap;
	menubar->systemState = systemState;
	menubar->lcdUartAy = lcdUartAy;
}
