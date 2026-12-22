/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "controls.h"
#include "font.h"
#include "menubar.h"

#include <stdio.h>
#include <string.h>

enum { CONTROLS_ROW_HEIGHT = 22, SETTINGS_ROW_HEIGHT = 22 };

static const char* const controlNames[SWK_CONTROL_COUNT] = {
	"UP", "DOWN", "LEFT", "RIGHT", "A", "B", "START", "SELECT",
	"CONTRAST UP", "CONTRAST DOWN", "FAST FORWARD"
};
static const char* const controlConfigKeys[SWK_CONTROL_COUNT] = {
	"keyboard_up", "keyboard_down", "keyboard_left", "keyboard_right",
	"keyboard_a", "keyboard_b", "keyboard_start", "keyboard_select",
	"keyboard_contrast_up", "keyboard_contrast_down", "keyboard_fast_forward"
};
static const char* const playerTwoControlConfigKeys[SWK_CONTROL_COUNT] = {
	"player2_keyboard_up", "player2_keyboard_down", "player2_keyboard_left",
	"player2_keyboard_right", "player2_keyboard_a", "player2_keyboard_b",
	"player2_keyboard_start", "player2_keyboard_select",
	"player2_keyboard_contrast_up", "player2_keyboard_contrast_down",
	"player2_keyboard_fast_forward"
};
static const SDL_Scancode defaultKeys[SWK_CONTROL_COUNT] = {
	SDL_SCANCODE_UP, SDL_SCANCODE_DOWN, SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT,
	SDL_SCANCODE_X, SDL_SCANCODE_Z, SDL_SCANCODE_RETURN, SDL_SCANCODE_RSHIFT,
	SDL_SCANCODE_W, SDL_SCANCODE_Q, SDL_SCANCODE_F
};
static const SDL_Scancode playerTwoDefaultKeys[SWK_CONTROL_COUNT] = {
	SDL_SCANCODE_W, SDL_SCANCODE_S, SDL_SCANCODE_A, SDL_SCANCODE_D,
	SDL_SCANCODE_J, SDL_SCANCODE_K, SDL_SCANCODE_SPACE, SDL_SCANCODE_LSHIFT,
	SDL_SCANCODE_UNKNOWN, SDL_SCANCODE_UNKNOWN, SDL_SCANCODE_UNKNOWN
};

static void setColor(SDL_Renderer* renderer, Uint8 r, Uint8 g, Uint8 b) {
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
}

static SDL_Rect editorRect(int windowWidth, int windowHeight) {
	int width = windowWidth < 520 ? windowWidth - 16 : 500;
	int availableHeight = windowHeight - MENUBAR_HEIGHT - 16;
	int height = availableHeight < 360 ? availableHeight : 360;
	if (width < 1) width = 1;
	if (height < 1) height = 1;
	return (SDL_Rect) { (windowWidth - width) / 2,
		MENUBAR_HEIGHT + 8 + (availableHeight - height) / 2, width, height };
}

static SDL_Rect closeRect(SDL_Rect panel) {
	return (SDL_Rect) { panel.x + panel.w - 32, panel.y + 5, 24, 18 };
}

static bool inside(int x, int y, SDL_Rect rect) {
	return x >= rect.x && x < rect.x + rect.w && y >= rect.y && y < rect.y + rect.h;
}

static SDL_Rect settingsRect(SDL_Rect panel, unsigned row) {
	return (SDL_Rect) { panel.x + 8, panel.y + panel.h - 78 + (int) row * 26,
		panel.w - 16, SETTINGS_ROW_HEIGHT };
}

static void listLayout(SDL_Rect panel, int* listY, int* visibleRows) {
	*listY = panel.y + 34;
	int settingsY = panel.y + panel.h - 78;
	*visibleRows = (settingsY - *listY - 8) / CONTROLS_ROW_HEIGHT;
	if (*visibleRows < 1) *visibleRows = 1;
	if (*visibleRows > SWK_CONTROL_COUNT) *visibleRows = SWK_CONTROL_COUNT;
}

static int maxScroll(int visibleRows) {
	int maximum = SWK_CONTROL_COUNT - visibleRows;
	return maximum > 0 ? maximum : 0;
}

void standaloneControlsInit(struct StandaloneControls* controls) {
	memset(controls, 0, sizeof(*controls));
	memcpy(controls->keys, defaultKeys, sizeof(defaultKeys));
	controls->captureAction = -1;
}

void standaloneControlsInitPlayerTwo(struct StandaloneControls* controls) {
	memset(controls, 0, sizeof(*controls));
	memcpy(controls->keys, playerTwoDefaultKeys, sizeof(playerTwoDefaultKeys));
	controls->captureAction = -1;
}

void standaloneControlsRestoreDefaults(struct StandaloneControls* controls) {
	memcpy(controls->keys, defaultKeys, sizeof(defaultKeys));
	controls->scroll = 0;
	controls->captureAction = -1;
	controls->rejectedKey = false;
	controls->tapLatch = false;
}

bool standaloneControlsGetTapLatch(const struct StandaloneControls* controls) {
	return controls->tapLatch;
}

void standaloneControlsSetTapLatch(struct StandaloneControls* controls, bool enabled) {
	controls->tapLatch = enabled;
}

void standaloneControlsOpen(struct StandaloneControls* controls) {
	controls->open = true;
	controls->scroll = 0;
	controls->captureAction = -1;
	controls->rejectedKey = false;
}

bool standaloneControlsIsOpen(const struct StandaloneControls* controls) {
	return controls->open;
}

SDL_Scancode standaloneControlsGetKey(const struct StandaloneControls* controls,
	enum StandaloneControlAction action) {
	return action >= 0 && action < SWK_CONTROL_COUNT ? controls->keys[action] : SDL_SCANCODE_UNKNOWN;
}

void standaloneControlsSetKey(struct StandaloneControls* controls,
	enum StandaloneControlAction action, SDL_Scancode key) {
	if (action >= 0 && action < SWK_CONTROL_COUNT) controls->keys[action] = key;
}

int standaloneControlsActionFromConfigKey(const char* key) {
	for (int action = 0; action < SWK_CONTROL_COUNT; ++action)
		if (!strcmp(key, controlConfigKeys[action])) return action;
	return -1;
}

int standaloneControlsActionFromPlayerTwoConfigKey(const char* key) {
	for (int action = 0; action < SWK_CONTROL_COUNT; ++action)
		if (!strcmp(key, playerTwoControlConfigKeys[action])) return action;
	return -1;
}

const char* standaloneControlsConfigKey(enum StandaloneControlAction action) {
	return action >= 0 && action < SWK_CONTROL_COUNT ? controlConfigKeys[action] : "";
}

const char* standaloneControlsPlayerTwoConfigKey(enum StandaloneControlAction action) {
	return action >= 0 && action < SWK_CONTROL_COUNT ? playerTwoControlConfigKeys[action] : "";
}

const char* standaloneControlsName(enum StandaloneControlAction action) {
	return action >= 0 && action < SWK_CONTROL_COUNT ? controlNames[action] : "";
}

void standaloneControlsKeyName(SDL_Scancode key, char* output, size_t capacity) {
	if (!capacity) return;
	const char* name = key == SDL_SCANCODE_UNKNOWN ? "UNBOUND" : SDL_GetScancodeName(key);
	if (!name || !*name) name = "UNBOUND";
	snprintf(output, capacity, "%s", name);
}

SDL_Scancode standaloneControlsParseKey(const char* name) {
	if (!strcmp(name, "UNBOUND")) return SDL_SCANCODE_UNKNOWN;
	return SDL_GetScancodeFromName(name);
}

bool standaloneControlsKeyMatches(const struct StandaloneControls* controls,
	enum StandaloneControlAction action, SDL_Scancode key) {
	return key != SDL_SCANCODE_UNKNOWN && standaloneControlsGetKey(controls, action) == key;
}

bool standaloneControlsAcceptKey(const struct StandaloneControls* controls, SDL_Scancode key) {
	return standaloneControlsKeyMatches(controls, SWK_CONTROL_A, key) ||
		standaloneControlsKeyMatches(controls, SWK_CONTROL_START, key) ||
		key == SDL_SCANCODE_SPACE;
}

bool standaloneControlsBackKey(const struct StandaloneControls* controls, SDL_Scancode key) {
	return standaloneControlsKeyMatches(controls, SWK_CONTROL_B, key);
}

bool standaloneControlsActionDown(const struct StandaloneControls* controls,
	enum StandaloneControlAction action) {
	SDL_Scancode key = standaloneControlsGetKey(controls, action);
	if (key == SDL_SCANCODE_UNKNOWN) return false;
	const Uint8* state = SDL_GetKeyboardState(NULL);
	return state[key] != 0;
}

uint8_t standaloneControlsReadGamateButtons(const struct StandaloneControls* controls) {
	uint8_t buttons = 0xFF;
	if (standaloneControlsActionDown(controls, SWK_CONTROL_UP)) buttons &= (uint8_t) ~(1u << 0);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_DOWN)) buttons &= (uint8_t) ~(1u << 1);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_LEFT)) buttons &= (uint8_t) ~(1u << 2);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_RIGHT)) buttons &= (uint8_t) ~(1u << 3);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_A)) buttons &= (uint8_t) ~(1u << 4);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_B)) buttons &= (uint8_t) ~(1u << 5);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_START)) buttons &= (uint8_t) ~(1u << 6);
	if (standaloneControlsActionDown(controls, SWK_CONTROL_SELECT)) buttons &= (uint8_t) ~(1u << 7);
	return buttons;
}

static bool reservedScancode(SDL_Scancode key) {
	return key == SDL_SCANCODE_ESCAPE || key == SDL_SCANCODE_F2 ||
		key == SDL_SCANCODE_F10 || key == SDL_SCANCODE_F11 || key == SDL_SCANCODE_P;
}

enum StandaloneControlsResult standaloneControlsHandleEvent(struct StandaloneControls* controls,
	const SDL_Event* event, int windowWidth, int windowHeight) {
	if (!controls->open) return SWK_CONTROLS_NO_CHANGE;
	if (event->type == SDL_KEYDOWN && !event->key.repeat) {
		SDL_Scancode key = event->key.keysym.scancode;
		if (controls->captureAction >= 0) {
			if (key == SDL_SCANCODE_ESCAPE) {
				controls->captureAction = -1;
				controls->rejectedKey = false;
			} else if (key == SDL_SCANCODE_BACKSPACE || key == SDL_SCANCODE_DELETE) {
				standaloneControlsSetKey(controls, controls->captureAction, SDL_SCANCODE_UNKNOWN);
				controls->captureAction = -1;
				controls->rejectedKey = false;
				return SWK_CONTROLS_KEY_CHANGED;
			} else if (reservedScancode(key) || key == SDL_SCANCODE_UNKNOWN) {
				controls->rejectedKey = true;
			} else {
				standaloneControlsSetKey(controls, controls->captureAction, key);
				controls->captureAction = -1;
				controls->rejectedKey = false;
				return SWK_CONTROLS_KEY_CHANGED;
			}
			return SWK_CONTROLS_NO_CHANGE;
		}
		if (key == SDL_SCANCODE_ESCAPE) {
			controls->open = false;
			return SWK_CONTROLS_CLOSED;
		}
		return SWK_CONTROLS_NO_CHANGE;
	}
	if (event->type == SDL_MOUSEWHEEL) {
		int listY, visibleRows;
		listLayout(editorRect(windowWidth, windowHeight), &listY, &visibleRows);
		int direction = event->wheel.y;
		if (event->wheel.direction == SDL_MOUSEWHEEL_FLIPPED) direction = -direction;
		controls->scroll -= direction;
		if (controls->scroll < 0) controls->scroll = 0;
		if (controls->scroll > maxScroll(visibleRows)) controls->scroll = maxScroll(visibleRows);
		return SWK_CONTROLS_NO_CHANGE;
	}
	if (event->type == SDL_MOUSEBUTTONDOWN && event->button.button == SDL_BUTTON_LEFT) {
		SDL_Rect panel = editorRect(windowWidth, windowHeight);
		if (inside(event->button.x, event->button.y, closeRect(panel))) {
			controls->open = false;
			controls->captureAction = -1;
			return SWK_CONTROLS_CLOSED;
		}
		if (inside(event->button.x, event->button.y, settingsRect(panel, 0))) {
			controls->tapLatch = !controls->tapLatch;
			return SWK_CONTROLS_TAP_LATCH_CHANGED;
		}
		if (inside(event->button.x, event->button.y, settingsRect(panel, 1))) {
			standaloneControlsRestoreDefaults(controls);
			return SWK_CONTROLS_DEFAULTS_RESTORED;
		}
		if (controls->captureAction >= 0) return SWK_CONTROLS_NO_CHANGE;
		int listY, visibleRows;
		listLayout(panel, &listY, &visibleRows);
		int relativeY = event->button.y - listY;
		if (relativeY >= 0 && relativeY < visibleRows * CONTROLS_ROW_HEIGHT) {
			int action = controls->scroll + relativeY / CONTROLS_ROW_HEIGHT;
			if (action < SWK_CONTROL_COUNT) {
				controls->captureAction = action;
				controls->rejectedKey = false;
			}
		}
	}
	return SWK_CONTROLS_NO_CHANGE;
}

void standaloneControlsDraw(SDL_Renderer* renderer, const struct StandaloneControls* controls,
	int windowWidth, int windowHeight) {
	SDL_Rect panel = editorRect(windowWidth, windowHeight);
	setColor(renderer, 31, 36, 47);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &panel);
	standaloneFontDrawText(renderer, "CONTROLS", panel.x + 10, panel.y + 8, 240, 243, 248);

	SDL_Rect close = closeRect(panel);
	int mouseX, mouseY;
	SDL_GetMouseState(&mouseX, &mouseY);
	bool closeHovered = inside(mouseX, mouseY, close);
	setColor(renderer, closeHovered ? 112 : 58, closeHovered ? 65 : 68,
		closeHovered ? 75 : 80);
	SDL_RenderFillRect(renderer, &close);
	setColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &close);
	standaloneFontDrawText(renderer, "X", close.x + 6, close.y + 3, 240, 243, 248);

	int listY, visibleRows;
	listLayout(panel, &listY, &visibleRows);
	for (int row = 0; row < visibleRows; ++row) {
		int action = controls->scroll + row;
		if (action >= SWK_CONTROL_COUNT) break;
		SDL_Rect rect = { panel.x + 6, listY + row * CONTROLS_ROW_HEIGHT,
			panel.w - 12, CONTROLS_ROW_HEIGHT - 2 };
		bool hovered = inside(mouseX, mouseY, rect);
		if (action == controls->captureAction) setColor(renderer, 49, 77, 59);
		else if (hovered) setColor(renderer, 68, 81, 101);
		else setColor(renderer, 42, 48, 60);
		SDL_RenderFillRect(renderer, &rect);
		standaloneFontDrawText(renderer, controlNames[action], rect.x + 6, rect.y + 3,
			220, 225, 233);
		char keyName[64];
		standaloneControlsKeyName(controls->keys[action], keyName, sizeof(keyName));
		if (action == controls->captureAction) {
			const char* waiting = "PRESS KEY";
			int waitingWidth = standaloneFontTextWidth(waiting);
			standaloneFontDrawText(renderer, waiting, rect.x + rect.w - waitingWidth - 6,
				rect.y + 3, 238, 222, 142);
		} else {
			int keyWidth = standaloneFontTextWidth(keyName);
			standaloneFontDrawText(renderer, keyName, rect.x + rect.w - keyWidth - 6,
				rect.y + 3, 174, 185, 201);
		}
	}
	for (unsigned row = 0; row < 2; ++row) {
		SDL_Rect rect = settingsRect(panel, row);
		bool hovered = inside(mouseX, mouseY, rect);
		bool active = row == 0 && controls->tapLatch;
		setColor(renderer, active ? 49 : hovered ? 68 : 42,
			active ? 77 : hovered ? 81 : 48, active ? 59 : hovered ? 101 : 60);
		SDL_RenderFillRect(renderer, &rect);
		standaloneFontDrawText(renderer, row == 0 ?
			(controls->tapLatch ? "[+] TAP LATCH" : "[ ] TAP LATCH") :
			"RESTORE DEFAULTS", rect.x + 6, rect.y + 3,
			220, 225, 233);
	}
	setColor(renderer, 60, 67, 80);
	SDL_RenderDrawLine(renderer, panel.x + 8, panel.y + panel.h - 26,
		panel.x + panel.w - 8, panel.y + panel.h - 26);
	const char* hint = controls->rejectedKey ? "SYSTEM KEY RESERVED" :
		controls->captureAction >= 0 ? "PRESS KEY  BKSP CLEAR  ESC CANCEL" :
		"CLICK TO REMAP  WHEEL SCROLLS";
	standaloneFontDrawText(renderer, hint, panel.x + 10, panel.y + panel.h - 16,
		174, controls->rejectedKey ? 173 : 185, controls->rejectedKey ? 124 : 201);
}
