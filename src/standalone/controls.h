/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_CONTROLS_H
#define SUPERWHIZKID_STANDALONE_CONTROLS_H

#include <SDL.h>

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum StandaloneControlAction {
	SWK_CONTROL_UP,
	SWK_CONTROL_DOWN,
	SWK_CONTROL_LEFT,
	SWK_CONTROL_RIGHT,
	SWK_CONTROL_A,
	SWK_CONTROL_B,
	SWK_CONTROL_START,
	SWK_CONTROL_SELECT,
	SWK_CONTROL_CONTRAST_UP,
	SWK_CONTROL_CONTRAST_DOWN,
	SWK_CONTROL_FAST_FORWARD,
	SWK_CONTROL_COUNT
};

struct StandaloneControls {
	SDL_Scancode keys[SWK_CONTROL_COUNT];
	int scroll, captureAction;
	bool open, rejectedKey, tapLatch;
};

enum StandaloneControlsResult {
	SWK_CONTROLS_NO_CHANGE,
	SWK_CONTROLS_KEY_CHANGED,
	SWK_CONTROLS_TAP_LATCH_CHANGED,
	SWK_CONTROLS_DEFAULTS_RESTORED,
	SWK_CONTROLS_CLOSED
};

void standaloneControlsInit(struct StandaloneControls* controls);
void standaloneControlsInitPlayerTwo(struct StandaloneControls* controls);
void standaloneControlsOpen(struct StandaloneControls* controls);
bool standaloneControlsIsOpen(const struct StandaloneControls* controls);
SDL_Scancode standaloneControlsGetKey(const struct StandaloneControls* controls,
	enum StandaloneControlAction action);
void standaloneControlsSetKey(struct StandaloneControls* controls,
	enum StandaloneControlAction action, SDL_Scancode key);
void standaloneControlsRestoreDefaults(struct StandaloneControls* controls);
bool standaloneControlsGetTapLatch(const struct StandaloneControls* controls);
void standaloneControlsSetTapLatch(struct StandaloneControls* controls, bool enabled);
int standaloneControlsActionFromConfigKey(const char* key);
int standaloneControlsActionFromPlayerTwoConfigKey(const char* key);
const char* standaloneControlsConfigKey(enum StandaloneControlAction action);
const char* standaloneControlsPlayerTwoConfigKey(enum StandaloneControlAction action);
const char* standaloneControlsName(enum StandaloneControlAction action);
void standaloneControlsKeyName(SDL_Scancode key, char* output, size_t capacity);
SDL_Scancode standaloneControlsParseKey(const char* name);
bool standaloneControlsKeyMatches(const struct StandaloneControls* controls,
	enum StandaloneControlAction action, SDL_Scancode key);
bool standaloneControlsAcceptKey(const struct StandaloneControls* controls, SDL_Scancode key);
bool standaloneControlsBackKey(const struct StandaloneControls* controls, SDL_Scancode key);
bool standaloneControlsActionDown(const struct StandaloneControls* controls,
	enum StandaloneControlAction action);
uint8_t standaloneControlsReadGamateButtons(const struct StandaloneControls* controls);
uint8_t standaloneControlsReadGamateButtonsFromKeyboardState(
	const struct StandaloneControls* controls, const Uint8* keyState);
enum StandaloneControlsResult standaloneControlsHandleEvent(struct StandaloneControls* controls,
	const SDL_Event* event, int windowWidth, int windowHeight);
void standaloneControlsDraw(SDL_Renderer* renderer, const struct StandaloneControls* controls,
	int windowWidth, int windowHeight);

#endif
