/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_BIOS_SELECTION_H
#define SUPERWHIZKID_BIOS_SELECTION_H

#include <stddef.h>

enum SwkBiosPreference { SWK_BIOS_PREFER_UMC, SWK_BIOS_PREFER_BIT, SWK_BIOS_PREFER_SWK };
enum SwkBiosSource { SWK_BIOS_SOURCE_UMC, SWK_BIOS_SOURCE_BIT, SWK_BIOS_SOURCE_SWK };

enum SwkBiosPreference swkBiosParsePreference(const char* value);
size_t swkBiosPreferenceOrder(enum SwkBiosPreference preference,
	enum SwkBiosSource order[3]);

#endif
