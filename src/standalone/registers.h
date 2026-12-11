/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_REGISTERS_H
#define SUPERWHIZKID_STANDALONE_REGISTERS_H

#include "core/gamate.h"

#include <SDL.h>

enum {
	STANDALONE_REGISTERS_PANEL_HEIGHT = 166,
	STANDALONE_REGISTERS_MIN_WIDTH = 360
};

void standaloneRegistersDrawSystem(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel);
void standaloneRegistersDrawPeripherals(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel);

#endif
