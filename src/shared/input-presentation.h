/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_INPUT_PRESENTATION_H
#define SUPERWHIZKID_INPUT_PRESENTATION_H

#include <stdint.h>

struct SwkTapLatch {
	uint8_t pendingPresses;
};

void swkTapLatchReset(struct SwkTapLatch* latch);
uint8_t swkTapLatchApply(struct SwkTapLatch* latch, uint8_t buttons);

#endif
