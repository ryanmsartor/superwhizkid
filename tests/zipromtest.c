/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "zip-rom.h"

#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <zlib.h>

static void put16(uint8_t* data, uint16_t value) {
	data[0] = (uint8_t) value;
	data[1] = (uint8_t) (value >> 8);
}

static void put32(uint8_t* data, uint32_t value) {
	put16(data, (uint16_t) value);
	put16(data + 2, (uint16_t) (value >> 16));
}

static uint8_t* makeArchive(const char* name, const uint8_t* payload, size_t payloadSize,
	int method, size_t* archiveSize) {
	size_t nameLength = strlen(name);
	uint8_t* compressed = malloc(compressBound(payloadSize) + 16);
	assert(compressed);
	size_t compressedSize = payloadSize;
	if (method == 8) {
		z_stream stream = { 0 };
		stream.next_in = (Bytef*) payload;
		stream.avail_in = (uInt) payloadSize;
		stream.next_out = compressed;
		stream.avail_out = (uInt) (compressBound(payloadSize) + 16);
		assert(deflateInit2(&stream, Z_DEFAULT_COMPRESSION, Z_DEFLATED,
			-MAX_WBITS, 8, Z_DEFAULT_STRATEGY) == Z_OK);
		assert(deflate(&stream, Z_FINISH) == Z_STREAM_END);
		compressedSize = stream.total_out;
		assert(deflateEnd(&stream) == Z_OK);
	} else memcpy(compressed, payload, payloadSize);

	size_t localSize = 30 + nameLength + compressedSize;
	size_t directorySize = 46 + nameLength;
	*archiveSize = localSize + directorySize + 22;
	uint8_t* archive = calloc(1, *archiveSize);
	assert(archive);
	uint32_t crc = (uint32_t) crc32(crc32(0L, Z_NULL, 0), payload, (uInt) payloadSize);
	put32(archive, 0x04034B50);
	put16(archive + 4, 20);
	put16(archive + 8, (uint16_t) method);
	put32(archive + 14, crc);
	put32(archive + 18, (uint32_t) compressedSize);
	put32(archive + 22, (uint32_t) payloadSize);
	put16(archive + 26, (uint16_t) nameLength);
	memcpy(archive + 30, name, nameLength);
	memcpy(archive + 30 + nameLength, compressed, compressedSize);

	uint8_t* entry = archive + localSize;
	put32(entry, 0x02014B50);
	put16(entry + 4, 20);
	put16(entry + 6, 20);
	put16(entry + 10, (uint16_t) method);
	put32(entry + 16, crc);
	put32(entry + 20, (uint32_t) compressedSize);
	put32(entry + 24, (uint32_t) payloadSize);
	put16(entry + 28, (uint16_t) nameLength);
	put32(entry + 42, 0);
	memcpy(entry + 46, name, nameLength);

	uint8_t* end = entry + directorySize;
	put32(end, 0x06054B50);
	put16(end + 8, 1);
	put16(end + 10, 1);
	put32(end + 12, (uint32_t) directorySize);
	put32(end + 16, (uint32_t) localSize);
	free(compressed);
	return archive;
}

static void testExtraction(int method) {
	static const uint8_t payload[] = "A synthetic Gamate cartridge payload.";
	size_t archiveSize = 0;
	uint8_t* archive = makeArchive("folder/Game.GAM", payload, sizeof(payload),
		method, &archiveSize);
	assert(swkZipLooksLikeArchive(archive, archiveSize));
	uint8_t* rom = NULL;
	size_t romSize = 0;
	assert(swkZipExtractRom(archive, archiveSize, &rom, &romSize));
	assert(romSize == sizeof(payload));
	assert(!memcmp(rom, payload, sizeof(payload)));
	free(rom);
	free(archive);
}

int main(void) {
	testExtraction(0);
	testExtraction(8);
	size_t archiveSize = 0;
	static const uint8_t payload[] = "not a cartridge";
	uint8_t* archive = makeArchive("readme.txt", payload, sizeof(payload), 0, &archiveSize);
	uint8_t* rom = NULL;
	size_t romSize = 0;
	assert(!swkZipExtractRom(archive, archiveSize, &rom, &romSize));
	assert(!rom && !romSize);
	assert(!swkZipExtractRom(archive, archiveSize - 1, &rom, &romSize));
	archive[30 + strlen("readme.txt")] ^= 0xFF;
	assert(!swkZipExtractRom(archive, archiveSize, &rom, &romSize));
	free(archive);
	assert(!swkZipLooksLikeArchive((const uint8_t*) "ROM!", 4));
	return 0;
}
