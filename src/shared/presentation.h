/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_PRESENTATION_H
#define SUPERWHIZKID_PRESENTATION_H

#include "auto-profiles.h"

#include <stddef.h>
#include <stdint.h>

enum SwkPalettePreset {
	SWK_PALETTE_ORIGINAL,
	SWK_PALETTE_ACCURATE,
	SWK_PALETTE_GREYSCALE,
	SWK_PALETTE_YELLOW_RGB,
	SWK_PALETTE_CUSTOM,
	SWK_PALETTE_AUTO
};

/* Auto profiles are CRC-sorted; unknown CRCs fall back to the original palette. */
uint32_t swkCartridgeCrc32(const uint8_t* data, size_t size);
const struct AutoProfile* swkFindAutoProfile(uint32_t crc32);
const uint16_t* swkSelectPalette(unsigned preset, const uint16_t custom[5], uint32_t crc32,
	const struct AutoProfile** autoProfile);
/* `base` contains four shades and the maximum-contrast endpoint, all RGB565. */
void swkBuildContrastPalette(const uint16_t base[5], unsigned contrast, uint16_t output[4]);

#endif
