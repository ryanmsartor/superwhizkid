/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "input-presentation.h"

void swkTapLatchReset(struct SwkTapLatch* latch) {
	latch->pendingPresses = 0;
}

uint8_t swkTapLatchApply(struct SwkTapLatch* latch, uint8_t buttons) {
	latch->pendingPresses |= (uint8_t) ~buttons;
	return buttons & (uint8_t) ~latch->pendingPresses;
}
