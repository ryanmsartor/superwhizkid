/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_DEBUG_PRESENTATION_H
#define SUPERWHIZKID_DEBUG_PRESENTATION_H

#include "core/gamate.h"

#include <stdint.h>

enum { SWK_DEBUG_FRAMEBUFFER_WIDTH = 256, SWK_DEBUG_FRAMEBUFFER_HEIGHT = 256 };

void swkDebugRenderFullFramebuffer(const struct Gamate* display,
	const uint16_t palette[4], uint16_t output[SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT]);

#endif
