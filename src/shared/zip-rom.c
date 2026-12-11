/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "zip-rom.h"

#include "core/gamate.h"

#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <zlib.h>

enum {
	ZIP_END_SIGNATURE = 0x06054B50,
	ZIP_ENTRY_SIGNATURE = 0x02014B50,
	ZIP_LOCAL_SIGNATURE = 0x04034B50,
	ZIP_END_SIZE = 22,
	ZIP_ENTRY_SIZE = 46,
	ZIP_LOCAL_SIZE = 30,
	ZIP_MAX_END_SEARCH = 65557
};

static uint16_t read16(const uint8_t* data) {
	return (uint16_t) data[0] | (uint16_t) data[1] << 8;
}

static uint32_t read32(const uint8_t* data) {
	return (uint32_t) data[0] | (uint32_t) data[1] << 8 |
		(uint32_t) data[2] << 16 | (uint32_t) data[3] << 24;
}

static bool hasRange(size_t size, size_t offset, size_t length) {
	return offset <= size && length <= size - offset;
}

bool swkZipLooksLikeArchive(const uint8_t* data, size_t size) {
	if (!data || size < 4 || data[0] != 'P' || data[1] != 'K') return false;
	return (data[2] == 3 && data[3] == 4) ||
		(data[2] == 5 && data[3] == 6) || (data[2] == 7 && data[3] == 8);
}

static bool isRomName(const uint8_t* name, size_t length) {
	if (!length || name[length - 1] == '/') return false;
	size_t base = length;
	while (base && name[base - 1] != '/' && name[base - 1] != '\\') base--;
	size_t dot = length;
	for (size_t i = base; i < length; ++i) if (name[i] == '.') dot = i;
	if (dot == length) return false;
	size_t extensionLength = length - dot;
	if (extensionLength != 4) return false;
	char extension[5];
	for (size_t i = 0; i < 4; ++i) {
		char value = (char) name[dot + i];
		extension[i] = value >= 'A' && value <= 'Z' ? (char) (value + ('a' - 'A')) : value;
	}
	extension[4] = '\0';
	return !strcmp(extension, ".bin") || !strcmp(extension, ".gam");
}

static bool extractEntry(const uint8_t* archive, size_t archiveSize,
	const uint8_t* entry, uint8_t** rom, size_t* romSize) {
	uint16_t flags = read16(entry + 8);
	uint16_t method = read16(entry + 10);
	uint32_t crc = read32(entry + 16);
	uint32_t compressedSize = read32(entry + 20);
	uint32_t uncompressedSize = read32(entry + 24);
	uint16_t nameLength = read16(entry + 28);
	uint32_t localOffset = read32(entry + 42);
	if ((flags & (1u | (1u << 6))) || (method != 0 && method != 8) ||
		!uncompressedSize || uncompressedSize > GAMATE_MAX_ROM_SIZE ||
		compressedSize == UINT32_MAX || compressedSize > archiveSize ||
		!hasRange(archiveSize, localOffset, ZIP_LOCAL_SIZE))
		return false;
	const uint8_t* local = archive + localOffset;
	if (read32(local) != ZIP_LOCAL_SIGNATURE || read16(local + 6) != flags ||
		read16(local + 8) != method) return false;
	uint16_t localNameLength = read16(local + 26);
	uint16_t localExtraLength = read16(local + 28);
	size_t variableOffset = (size_t) localOffset + ZIP_LOCAL_SIZE;
	size_t variableSize = (size_t) localNameLength + localExtraLength;
	if (localNameLength != nameLength || !hasRange(archiveSize, variableOffset, variableSize) ||
		memcmp(archive + variableOffset, entry + ZIP_ENTRY_SIZE, nameLength)) return false;
	size_t dataOffset = variableOffset + variableSize;
	if (!hasRange(archiveSize, dataOffset, compressedSize)) return false;
	uint8_t* data = malloc(uncompressedSize);
	if (!data) return false;
	bool ok = false;
	if (method == 0) {
		if (compressedSize == uncompressedSize) {
			memcpy(data, archive + dataOffset, uncompressedSize);
			ok = true;
		}
	} else {
		z_stream stream;
		memset(&stream, 0, sizeof(stream));
		stream.next_in = (Bytef*) (archive + dataOffset);
		stream.avail_in = compressedSize;
		stream.next_out = data;
		stream.avail_out = uncompressedSize;
		if (inflateInit2(&stream, -MAX_WBITS) == Z_OK) {
			ok = inflate(&stream, Z_FINISH) == Z_STREAM_END &&
				stream.total_out == uncompressedSize && stream.total_in == compressedSize;
			inflateEnd(&stream);
		}
	}
	if (ok && (uint32_t) crc32(crc32(0L, Z_NULL, 0), data, uncompressedSize) != crc)
		ok = false;
	if (!ok) {
		free(data);
		return false;
	}
	*rom = data;
	*romSize = uncompressedSize;
	return true;
}

bool swkZipExtractRom(const uint8_t* archive, size_t archiveSize,
	uint8_t** rom, size_t* romSize) {
	if (!rom || !romSize) return false;
	*rom = NULL;
	*romSize = 0;
	if (!swkZipLooksLikeArchive(archive, archiveSize)) return false;
	size_t searchSize = archiveSize < ZIP_MAX_END_SEARCH ? archiveSize : ZIP_MAX_END_SEARCH;
	size_t searchStart = archiveSize - searchSize;
	if (searchSize < ZIP_END_SIZE) return false;
	size_t endOffset = SIZE_MAX;
	for (size_t offset = archiveSize - ZIP_END_SIZE + 1; offset-- > searchStart;) {
		if (read32(archive + offset) == ZIP_END_SIGNATURE &&
			hasRange(archiveSize, offset, ZIP_END_SIZE) &&
			read16(archive + offset + 20) == archiveSize - offset - ZIP_END_SIZE) {
			endOffset = offset;
			break;
		}
	}
	if (endOffset == SIZE_MAX) return false;
	const uint8_t* end = archive + endOffset;
	if (read16(end + 4) || read16(end + 6) ||
		read16(end + 8) != read16(end + 10) || read16(end + 10) == UINT16_MAX) return false;
	uint16_t entries = read16(end + 10);
	uint32_t directorySize = read32(end + 12);
	uint32_t directoryOffset = read32(end + 16);
	if (directorySize == UINT32_MAX || directoryOffset == UINT32_MAX ||
		!hasRange(archiveSize, directoryOffset, directorySize) ||
		(size_t) directoryOffset + directorySize > endOffset) return false;
	size_t offset = directoryOffset;
	size_t directoryEnd = offset + directorySize;
	for (uint16_t i = 0; i < entries; ++i) {
		if (offset > directoryEnd || !hasRange(directoryEnd, offset, ZIP_ENTRY_SIZE)) return false;
		const uint8_t* entry = archive + offset;
		if (read32(entry) != ZIP_ENTRY_SIGNATURE) return false;
		uint16_t nameLength = read16(entry + 28);
		uint16_t extraLength = read16(entry + 30);
		uint16_t commentLength = read16(entry + 32);
		if (read16(entry + 34)) return false;
		size_t recordLength = ZIP_ENTRY_SIZE + (size_t) nameLength + extraLength + commentLength;
		if (!hasRange(directoryEnd, offset, recordLength)) return false;
		if (isRomName(entry + ZIP_ENTRY_SIZE, nameLength) &&
			extractEntry(archive, archiveSize, entry, rom, romSize)) return true;
		offset += recordLength;
	}
	return false;
}
