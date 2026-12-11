/* Copyright (c) 2026 Ry
 * Copyright (c) 2026 SundownerSport
 * Copyright (c) 2026 Kolfae
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_AUTO_PROFILES_H
#define SUPERWHIZKID_AUTO_PROFILES_H

#include <stddef.h>
#include <stdint.h>

struct AutoProfile {
	uint32_t crc32;
	uint16_t colors[5];
	unsigned flickerReduction;
};

extern const struct AutoProfile autoProfiles[];
extern const size_t autoProfileCount;

#endif
