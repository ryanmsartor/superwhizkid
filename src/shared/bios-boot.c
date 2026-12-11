/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "bios-boot.h"

enum { INTRO_SKIP_CLOCK_LIMIT = 4433000 * 12 };

bool swkBiosSkipIntro(struct Gamate* gamate, int16_t* audio, size_t audioCapacity,
	unsigned sampleRate) {
	uint64_t start = gamate->masterClocks;
	gamateSetAudio(gamate, audio, audioCapacity, sampleRate);
	while (!(gamate->protectionPassed && gamate->cpu.pc == 0x6020) &&
		gamate->masterClocks - start < INTRO_SKIP_CLOCK_LIMIT) {
		gamate->audioCount = 0;
		gamateRunClocks(gamate, gamateCpuStep(gamate) * 2);
	}
	gamate->audioCount = 0;
	return gamate->protectionPassed && gamate->cpu.pc == 0x6020;
}
