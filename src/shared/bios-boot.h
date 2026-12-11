/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_BIOS_BOOT_H
#define SUPERWHIZKID_BIOS_BOOT_H

#include "core/gamate.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool swkBiosSkipIntro(struct Gamate* gamate, int16_t* audio, size_t audioCapacity,
	unsigned sampleRate);

#endif
