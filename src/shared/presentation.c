/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "presentation.h"

static const uint16_t originalPalette[5] = { 0xCE93, 0x8CEB, 0x5327, 0x1102, 0x0040 };
static const uint16_t accuratePalette[5] = { 0x8C6A, 0x6348, 0x3208, 0x1906, 0x0848 };
static const uint16_t greyscalePalette[5] = { 0xFFFF, 0xAD55, 0x52AA, 0x0000, 0x0000 };
static const uint16_t yellowRgbPalette[5] = { 0xD654, 0xEBF1, 0x2B47, 0x5C19, 0x0000 };

uint32_t swkCartridgeCrc32(const uint8_t* data, size_t size) {
	uint32_t crc = 0xFFFFFFFF;
	for (size_t i = 0; i < size; ++i) {
		crc ^= data[i];
		for (unsigned bit = 0; bit < 8; ++bit)
			crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t) -(int32_t) (crc & 1));
	}
	return ~crc;
}

const struct AutoProfile* swkFindAutoProfile(uint32_t crc32) {
	size_t low = 0, high = autoProfileCount;
	while (low < high) {
		size_t middle = low + (high - low) / 2;
		if (autoProfiles[middle].crc32 < crc32) low = middle + 1;
		else high = middle;
	}
	return low < autoProfileCount &&
		autoProfiles[low].crc32 == crc32 ? &autoProfiles[low] : NULL;
}

const uint16_t* swkSelectPalette(unsigned preset, const uint16_t custom[5], uint32_t crc32,
	const struct AutoProfile** autoProfile) {
	const struct AutoProfile* profile = NULL;
	const uint16_t* palette = originalPalette;
	switch (preset) {
	case SWK_PALETTE_ACCURATE: palette = accuratePalette; break;
	case SWK_PALETTE_GREYSCALE: palette = greyscalePalette; break;
	case SWK_PALETTE_YELLOW_RGB: palette = yellowRgbPalette; break;
	case SWK_PALETTE_CUSTOM:
		if (custom) palette = custom;
		break;
	case SWK_PALETTE_AUTO:
		profile = swkFindAutoProfile(crc32);
		if (profile) palette = profile->colors;
		break;
	case SWK_PALETTE_ORIGINAL:
	default:
		break;
	}
	if (autoProfile) *autoProfile = profile;
	return palette;
}

static unsigned contrastChannel(unsigned background, unsigned ink, unsigned endpoint,
	unsigned maximum, unsigned contrast) {
	int value;
	if (contrast <= 8) {
		value = (int) background + ((int) ink - (int) background) * (int) contrast / 8;
	} else {
		unsigned inkWeight = 2 * (16 - contrast);
		if (contrast == 15) ++inkWeight;
		value = (int) (ink * inkWeight + endpoint * (16 - inkWeight)) / 16;
	}
	if (value < 0) return 0;
	return (unsigned) value > maximum ? maximum : (unsigned) value;
}

void swkBuildContrastPalette(const uint16_t base[5], unsigned contrast, uint16_t output[4]) {
	if (contrast < 1 || contrast > 16) contrast = 8;
	output[0] = base[0];
	unsigned backgroundRed = base[0] >> 11;
	unsigned backgroundGreen = base[0] >> 5 & 63;
	unsigned backgroundBlue = base[0] & 31;
	unsigned endpointRed = base[4] >> 11;
	unsigned endpointGreen = base[4] >> 5 & 63;
	unsigned endpointBlue = base[4] & 31;
	for (unsigned i = 1; i < 4; ++i) {
		unsigned red = contrastChannel(backgroundRed, base[i] >> 11, endpointRed, 31, contrast);
		unsigned green = contrastChannel(backgroundGreen, base[i] >> 5 & 63,
			endpointGreen, 63, contrast);
		unsigned blue = contrastChannel(backgroundBlue, base[i] & 31, endpointBlue, 31, contrast);
		output[i] = (uint16_t) (red << 11 | green << 5 | blue);
	}
}
