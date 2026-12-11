/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_LIBRETRO_VIDEO_PRESENTATION_H
#define SUPERWHIZKID_LIBRETRO_VIDEO_PRESENTATION_H

#include "core/gamate.h"

enum {
	SWK_HEAD_TO_HEAD_WIDTH = GAMATE_HEIGHT * 2,
	SWK_HEAD_TO_HEAD_HEIGHT = GAMATE_WIDTH
};

void swkLibretroComposeHeadToHead(const uint16_t* first, const uint16_t* second,
	uint16_t* output);

#endif
