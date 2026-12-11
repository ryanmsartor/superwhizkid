/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_LIBRETRO_INPUT_MAPPING_H
#define SUPERWHIZKID_LIBRETRO_INPUT_MAPPING_H

#include "libretro.h"

#include <stdbool.h>
#include <stdint.h>

struct SwkLibretroInputResult {
	uint8_t buttons[2];
	uint8_t contrastShortcuts;
	bool fastForward;
};

void swkLibretroInputSetStateCallback(retro_input_state_t callback);
void swkLibretroInputSetDescriptors(retro_environment_t environment, bool dualMode,
	bool specializedCompositeControls, unsigned viewed);
void swkLibretroInputResetTapLatch(void);
struct SwkLibretroInputResult swkLibretroInputRead(bool dualMode,
	bool specializedCompositeControls, unsigned viewed, bool tapLatchEnabled);

#endif
