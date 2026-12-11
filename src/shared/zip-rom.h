/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SWK_ZIP_ROM_H
#define SWK_ZIP_ROM_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

bool swkZipLooksLikeArchive(const uint8_t* data, size_t size);
bool swkZipExtractRom(const uint8_t* archive, size_t archiveSize,
	uint8_t** rom, size_t* romSize);

#endif
