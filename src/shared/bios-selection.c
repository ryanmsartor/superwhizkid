/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "bios-selection.h"

#include <string.h>

enum SwkBiosPreference swkBiosParsePreference(const char* value) {
	if (value && !strcmp(value, "bit")) return SWK_BIOS_PREFER_BIT;
	if (value && !strcmp(value, "swk")) return SWK_BIOS_PREFER_SWK;
	return SWK_BIOS_PREFER_UMC;
}

size_t swkBiosPreferenceOrder(enum SwkBiosPreference preference,
	enum SwkBiosSource order[3]) {
	if (preference == SWK_BIOS_PREFER_SWK) {
		order[0] = SWK_BIOS_SOURCE_SWK;
		return 1;
	}
	if (preference == SWK_BIOS_PREFER_BIT) {
		order[0] = SWK_BIOS_SOURCE_BIT;
		order[1] = SWK_BIOS_SOURCE_UMC;
	} else {
		order[0] = SWK_BIOS_SOURCE_UMC;
		order[1] = SWK_BIOS_SOURCE_BIT;
	}
	order[2] = SWK_BIOS_SOURCE_SWK;
	return 3;
}
