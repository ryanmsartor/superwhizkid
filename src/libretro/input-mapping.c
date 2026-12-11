/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "input-mapping.h"
#include "input-presentation.h"

#include <string.h>

static retro_input_state_t inputStateCb;
static struct SwkTapLatch tapLatchState;

static const struct retro_input_descriptor soloInputs[] = {
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Up" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Down" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Left" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Right" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "A" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_B, "B" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Start" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, "Select" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L3, "Contrast Down" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R3, "Contrast Up" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R2, "Fast Forward (hold)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_X, "Left Stick X" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_Y, "Left Stick Y" },
	{ 0 }
};
static const struct retro_input_descriptor sideBySideInputs[] = {
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Up (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Down (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Left (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Right (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L, "B (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L2, "A (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L3, "Start (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, "Select (P1)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_X, "D-pad Left/Right (P1)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_Y, "D-pad Up/Down (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_X, "Up (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_B, "Down (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_Y, "Left (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "Right (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R, "B (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R2, "A (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R3, "Start (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Select (P2)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_RIGHT,
		RETRO_DEVICE_ID_ANALOG_X, "D-pad Left/Right (P2)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_RIGHT,
		RETRO_DEVICE_ID_ANALOG_Y, "D-pad Up/Down (P2)" },
	{ 0 }
};
static const struct retro_input_descriptor headToHeadInputs[] = {
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "Left (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "Right (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "Down (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "Up (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_L3, "Start (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, "Select (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R2, "Fast Forward (hold)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_X, "B (stick left/right) (P1)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_LEFT,
		RETRO_DEVICE_ID_ANALOG_Y, "A (stick up/down) (P1)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_X, "A (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "B (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_R3, "Start (P2)" },
	{ 0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Select (P2)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_RIGHT,
		RETRO_DEVICE_ID_ANALOG_X, "Rotated D-pad X (P2)" },
	{ 0, RETRO_DEVICE_ANALOG, RETRO_DEVICE_INDEX_ANALOG_RIGHT,
		RETRO_DEVICE_ID_ANALOG_Y, "Rotated D-pad Y (P2)" },
	{ 0 }
};
static struct retro_input_descriptor dualInputs[27];

void swkLibretroInputSetStateCallback(retro_input_state_t callback) {
	inputStateCb = callback;
}

void swkLibretroInputSetDescriptors(retro_environment_t environment, bool dualMode,
	bool specializedCompositeControls, unsigned viewed) {
	if (!dualMode) {
		environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void*) soloInputs);
	} else if (specializedCompositeControls && viewed == 2) {
		environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void*) sideBySideInputs);
	} else if (specializedCompositeControls && viewed == 3) {
		environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void*) headToHeadInputs);
	} else {
		size_t count = sizeof(soloInputs) / sizeof(*soloInputs) - 1;
		memcpy(dualInputs, soloInputs, count * sizeof(*soloInputs));
		for (size_t i = 0; i < count; i++) {
			dualInputs[count + i] = soloInputs[i];
			dualInputs[count + i].port = 1;
		}
		environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void*) dualInputs);
	}
}

void swkLibretroInputResetTapLatch(void) {
	swkTapLatchReset(&tapLatchState);
}

static bool joypad(unsigned port, unsigned id) {
	return inputStateCb(port, RETRO_DEVICE_JOYPAD, 0, id);
}

static int16_t analog(unsigned port, unsigned index, unsigned id) {
	return inputStateCb(port, RETRO_DEVICE_ANALOG, index, id);
}

struct SwkLibretroInputResult swkLibretroInputRead(bool dualMode,
	bool specializedCompositeControls, unsigned viewed, bool tapLatchEnabled) {
	struct SwkLibretroInputResult result = { .buttons = { 0xFF, 0xFF } };
	bool sideBySideControls = dualMode && specializedCompositeControls && viewed == 2;
	bool headToHeadControls = dualMode && specializedCompositeControls && viewed == 3;
	bool remappedControls = sideBySideControls || headToHeadControls;
	result.fastForward = !sideBySideControls && joypad(0, RETRO_DEVICE_ID_JOYPAD_R2);
	if (!remappedControls) {
		result.contrastShortcuts = joypad(0, RETRO_DEVICE_ID_JOYPAD_L3) ? 1 : 0;
		if (joypad(0, RETRO_DEVICE_ID_JOYPAD_R3)) result.contrastShortcuts |= 2;
	}

	if (sideBySideControls) {
		uint8_t player1 = 0xFF;
		uint8_t player2 = 0xFF;
#define SIDE_BUTTON(buttons, port, id, bit) \
		do { if (joypad(port, id)) buttons &= (uint8_t) ~(1u << bit); } while (0)
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_UP, 0);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, 1);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, 2);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, 3);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_L2, 4);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_L, 5);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_L3, 6);
		SIDE_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, 7);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_X, 0);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_B, 1);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_Y, 2);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_A, 3);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_R2, 4);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_R, 5);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_R3, 6);
		SIDE_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_START, 7);
#undef SIDE_BUTTON
		int16_t analogX = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_X);
		int16_t analogY = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_Y);
		if (analogY < -0x4000) player1 &= (uint8_t) ~(1u << 0);
		if (analogY > 0x4000) player1 &= (uint8_t) ~(1u << 1);
		if (analogX < -0x4000) player1 &= (uint8_t) ~(1u << 2);
		if (analogX > 0x4000) player1 &= (uint8_t) ~(1u << 3);
		analogX = analog(0, RETRO_DEVICE_INDEX_ANALOG_RIGHT, RETRO_DEVICE_ID_ANALOG_X);
		analogY = analog(0, RETRO_DEVICE_INDEX_ANALOG_RIGHT, RETRO_DEVICE_ID_ANALOG_Y);
		if (analogY < -0x4000) player2 &= (uint8_t) ~(1u << 0);
		if (analogY > 0x4000) player2 &= (uint8_t) ~(1u << 1);
		if (analogX < -0x4000) player2 &= (uint8_t) ~(1u << 2);
		if (analogX > 0x4000) player2 &= (uint8_t) ~(1u << 3);
		result.buttons[0] = player1;
		result.buttons[1] = player2;
		swkLibretroInputResetTapLatch();
		return result;
	}

	if (headToHeadControls) {
		uint8_t player1 = 0xFF;
		uint8_t player2 = 0xFF;
#define HEAD_BUTTON(buttons, port, id, bit) \
		do { if (joypad(port, id)) buttons &= (uint8_t) ~(1u << bit); } while (0)
		/* Player 1 rotates clockwise with the left display. */
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, 0);
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, 3);
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, 1);
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_UP, 2);
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_L3, 6);
		HEAD_BUTTON(player1, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, 7);
		/* Player 2 rotates counterclockwise with the right display. */
		HEAD_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_X, 4);
		HEAD_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_A, 5);
		HEAD_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_R3, 6);
		HEAD_BUTTON(player2, 0, RETRO_DEVICE_ID_JOYPAD_START, 7);
#undef HEAD_BUTTON
		int16_t analogX = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_X);
		int16_t analogY = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_Y);
		if (analogY < -0x4000 || analogY > 0x4000) player1 &= (uint8_t) ~(1u << 4);
		if (analogX < -0x4000 || analogX > 0x4000) player1 &= (uint8_t) ~(1u << 5);
		analogX = analog(0, RETRO_DEVICE_INDEX_ANALOG_RIGHT, RETRO_DEVICE_ID_ANALOG_X);
		analogY = analog(0, RETRO_DEVICE_INDEX_ANALOG_RIGHT, RETRO_DEVICE_ID_ANALOG_Y);
		if (analogX < -0x4000) player2 &= (uint8_t) ~(1u << 0);
		if (analogY < -0x4000) player2 &= (uint8_t) ~(1u << 3);
		if (analogX > 0x4000) player2 &= (uint8_t) ~(1u << 1);
		if (analogY > 0x4000) player2 &= (uint8_t) ~(1u << 2);
		result.buttons[0] = player1;
		result.buttons[1] = player2;
		swkLibretroInputResetTapLatch();
		return result;
	}

	uint8_t buttons = 0xFF;
#define BUTTON(port, id, bit) \
	do { if (joypad(port, id)) buttons &= (uint8_t) ~(1u << bit); } while (0)
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_UP, 0);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_DOWN, 1);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_LEFT, 2);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_RIGHT, 3);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_A, 4);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_B, 5);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_START, 6);
	BUTTON(0, RETRO_DEVICE_ID_JOYPAD_SELECT, 7);
	int16_t analogX = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_X);
	int16_t analogY = analog(0, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_Y);
	if (analogY < -0x4000) buttons &= (uint8_t) ~(1u << 0);
	if (analogY > 0x4000) buttons &= (uint8_t) ~(1u << 1);
	if (analogX < -0x4000) buttons &= (uint8_t) ~(1u << 2);
	if (analogX > 0x4000) buttons &= (uint8_t) ~(1u << 3);
	if (dualMode) {
		result.buttons[0] = buttons;
		buttons = 0xFF;
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_UP, 0);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_DOWN, 1);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_LEFT, 2);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_RIGHT, 3);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_A, 4);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_B, 5);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_START, 6);
		BUTTON(1, RETRO_DEVICE_ID_JOYPAD_SELECT, 7);
		analogX = analog(1, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_X);
		analogY = analog(1, RETRO_DEVICE_INDEX_ANALOG_LEFT, RETRO_DEVICE_ID_ANALOG_Y);
		if (analogY < -0x4000) buttons &= (uint8_t) ~(1u << 0);
		if (analogY > 0x4000) buttons &= (uint8_t) ~(1u << 1);
		if (analogX < -0x4000) buttons &= (uint8_t) ~(1u << 2);
		if (analogX > 0x4000) buttons &= (uint8_t) ~(1u << 3);
		result.buttons[1] = buttons;
	} else if (tapLatchEnabled) {
		result.buttons[0] = swkTapLatchApply(&tapLatchState, buttons);
	} else {
		result.buttons[0] = buttons;
		swkLibretroInputResetTapLatch();
	}
#undef BUTTON
	return result;
}
