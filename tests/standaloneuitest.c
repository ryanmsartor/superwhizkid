/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "controls.h"
#include "font.h"
#include "menubar.h"
#include "memorymap.h"
#include "terminus-font.h"
#include "vrammap.h"
#include "registers.h"
#include "link-mode.h"

#include "core/gamate.h"

#include <assert.h>
#include <string.h>

static SDL_Event keyEvent(SDL_Scancode key) {
	SDL_Event event;
	memset(&event, 0, sizeof(event));
	event.type = SDL_KEYDOWN;
	event.key.keysym.scancode = key;
	return event;
}

static SDL_Event clickEvent(int x, int y) {
	SDL_Event event;
	memset(&event, 0, sizeof(event));
	event.type = SDL_MOUSEBUTTONDOWN;
	event.button.button = SDL_BUTTON_LEFT;
	event.button.x = x;
	event.button.y = y;
	return event;
}

static void testControls(void) {
	struct StandaloneControls controls;
	standaloneControlsInit(&controls);
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_UP) == SDL_SCANCODE_UP);
	assert(!standaloneControlsGetTapLatch(&controls));
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_A) == SDL_SCANCODE_X);
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_FAST_FORWARD) == SDL_SCANCODE_F);
	assert(standaloneControlsKeyMatches(&controls, SWK_CONTROL_FAST_FORWARD, SDL_SCANCODE_F));
	standaloneControlsSetKey(&controls, SWK_CONTROL_FAST_FORWARD, SDL_SCANCODE_G);
	assert(standaloneControlsKeyMatches(&controls, SWK_CONTROL_FAST_FORWARD, SDL_SCANCODE_G));
	assert(!standaloneControlsKeyMatches(&controls, SWK_CONTROL_FAST_FORWARD, SDL_SCANCODE_F));
	standaloneControlsSetKey(&controls, SWK_CONTROL_FAST_FORWARD, SDL_SCANCODE_F);
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_COUNT) == SDL_SCANCODE_UNKNOWN);
	assert(standaloneControlsActionFromConfigKey("keyboard_contrast_down") ==
		SWK_CONTROL_CONTRAST_DOWN);
	assert(standaloneControlsActionFromConfigKey("keyboard_fast_forward") ==
		SWK_CONTROL_FAST_FORWARD);
	assert(standaloneControlsActionFromConfigKey("unknown") == -1);
	assert(!strcmp(standaloneControlsConfigKey(SWK_CONTROL_START), "keyboard_start"));
	assert(!strcmp(standaloneControlsName(SWK_CONTROL_B), "B"));
	assert(standaloneControlsAcceptKey(&controls, SDL_SCANCODE_X));
	assert(standaloneControlsAcceptKey(&controls, SDL_SCANCODE_RETURN));
	assert(standaloneControlsAcceptKey(&controls, SDL_SCANCODE_SPACE));
	assert(standaloneControlsBackKey(&controls, SDL_SCANCODE_Z));
	assert(!standaloneControlsBackKey(&controls, SDL_SCANCODE_X));

	char name[32];
	standaloneControlsKeyName(SDL_SCANCODE_W, name, sizeof(name));
	assert(!strcmp(name, "W"));
	assert(standaloneControlsParseKey(name) == SDL_SCANCODE_W);
	assert(standaloneControlsParseKey("UNBOUND") == SDL_SCANCODE_UNKNOWN);
	standaloneControlsKeyName(SDL_SCANCODE_UNKNOWN, name, sizeof(name));
	assert(!strcmp(name, "UNBOUND"));

	struct StandaloneControls playerTwo;
	standaloneControlsInitPlayerTwo(&playerTwo);
	assert(standaloneControlsGetKey(&playerTwo, SWK_CONTROL_UP) == SDL_SCANCODE_W);
	assert(standaloneControlsGetKey(&playerTwo, SWK_CONTROL_A) == SDL_SCANCODE_J);
	assert(standaloneControlsGetKey(&playerTwo, SWK_CONTROL_START) == SDL_SCANCODE_SPACE);
	assert(standaloneControlsActionFromPlayerTwoConfigKey("player2_keyboard_select") ==
		SWK_CONTROL_SELECT);
	assert(!strcmp(standaloneControlsPlayerTwoConfigKey(SWK_CONTROL_B),
		"player2_keyboard_b"));
	Uint8 keyState[SDL_NUM_SCANCODES] = { 0 };
	keyState[SDL_SCANCODE_W] = 1;
	keyState[SDL_SCANCODE_J] = 1;
	assert(standaloneControlsReadGamateButtonsFromKeyboardState(&controls, keyState) ==
		0xFF);
	assert(standaloneControlsReadGamateButtonsFromKeyboardState(&playerTwo, keyState) ==
		(uint8_t) ~((1u << 0) | (1u << 4)));

	standaloneControlsOpen(&controls);
	SDL_Event click = clickEvent(170, 69); /* first row with a short window */
	assert(standaloneControlsHandleEvent(&controls, &click, 240, 200) == SWK_CONTROLS_NO_CHANGE);
	assert(controls.captureAction == SWK_CONTROL_UP);
	SDL_Event key = keyEvent(SDL_SCANCODE_F11);
	assert(standaloneControlsHandleEvent(&controls, &key, 240, 200) == SWK_CONTROLS_NO_CHANGE);
	assert(controls.rejectedKey && controls.captureAction == SWK_CONTROL_UP);
	key = keyEvent(SDL_SCANCODE_W);
	assert(standaloneControlsHandleEvent(&controls, &key, 240, 200) == SWK_CONTROLS_KEY_CHANGED);
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_UP) == SDL_SCANCODE_W);
	assert(!controls.rejectedKey && controls.captureAction == -1);

	click = clickEvent(170, 69);
	standaloneControlsHandleEvent(&controls, &click, 240, 200);
	key = keyEvent(SDL_SCANCODE_ESCAPE);
	assert(standaloneControlsHandleEvent(&controls, &key, 240, 200) == SWK_CONTROLS_NO_CHANGE);
	assert(controls.captureAction == -1 && standaloneControlsIsOpen(&controls));
	click = clickEvent(170, 69);
	standaloneControlsHandleEvent(&controls, &click, 240, 200);
	key = keyEvent(SDL_SCANCODE_DELETE);
	assert(standaloneControlsHandleEvent(&controls, &key, 240, 200) == SWK_CONTROLS_KEY_CHANGED);
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_UP) == SDL_SCANCODE_UNKNOWN);

	SDL_Event wheel;
	memset(&wheel, 0, sizeof(wheel));
	wheel.type = SDL_MOUSEWHEEL;
	wheel.wheel.y = -2;
	standaloneControlsHandleEvent(&controls, &wheel, 240, 200);
	assert(controls.scroll > 0);
	wheel.wheel.direction = SDL_MOUSEWHEEL_FLIPPED;
	standaloneControlsHandleEvent(&controls, &wheel, 240, 200);
	assert(controls.scroll == 0);

	click = clickEvent(20, 115);
	assert(standaloneControlsHandleEvent(&controls, &click, 240, 200) ==
		SWK_CONTROLS_TAP_LATCH_CHANGED);
	assert(standaloneControlsGetTapLatch(&controls));
	assert(standaloneControlsGetKey(&controls, SWK_CONTROL_UP) == SDL_SCANCODE_UNKNOWN);
	click = clickEvent(20, 115);
	assert(standaloneControlsHandleEvent(&controls, &click, 240, 200) ==
		SWK_CONTROLS_TAP_LATCH_CHANGED);
	assert(!standaloneControlsGetTapLatch(&controls));
	click = clickEvent(20, 115);
	standaloneControlsHandleEvent(&controls, &click, 240, 200);
	click = clickEvent(20, 141);
	assert(standaloneControlsHandleEvent(&controls, &click, 240, 200) ==
		SWK_CONTROLS_DEFAULTS_RESTORED);
	assert(!standaloneControlsGetTapLatch(&controls));
	static const SDL_Scancode defaults[SWK_CONTROL_COUNT] = {
		SDL_SCANCODE_UP, SDL_SCANCODE_DOWN, SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT,
		SDL_SCANCODE_X, SDL_SCANCODE_Z, SDL_SCANCODE_RETURN, SDL_SCANCODE_RSHIFT,
		SDL_SCANCODE_W, SDL_SCANCODE_Q, SDL_SCANCODE_F
	};
	for (int action = 0; action < SWK_CONTROL_COUNT; action++)
		assert(standaloneControlsGetKey(&controls, action) == defaults[action]);

	click = clickEvent(1000, 1000);
	standaloneControlsHandleEvent(&controls, &click, 800, 600);
	key = keyEvent(SDL_SCANCODE_ESCAPE);
	assert(standaloneControlsHandleEvent(&controls, &key, 800, 600) == SWK_CONTROLS_CLOSED);
	assert(!standaloneControlsIsOpen(&controls));
}

static void testLinkMode(void) {
	struct Gamate first, second;
	struct StandaloneLink link;
	gamateInit(&first);
	gamateInit(&second);
	standaloneLinkInit(&link, &first, &second);

	first.linkBitCallback(first.linkBitContext, true);
	assert(first.diagnostics.uartReceivedBits == 0);
	assert(second.diagnostics.uartReceivedBits == 1);
	assert(second.uartRx == 1);
	second.linkBitCallback(second.linkBitContext, false);
	assert(first.diagnostics.uartReceivedBits == 1);
	assert(first.uartRx == 0);

	for (unsigned i = 0; i < 7; ++i)
		first.linkBitCallback(first.linkBitContext, false);
	assert(second.uartRx == 0x80);
	assert(second.diagnostics.uartReceivedBits == 8);
	assert(second.nmi);
	gamateFree(&first);
	gamateFree(&second);
}

static int tileX(unsigned tile) {
	static const char* const titles[] = { "GAME", "VIDEO", "AUDIO", "CONTROLS", "DEBUG" };
	int x = 8;
	for (unsigned i = 0; i < tile; i++) x += standaloneFontTextWidth(titles[i]) + 14;
	return x + 1;
}

static int menuRowY(unsigned row) {
	return MENUBAR_HEIGHT + 3 + (int) row * MENUBAR_ENTRY_HEIGHT;
}

static int clickSubentry(struct Menubar* menu, unsigned tile, unsigned parentRow,
	unsigned entry, const char* widestParentLabel) {
	menubarHandleClick(menu, tileX(tile), 5, 800, false);
	assert(menubarHandleClick(menu, tileX(tile), menuRowY(parentRow), 800, false) ==
		MENUBAR_ACTION_NONE);
	int parentWidth = standaloneFontTextWidth(widestParentLabel) + 20;
	if (parentWidth < 120) parentWidth = 120;
	int y = MENUBAR_HEIGHT + 5 + (int) parentRow * MENUBAR_ENTRY_HEIGHT +
		(int) entry * MENUBAR_ENTRY_HEIGHT;
	return menubarHandleClick(menu, tileX(tile) + parentWidth + 1, y, 800, false);
}

static int clickContrastEntry(struct Menubar* menu, unsigned entry) {
	menubarHandleClick(menu, tileX(1), 5, 800, false);
	assert(menubarHandleClick(menu, tileX(1), menuRowY(2), 800, false) ==
		MENUBAR_ACTION_NONE);
	int parentWidth = standaloneFontTextWidth("FLICKER REDUCTION") + 20;
	int column = (int) (entry % 4);
	int row = (int) (entry / 4);
	int x = tileX(1) + parentWidth + 1 + 8 + column * 46 + 11;
	int y = MENUBAR_HEIGHT + 2 + 2 * MENUBAR_ENTRY_HEIGHT + 2 + row * MENUBAR_ENTRY_HEIGHT + 1;
	return menubarHandleClick(menu, x, y, 800, false);
}

static void testMenubar(void) {
	struct Menubar menu;
	menubarInit(&menu);
	assert(!menubarIsOpen(&menu) && menubarMinimumWidth() > 100);
	menubarToggleGame(&menu);
	assert(menubarIsOpen(&menu));
	menubarToggleGame(&menu);
	assert(!menubarIsOpen(&menu));
	menubarSetVideoSelection(&menu, 2, 9, 3, 1);
	menubarSetAudioSelection(&menu, 70, 1, true);
	menubarSetDebugSelection(&menu, true, true, true, true, true, true, 2);
	assert(menu.selectedPalette == 2 && menu.selectedContrast == 9 &&
		menu.selectedGhosting == 3 && menu.selectedFlicker == 1);
	assert(menu.selectedVolume == 70 && menu.selectedAudioOutput == 1 && menu.muted);
	assert(menu.fullFramebuffer);
	assert(menu.memoryMap);
	assert(menu.condensedMemoryMap);
	assert(menu.vramMap);
	assert(menu.systemState);
	assert(menu.lcdUartAy);
	assert(menu.selectedFont == 2);

	menubarHandleClick(&menu, tileX(0), 5, 800, false);
	assert(menubarIsOpen(&menu));
	assert(menubarHandleClick(&menu, 9, menuRowY(0), 800, false) == MENUBAR_ACTION_PAUSE);
	assert(!menubarIsOpen(&menu));

	menubarHandleClick(&menu, tileX(0), 5, 800, false);
	assert(menubarHandleClick(&menu, 9, menuRowY(1), 800, false) == MENUBAR_ACTION_RESET);
	menubarHandleClick(&menu, tileX(0), 5, 800, false);
	assert(menubarHandleClick(&menu, 9, menuRowY(4), 800, false) == MENUBAR_ACTION_NONE);
	assert(menubarIsOpen(&menu));
	assert(menubarHandleClick(&menu, tileX(0) + 180,
		MENUBAR_HEIGHT + 2 + 4 * MENUBAR_ENTRY_HEIGHT + 3,
		800, false) == MENUBAR_ACTION_BIOS_BUILTIN);
	assert(clickSubentry(&menu, 0, 4, 1, "MAX FF SPD") == MENUBAR_ACTION_BIOS_BROWSE);
	assert(clickSubentry(&menu, 0, 5, 5, "MAX FF SPD") ==
		MENUBAR_ACTION_MAX_FF_SPEED_BASE + 5);
	for (unsigned slot = 0; slot < 5; slot++) {
		assert(clickSubentry(&menu, 0, 3, slot, "MAX FF SPD") ==
			MENUBAR_ACTION_STATE_LOAD_BASE + (int) slot);
		assert(clickSubentry(&menu, 0, 3, slot + 5, "MAX FF SPD") ==
			MENUBAR_ACTION_STATE_SAVE_BASE + (int) slot);
	}
	menubarHandleClick(&menu, tileX(0), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(0), menuRowY(2), 800, false) == MENUBAR_ACTION_LOAD);

	assert(clickSubentry(&menu, 1, 0, 0, "FLICKER REDUCTION") ==
		MENUBAR_ACTION_SCALE_BASE + 1);
	assert(clickSubentry(&menu, 1, 0, 6, "FLICKER REDUCTION") ==
		MENUBAR_ACTION_FULLSCREEN);
	assert(clickSubentry(&menu, 1, 1, 5, "FLICKER REDUCTION") ==
		MENUBAR_ACTION_PALETTE_BASE + 5);
	for (unsigned contrast = 0; contrast < 16; contrast++)
		assert(clickContrastEntry(&menu, contrast) ==
			MENUBAR_ACTION_CONTRAST_BASE + (int) contrast + 1);
	assert(clickSubentry(&menu, 1, 3, 5, "FLICKER REDUCTION") ==
		MENUBAR_ACTION_GHOSTING_BASE + 5);
	assert(clickSubentry(&menu, 1, 4, 4, "FLICKER REDUCTION") ==
		MENUBAR_ACTION_FLICKER_BASE + 4);
	menubarHandleClick(&menu, tileX(1), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(1), menuRowY(5), 800, false) ==
		MENUBAR_ACTION_NONE);

	assert(clickSubentry(&menu, 2, 0, 7, "VOLUME") ==
		MENUBAR_ACTION_VOLUME_BASE + 70);
	assert(clickSubentry(&menu, 2, 2, 2, "VOLUME") ==
		MENUBAR_ACTION_AUDIO_OUTPUT_BASE + 2);
	menubarHandleClick(&menu, tileX(2), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(2), menuRowY(1), 800, false) ==
		MENUBAR_ACTION_MUTE_TOGGLE);
	menubarHandleClick(&menu, tileX(3), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(3), menuRowY(0), 800, false) ==
		MENUBAR_ACTION_CONTROLS);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(0), 800, false) ==
		MENUBAR_ACTION_DEBUG_FULL_FRAMEBUFFER);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(1), 800, false) ==
		MENUBAR_ACTION_DEBUG_MEMORY_MAP);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(2), 800, false) ==
		MENUBAR_ACTION_DEBUG_CONDENSED_MAP);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(3), 800, false) ==
		MENUBAR_ACTION_DEBUG_VRAM_MAP);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(4), 800, false) ==
		MENUBAR_ACTION_DEBUG_SYSTEM_STATE);
	menubarHandleClick(&menu, tileX(4), 5, 800, false);
	assert(menubarHandleClick(&menu, tileX(4), menuRowY(5), 800, false) ==
		MENUBAR_ACTION_DEBUG_LCD_UART_AY);

	struct StandaloneMemoryMap memoryMap;
	standaloneMemoryMapInit(&memoryMap);
	assert(!standaloneMemoryMapIsEnabled(&memoryMap));
	assert(!standaloneMemoryMapIsCondensed(&memoryMap));
	assert(standaloneMemoryMapTotalRows(&memoryMap) == 8199);
	standaloneMemoryMapSetEnabled(&memoryMap, true);
	SDL_Rect mapRect = { 0, MENUBAR_HEIGHT, STANDALONE_MEMORY_MAP_WIDTH, 600 - MENUBAR_HEIGHT };
	assert(standaloneMemoryMapVisibleRows(mapRect) == 30);
	standaloneMemoryMapSetCondensed(&memoryMap, true);
	assert(standaloneMemoryMapIsCondensed(&memoryMap));
	assert(standaloneMemoryMapTotalRows(&memoryMap) == 4807);
	standaloneMemoryMapSetCondensed(&memoryMap, false);
	assert(!standaloneMemoryMapIsCondensed(&memoryMap));
	SDL_Event wheel = { 0 };
	wheel.type = SDL_MOUSEWHEEL;
	wheel.wheel.y = -1;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &wheel, mapRect, 12, 100));
	assert(standaloneMemoryMapFirstRow(&memoryMap) == 3);
	SDL_Event key = keyEvent(SDL_SCANCODE_PAGEUP);
	key.key.keysym.sym = SDLK_PAGEUP;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &key, mapRect, 12, 100));
	assert(standaloneMemoryMapFirstRow(&memoryMap) == 0);
	key = keyEvent(SDL_SCANCODE_END);
	key.key.keysym.sym = SDLK_END;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &key, mapRect, 12, 100));
	assert(standaloneMemoryMapFirstRow(&memoryMap) ==
		standaloneMemoryMapMaximumScroll(&memoryMap, mapRect));
	key = keyEvent(SDL_SCANCODE_HOME);
	key.key.keysym.sym = SDLK_HOME;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &key, mapRect, 12, 100));
	SDL_Event mouse = { 0 };
	mouse.type = SDL_MOUSEBUTTONDOWN;
	mouse.button.button = SDL_BUTTON_LEFT;
	mouse.button.x = STANDALONE_MEMORY_MAP_WIDTH - 6;
	mouse.button.y = MENUBAR_HEIGHT + 22 + 2 + 6;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &mouse, mapRect,
		mouse.button.x, mouse.button.y));
	assert(memoryMap.scrollbarDragging);
	SDL_Rect track = { 0, 0, 0, 0 };
	track.y = MENUBAR_HEIGHT + 22 + 2;
	track.h = mapRect.h - 22 - 4;
	int thumbHeight = 18;
	int dragOffset = 6;
	SDL_Event motion = { 0 };
	motion.type = SDL_MOUSEMOTION;
	motion.motion.y = track.y + track.h - thumbHeight + dragOffset;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &motion, mapRect,
		mouse.button.x, motion.motion.y));
	assert(standaloneMemoryMapFirstRow(&memoryMap) ==
		standaloneMemoryMapMaximumScroll(&memoryMap, mapRect));
	SDL_Event release = { 0 };
	release.type = SDL_MOUSEBUTTONUP;
	release.button.button = SDL_BUTTON_LEFT;
	assert(standaloneMemoryMapHandleEvent(&memoryMap, &release, mapRect, 1000, 1000));
	assert(!memoryMap.scrollbarDragging);
	standaloneMemoryMapSetEnabled(&memoryMap, false);
	assert(!standaloneMemoryMapFirstRow(&memoryMap));

	struct StandaloneVramMap vramMap;
	standaloneVramMapInit(&vramMap);
	assert(!standaloneVramMapIsEnabled(&vramMap));
	assert(standaloneVramMapTotalRows() == 2048);
	standaloneVramMapSetEnabled(&vramMap, true);
	assert(standaloneVramMapIsEnabled(&vramMap));
	assert(standaloneVramMapVisibleRows(mapRect) == 29);
	SDL_Event vramWheel = { 0 };
	vramWheel.type = SDL_MOUSEWHEEL;
	vramWheel.wheel.y = -1;
	assert(standaloneVramMapHandleEvent(&vramMap, &vramWheel, mapRect, 12, 100));
	assert(standaloneVramMapFirstRow(&vramMap) == 3);
	standaloneVramMapSetEnabled(&vramMap, false);
	assert(!standaloneVramMapFirstRow(&vramMap));

	struct Gamate highlightGamate;
	gamateInit(&highlightGamate);
	uint8_t highlights[STANDALONE_VRAM_SIZE];
	standaloneVramMapBuildHighlights(&highlightGamate, highlights);
	assert(highlights[0x0280] == STANDALONE_VRAM_MAP_SCROLLABLE);
	assert(highlights[0x0281] == STANDALONE_VRAM_MAP_SCROLLABLE);
	assert(highlights[0x3E00] == STANDALONE_VRAM_MAP_UNHIGHLIGHTED);
	highlightGamate.window = true;
	standaloneVramMapBuildHighlights(&highlightGamate, highlights);
	assert(highlights[0x3400] == STANDALONE_VRAM_MAP_FIXED_WINDOW);
	assert(highlights[0x3401] == STANDALONE_VRAM_MAP_FIXED_WINDOW);
	assert(highlights[0x0680] == STANDALONE_VRAM_MAP_SCROLLABLE);
	highlightGamate.window = false;
	highlightGamate.scrollY = 0xF0;
	standaloneVramMapBuildHighlights(&highlightGamate, highlights);
	assert(highlights[0x3E00] == STANDALONE_VRAM_MAP_FIXED_WINDOW);
	assert(highlights[0x0000] == STANDALONE_VRAM_MAP_SCROLLABLE);
	gamateFree(&highlightGamate);

	menubarHandleClick(&menu, tileX(0), 5, 800, false);
	menubarHandleMotion(&menu, tileX(0), menuRowY(3), 800, false);
	assert(menubarIsOpen(&menu));
	menubarClose(&menu);
	assert(!menubarIsOpen(&menu));
}

static void testDrawing(void) {
	SDL_Surface* surface = SDL_CreateRGBSurfaceWithFormat(0, 900, 600, 32,
		SDL_PIXELFORMAT_RGBA32);
	assert(surface);
	SDL_Renderer* renderer = SDL_CreateSoftwareRenderer(surface);
	assert(renderer);
	struct Menubar menu;
	menubarInit(&menu);
	menubarDraw(renderer, &menu, 800, false);
	menubarToggleGame(&menu);
	menubarDraw(renderer, &menu, 800, false);
	menubarHandleMotion(&menu, tileX(0), menuRowY(3), 800, false);
	menubarDraw(renderer, &menu, 800, false);
	menubarClose(&menu);
	menubarHandleClick(&menu, tileX(1), 5, 800, false);
	menubarHandleClick(&menu, tileX(1), menuRowY(1), 800, false);
	menubarHandleMotion(&menu, tileX(1) + 300,
		MENUBAR_HEIGHT + 2 + MENUBAR_ENTRY_HEIGHT + 5, 800, false);
	menubarDraw(renderer, &menu, 800, false);

	struct StandaloneControls controls;
	standaloneControlsInit(&controls);
	standaloneControlsOpen(&controls);
	standaloneControlsDraw(renderer, &controls, 800, 600);
	struct Gamate gamate;
	gamateInit(&gamate);
	struct StandaloneMemoryMap memoryMap;
	standaloneMemoryMapInit(&memoryMap);
	standaloneMemoryMapSetEnabled(&memoryMap, true);
	SDL_Rect mapRect = { 0, MENUBAR_HEIGHT, STANDALONE_MEMORY_MAP_WIDTH, 600 - MENUBAR_HEIGHT };
	standaloneTerminusFontDrawText(renderer, "TERMINUS 8X16", 8, 8, false, 255, 255, 255);
	standaloneTerminusFontDrawText(renderer, "BOLD SECTION", 8, 28, true, 255, 255, 255);
	standaloneMemoryMapDraw(renderer, &memoryMap, &gamate, mapRect);
	struct StandaloneVramMap vramMap;
	standaloneVramMapInit(&vramMap);
	standaloneVramMapSetEnabled(&vramMap, true);
	SDL_Rect vramRect = { 900 - STANDALONE_VRAM_MAP_WIDTH, MENUBAR_HEIGHT,
		STANDALONE_VRAM_MAP_WIDTH, 600 - MENUBAR_HEIGHT };
	standaloneVramMapDraw(renderer, &vramMap, &gamate, vramRect);
	SDL_Rect registersRect = { STANDALONE_MEMORY_MAP_WIDTH, MENUBAR_HEIGHT,
		372, STANDALONE_REGISTERS_PANEL_HEIGHT };
	standaloneRegistersDrawSystem(renderer, &gamate, registersRect);
	registersRect.y = 600 - STANDALONE_REGISTERS_PANEL_HEIGHT;
	standaloneRegistersDrawPeripherals(renderer, &gamate, registersRect);
	gamateFree(&gamate);
	SDL_DestroyRenderer(renderer);
	SDL_FreeSurface(surface);
}

int main(int argc, char** argv) {
	(void) argc;
	(void) argv;
	assert(SDL_Init(0) == 0);
	testControls();
	testLinkMode();
	testMenubar();
	testDrawing();
	SDL_Quit();
	return 0;
}
