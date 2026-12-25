/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_MENUBAR_H
#define SUPERWHIZKID_STANDALONE_MENUBAR_H

#include <SDL.h>

#include <stdbool.h>

enum {
	MENUBAR_HEIGHT = 26,
	MENUBAR_ENTRY_HEIGHT = 22,
	MENUBAR_ACTION_NONE = 0,
	MENUBAR_ACTION_PAUSE = 1,
	MENUBAR_ACTION_RESET = 2,
	MENUBAR_ACTION_LOAD = 3,
	MENUBAR_ACTION_SCALE_BASE = 100,
	MENUBAR_ACTION_FULLSCREEN = 200,
	MENUBAR_ACTION_PALETTE_BASE = 300,
	MENUBAR_ACTION_CONTRAST_BASE = 320,
	MENUBAR_ACTION_GHOSTING_BASE = 340,
	MENUBAR_ACTION_FLICKER_BASE = 350,
	MENUBAR_ACTION_MUTE_TOGGLE = 400,
	MENUBAR_ACTION_VOLUME_BASE = 500,
	MENUBAR_ACTION_AUDIO_OUTPUT_BASE = 430,
	MENUBAR_ACTION_CONTROLS = 700,
	MENUBAR_ACTION_BIOS_BUILTIN = 800,
	MENUBAR_ACTION_BIOS_BROWSE = 801,
	MENUBAR_ACTION_MAX_FF_SPEED_BASE = 820,
	MENUBAR_ACTION_STATE_LOAD_BASE = 1100,
	MENUBAR_ACTION_STATE_SAVE_BASE = 1200,
	MENUBAR_ACTION_DEBUG_FULL_FRAMEBUFFER = 900,
	MENUBAR_ACTION_DEBUG_MEMORY_MAP = 901,
	MENUBAR_ACTION_DEBUG_CONDENSED_MAP = 902,
	MENUBAR_ACTION_DEBUG_VRAM_MAP = 903,
	MENUBAR_ACTION_DEBUG_SYSTEM_STATE = 904,
	MENUBAR_ACTION_DEBUG_LCD_UART_AY = 905,
	MENUBAR_ACTION_FONT_BASE = 1000
};

struct Menubar {
	int active, submenu, hoveredEntry, hoveredSubentry;
	int selectedPalette, selectedContrast, selectedGhosting, selectedFlicker, selectedFont;
	int selectedVolume, selectedAudioOutput, selectedFastForwardSpeed;
	bool muted, fullFramebuffer, memoryMap, condensedMemoryMap, vramMap;
	bool systemState, lcdUartAy;
};

void menubarInit(struct Menubar* menubar);
bool menubarIsOpen(const struct Menubar* menubar);
void menubarClose(struct Menubar* menubar);
void menubarToggleGame(struct Menubar* menubar);
void menubarSetVideoSelection(struct Menubar* menubar, int palette, int contrast,
	int ghosting, int flicker);
void menubarSetAudioSelection(struct Menubar* menubar, int volume, int output, bool muted);
void menubarSetFastForwardSpeed(struct Menubar* menubar, int speed);
void menubarSetDebugSelection(struct Menubar* menubar, bool fullFramebuffer, bool memoryMap,
	bool condensedMemoryMap, bool vramMap, bool systemState, bool lcdUartAy, int fontSize);
int menubarMinimumWidth(void);
int menubarHandleClick(struct Menubar* menubar, int x, int y,
	int windowWidth, bool gamePaused);
void menubarHandleMotion(struct Menubar* menubar, int x, int y,
	int windowWidth, bool gamePaused);
void menubarDraw(SDL_Renderer* renderer, const struct Menubar* menubar,
	int windowWidth, bool gamePaused);

#endif
