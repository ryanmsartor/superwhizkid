/* SPDX-License-Identifier: GPL-2.0-or-later */

/* Tests use a purpose-written synthetic cartridge, not commercial content. */
#include "core/gamate.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
	ENTRY = 0x6020,
	RETURN = 0x6100,
	UNSUPPORTED = 0xF036,
	BAD_PROTECTION = 0xF039,
	BAD_IDENTITY = 0xF03C,
	BAD_CHECKSUM = 0xF03F,
	BOOT_LIMIT = 6000000,
};

static const uint8_t startupArt[4][8] = {
	{ 0x3C, 0x42, 0x40, 0x3C, 0x02, 0x42, 0x3C, 0x00 },
	{ 0x42, 0x42, 0x42, 0x5A, 0x5A, 0x66, 0x42, 0x00 },
	{ 0x42, 0x44, 0x48, 0x70, 0x48, 0x44, 0x42, 0x00 },
	{ 0x00, 0x18, 0x5A, 0x3C, 0x3C, 0x5A, 0x18, 0x00 },
};

static bool startupArtAddress(unsigned row, unsigned column) {
	return row >= 0x8C && row < 0x94 && column >= 8 && column < 12;
}

static void assertStartupVram(const struct Gamate* g, uint8_t background) {
	for (unsigned row = 0; row < 256; row++) {
		for (unsigned column = 0; column < 32; column++) {
			uint8_t expected = startupArtAddress(row, column) ?
				startupArt[column - 8][row - 0x8C] : background;
			for (unsigned plane = 0; plane < 2; plane++)
				assert(g->vram[((row * 32 + column) << 1) | plane] == expected);
		}
	}
}

static void step(struct Gamate* g) {
	unsigned cycles = gamateCpuStep(g);
	gamateRunClocks(g, cycles * 2);
}

static void runUntil(struct Gamate* g, uint16_t address, unsigned limit) {
	for (unsigned i = 0; i < limit; i++) {
		if (g->cpu.pc == address) return;
		assert(!g->cpu.stopped && !g->diagnostics.unsupportedOpcodes);
		step(g);
	}
	fprintf(stderr, "did not reach $%04X; PC=$%04X 0B=%02X IRQ=%u IRQCLOCKS=%u MASTER=%llu\n",
		address, g->cpu.pc, g->ram[0x0B], g->irq, g->irqClocks,
		(unsigned long long) g->masterClocks);
	abort();
}

static void makeCartridge(uint8_t* rom, size_t size) {
	memset(rom, 0, size);
	memcpy(rom + 5, "COPYRIGHT BIT CORPORATION", 25);
	for (unsigned i = 0x1000; i < 0x2000; i++) rom[i] = (uint8_t) (i * 73 + i / 7);
	unsigned checksum = 0;
	for (unsigned i = 0x1000; i < 0x2000; i++) checksum += rom[i];
	rom[0] = (uint8_t) checksum;
	rom[1] = (uint8_t) (checksum >> 8);
	rom[0x20] = 0x4C;
	rom[0x21] = 0x20;
	rom[0x22] = 0x60;
	rom[0x23] = 0x60;
	rom[0x26] = 0x4C;
	rom[0x27] = 0x30;
	rom[0x28] = 0x60;
	const uint8_t callback[] = { 0xA2, 0x44, 0xA0, 0x77, 0xA9, 0xB3, 0x60 };
	memcpy(rom + 0x30, callback, sizeof(callback));
}

static void checkEntry(struct Gamate* g) {
	assert(g->protectionPassed && !g->protectionFailed);
	assert(g->cpu.pc == ENTRY && g->cpu.a == 0xFF && g->cpu.x == 0x28);
	assert(g->cpu.y == 0xFF && g->cpu.s == 0xFF && g->cpu.p == 0xA1);
	assert(!g->cpu.irqMask && !g->irq && !g->nmi);
	assert(g->irqClocks == 218);
	for (unsigned i = 0; i < 0x20; i++) {
		uint8_t expected = 0;
		if (i == 4) expected = 0x47;
		if (i >= 5 && i <= 0x0A) expected = 0xFF;
		if (i == 0x0C) expected = 1;
		if (i == 0x10) expected = 3;
		if (i == 0x11) expected = 0x94;
		if (i == 0x12) expected = 0x8A;
		if (i == 0x13) expected = 0x35;
		assert(g->ram[i] == expected);
	}
	assert(g->ram[0x20] == 0xFF && g->ram[0x21] == 0);
	assert(g->ram[0xE0] == g->rom[0] && g->ram[0xE5] == g->rom[0]);
	assert(g->ram[0xE1] == g->rom[1] && g->ram[0xE6] == g->rom[1]);
	assertStartupVram(g, 0);
	for (size_t i = 0; i < sizeof(g->ayRegisters); i++) assert(g->ayRegisters[i] == 0);
	assert(g->scrollX == 0 && g->scrollY == 0x5F);
	assert(g->vramAddress == 0x18CE && g->vramPlane && g->incrementRow);
	assert(!g->window && !g->swapPlanes && !g->displayBlank && !g->displayStopped);
}

static void testStartupPresentation(struct Gamate* g) {
	gamateReset(g);
	while (g->masterClocks < 1000000) {
		assert(g->cpu.pc != ENTRY && !g->cpu.stopped);
		step(g);
	}
	for (unsigned y = 0; y < GAMATE_HEIGHT; y++) {
		for (unsigned x = 0; x < GAMATE_WIDTH; x++) {
			unsigned expected = 0;
			if (y >= 45 && y < 53 && x >= 64 && x < 96) {
				uint8_t bits = startupArt[(x - 64) / 8][y - 45];
				expected = (bits & (0x80 >> (x & 7))) ? 3 : 0;
			}
			assert(g->frameBuffer[y * GAMATE_WIDTH + x] == expected);
		}
	}
}

static void testBoot(struct Gamate* g) {
	for (unsigned run = 0; run < 2; run++) {
		gamateReset(g);
		memset(g->ram, 0xA5, sizeof(g->ram));
		memset(g->vram, 0xA5, sizeof(g->vram));
		if (!run) {
			for (unsigned i = 0; i < 16; i++) gamateWrite(g, (uint16_t) (0x4000 + i), 0xFF);
		}
		uint64_t ayWrites = g->diagnostics.ayWrites;
		uint64_t ayRegisterWrites[16];
		memcpy(ayRegisterWrites, g->diagnostics.ayRegisterWrites,
			sizeof(ayRegisterWrites));
		runUntil(g, ENTRY, BOOT_LIMIT);
		checkEntry(g);
		assert(g->masterClocks == 30239372);
		assert(g->diagnostics.ayWrites - ayWrites == 16);
		for (unsigned i = 0; i < 16; i++)
			assert(g->diagnostics.ayRegisterWrites[i] - ayRegisterWrites[i] == 1);
	}

	for (unsigned pattern = 0; pattern < 3; pattern++) {
		memset(g->rom + 0x1000, pattern == 1 ? 0xFF : 0, 0x1000);
		if (pattern == 2) {
			memset(g->rom + 0x1000, 0xFF, 256);
			memset(g->rom + 0x1100, 0x01, 256);
		}
		unsigned checksum = 0;
		for (unsigned i = 0x1000; i < 0x2000; i++) checksum += g->rom[i];
		g->rom[0] = (uint8_t) checksum;
		g->rom[1] = (uint8_t) (checksum >> 8);
		gamateReset(g);
		runUntil(g, ENTRY, BOOT_LIMIT);
		checkEntry(g);
		assert(g->masterClocks == 30239372);
	}
	makeCartridge(g->rom, g->romSize);

	gamateReset(g);
	g->protectionFailed = true;
	runUntil(g, BAD_PROTECTION, 100000);
	assert(!g->protectionPassed);

	g->rom[5] ^= 1;
	gamateReset(g);
	runUntil(g, BAD_IDENTITY, 100000);
	assert(g->protectionPassed);
	g->rom[5] ^= 1;

	g->rom[0x1000] ^= 1;
	gamateReset(g);
	runUntil(g, BAD_CHECKSUM, 100000);
	assert(g->protectionPassed);
	g->rom[0x1000] ^= 1;

	g->rom[1] ^= 1;
	gamateReset(g);
	runUntil(g, BAD_CHECKSUM, 100000);
	assert(g->protectionPassed);
	g->rom[1] ^= 1;

	gamateReset(g);
	runUntil(g, ENTRY, BOOT_LIMIT);
}

static void prepareCallWithStack(struct Gamate* g, uint16_t slot, uint8_t a, uint8_t x,
		uint8_t y, uint8_t p, uint8_t returnS) {
	g->cpu.pc = slot;
	g->cpu.a = a;
	g->cpu.x = x;
	g->cpu.y = y;
	g->cpu.s = (uint8_t) (returnS - 2);
	g->cpu.p = p;
	g->cpu.irqMask = (p & 4) != 0;
	g->cpu.stopped = false;
	g->ram[0x100 | (uint8_t) (returnS - 1)] = (uint8_t) (RETURN - 1);
	g->ram[0x100 | returnS] = (uint8_t) ((RETURN - 1) >> 8);
	g->irq = g->nmi = false;
	g->irqClocks = 0;
}

static void prepareCall(struct Gamate* g, uint16_t slot, uint8_t a, uint8_t x,
		uint8_t y, uint8_t p) {
	prepareCallWithStack(g, slot, a, x, y, p, 0xFF);
}

static void call(struct Gamate* g, uint16_t slot, uint8_t a, uint8_t x,
		uint8_t y, uint8_t p, unsigned limit) {
	prepareCall(g, slot, a, x, y, p);
	runUntil(g, RETURN, limit);
	assert(g->cpu.s == 0xFF);
}

static void testIrq(struct Gamate* g) {
	static const uint8_t enables[] = { 0, 1, 0x80 };
	static const unsigned disabledClocks[] = { 142, 182, 222, 262, 268 };
	static const unsigned callbackClocks[] = { 108, 148, 188, 228, 234 };
	for (unsigned enabled = 0; enabled < sizeof(enables); enabled++) {
		for (unsigned carry = 0; carry < 5; carry++) {
			g->cpu.pc = RETURN;
			g->cpu.a = 0xC1;
			g->cpu.x = 0x47;
			g->cpu.y = 0x19;
			g->cpu.s = 0xFF;
			g->cpu.p = 0xA1;
			g->cpu.irqMask = false;
			g->irqClocks = 0;
			g->ram[0x0B] = 23;
			g->ram[0x0C] = enables[enabled];
			for (unsigned byte = 0; byte < 4; byte++)
				g->ram[0x11 - byte] = byte < carry ? 0xFF : 0;
			g->irq = true;
			g->nmi = false;
			uint64_t start = g->masterClocks, callback = 0;
			step(g);
			for (unsigned instruction = 0; instruction < 1000 && g->cpu.pc != RETURN;
					instruction++) {
				step(g);
				if (g->cpu.pc == 0x6026) callback = g->masterClocks - start;
			}
			assert(g->cpu.pc == RETURN);
			assert(g->masterClocks - start == disabledClocks[carry] + (enabled ? 40 : 0));
			assert(callback == (enabled ? callbackClocks[carry] : 0));
			assert(g->cpu.a == 0xC1 && g->cpu.y == 0x19 && g->cpu.p == 0xA1);
			assert(g->cpu.x == (enabled ? 0x44 : 0x47) && g->cpu.s == 0xFF);
			assert(g->ram[0x0B] == 24);
			for (unsigned byte = 0; byte < 4; byte++)
				assert(g->ram[0x11 - byte] == (byte == carry ? 1 : 0));
		}
	}
}

static void testIrqWaitRollover(struct Gamate* g) {
	static const uint64_t expected[] = {
		16, 32788, 65556, 98326, 131094, 163862, 196632,
		229400, 262168, 294938, 327706, 360474, 393244,
	};
	prepareCall(g, 0xF009, 0xA5, 0x35, 0x68, 0x20);
	g->ram[0x0B] = 11;
	g->ram[0x0C] = 1;
	g->ram[0x0E] = g->ram[0x0F] = 0;
	g->ram[0x10] = 3;
	g->ram[0x11] = 0xFF;
	g->irqClocks = GAMATE_IRQ_PERIOD - 16;
	uint64_t start = g->masterClocks, irqs = g->diagnostics.irqsTaken;
	for (unsigned instruction = 0; instruction < 1000000 && g->cpu.pc != RETURN;
			instruction++) {
		uint64_t before = g->masterClocks;
		uint64_t previousIrqs = g->diagnostics.irqsTaken;
		step(g);
		uint64_t taken = g->diagnostics.irqsTaken - irqs;
		if (g->diagnostics.irqsTaken != previousIrqs) {
			assert(taken <= sizeof(expected) / sizeof(expected[0]));
			assert(before - start == expected[taken - 1]);
		}
	}
	assert(g->cpu.pc == RETURN && g->masterClocks - start == 393472);
	assert(g->diagnostics.irqsTaken - irqs == sizeof(expected) / sizeof(expected[0]));
	assert(g->ram[0x0B] == 0 && g->cpu.x == 0x44 && g->cpu.p == 0x23);
}

static void testNmi(struct Gamate* g) {
	static const uint8_t disabled[] = { 0x60, 0xEA, 0xEA };
	static const uint8_t direct[] = { 0xE6, 0x08, 0xA9, 0x78, 0xA2, 0x34, 0xA0, 0x56, 0x60 };
	static const uint8_t absStub[] = { 0x4C, 0x40, 0x60 };
	static const uint8_t absHandler[] = { 0xE6, 0x08, 0xA9, 0x78, 0xA2, 0x34, 0xA0, 0x56, 0x60 };
	for (unsigned form = 0; form < 3; form++) {
		if (form == 0) memcpy(g->rom + 0x23, disabled, sizeof(disabled));
		else if (form == 1) memcpy(g->rom + 0x23, direct, sizeof(direct));
		else memcpy(g->rom + 0x23, absStub, sizeof(absStub));
		memcpy(g->rom + 0x40, absHandler, sizeof(absHandler));
		for (unsigned byteIndex = 0; byteIndex < 2; byteIndex++) {
			uint8_t byte = byteIndex ? 0x3C : 0xA5;
			g->cpu.pc = RETURN;
			g->cpu.a = 0xC1;
			g->cpu.x = 0x47;
			g->cpu.y = 0x19;
			g->cpu.s = 0xFF;
			g->cpu.p = 0xA1;
			g->cpu.irqMask = false;
			g->cpu.stopped = false;
			g->ram[0x0A] = 0;
			g->ram[0x0C] = (uint8_t) (form != 0);
			g->ram[0x08] = 0;
			g->irq = false;
			g->nmi = false;
			g->uartRx = 0;
			g->uartRxBits = 0;
			uint64_t startClocks = g->masterClocks;
			for (int bit = 7; bit >= 0; bit--) {
				gamateUartReceiveBit(g, (byte >> bit) & 1);
			}
			assert(g->nmi);
			step(g);
			bool returned = false;
			for (unsigned instruction = 0; instruction < 1000; instruction++) {
				if (g->cpu.pc == RETURN && g->cpu.s == 0xFF) {
					returned = true;
					break;
				}
				step(g);
			}
			assert(returned);
			if (form == 0)
				assert(g->masterClocks - startClocks == 66);
			if (form == 1)
				assert(g->masterClocks - startClocks == 110);
			if (form == 2)
				assert(g->masterClocks - startClocks == 116);

			assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
			assert(g->cpu.a == 0xC1);
			assert(g->cpu.x == (form ? 0x34 : 0x47));
			assert(g->cpu.y == (form ? 0x56 : 0x19));
			assert(g->cpu.p == 0xA1);
			assert(g->ram[0x0A] == byte);
			assert(g->ram[0x08] == (form == 0 ? 0 : 1));
			assert(!g->nmi);
			assert(!g->diagnostics.unsupportedOpcodes);
		}
	}

	for (unsigned p = 0; p < 64; p++) {
		memcpy(g->rom + 0x23, disabled, sizeof(disabled));
		uint8_t entryP = 0x20;
		if (p & 1) entryP |= 1;
		if (p & 2) entryP |= 2;
		if (p & 4) entryP |= 4;
		if (p & 8) entryP |= 8;
		if (p & 16) entryP |= 64;
		if (p & 32) entryP |= 128;
		g->cpu.pc = RETURN;
		g->cpu.a = 0xC1;
		g->cpu.x = 0x47;
		g->cpu.y = 0x19;
		g->cpu.s = 0xFF;
		g->cpu.p = entryP;
		g->cpu.stopped = false;
		g->ram[0x0C] = 0;
		g->irq = g->nmi = false;
		for (int bit = 7; bit >= 0; bit--)
			gamateUartReceiveBit(g, (0xA5 >> bit) & 1);
		step(g);
		for (unsigned i = 0; i < 1000 && g->cpu.pc != RETURN; i++) step(g);
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
		assert(g->cpu.a == 0xC1 && g->cpu.x == 0x47 && g->cpu.y == 0x19);
		assert(g->cpu.p == (uint8_t) (entryP | 0x20));
		assert(g->ram[0x0A] == 0xA5);
	}

	memcpy(g->rom + 0x23, disabled, sizeof(disabled));
	for (unsigned s = 0; s < 256; s++) {
		g->cpu.pc = RETURN;
		g->cpu.a = 0xC1;
		g->cpu.x = 0x47;
		g->cpu.y = 0x19;
		g->cpu.s = (uint8_t) s;
		g->cpu.p = 0x24;
		g->cpu.stopped = false;
		g->ram[0x0C] = 0;
		g->irq = g->nmi = false;
		for (int bit = 7; bit >= 0; bit--)
			gamateUartReceiveBit(g, (0xA5 >> bit) & 1);
		step(g);
		for (unsigned i = 0; i < 1000 && g->cpu.pc != RETURN; i++) step(g);
		assert(g->cpu.pc == RETURN && g->cpu.s == (uint8_t) s);
		assert(g->cpu.a == 0xC1 && g->cpu.x == 0x47 && g->cpu.y == 0x19);
		assert(g->cpu.p == 0x24);
		assert(g->ram[0x0A] == 0xA5);
	}

	memcpy(g->rom + 0x23, disabled, sizeof(disabled));
	g->cpu.pc = RETURN;
	g->cpu.a = 0xC1;
	g->cpu.x = 0x47;
	g->cpu.y = 0x19;
	g->cpu.s = 0xFF;
	g->cpu.p = 0x24;
	g->ram[0x0C] = 0;
	g->irq = g->nmi = false;
	for (int bit = 7; bit >= 5; bit--)
		gamateUartReceiveBit(g, (0xA5 >> bit) & 1);
	size_t stateSize = gamateStateSize(g);
	uint8_t* state = malloc(stateSize);
	assert(state);
	assert(gamateSaveState(g, state, stateSize));
	g->uartRx = g->uartRxBits = 0;
	g->nmi = false;
	assert(gamateLoadState(g, state, stateSize));
	assert(g->uartRxBits == 3);
	for (int bit = 4; bit >= 0; bit--)
		gamateUartReceiveBit(g, (0xA5 >> bit) & 1);
	step(g);
	for (unsigned i = 0; i < 1000 && g->cpu.pc != RETURN; i++) step(g);
	assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
	assert(g->ram[0x0A] == 0xA5);
	assert(!g->nmi);
	free(state);

	memcpy(g->rom + 0x23, direct, sizeof(direct));
	g->cpu.pc = RETURN;
	g->cpu.a = 0xC1;
	g->cpu.x = 0x47;
	g->cpu.y = 0x19;
	g->cpu.s = 0xFF;
	g->cpu.p = 0x24;
	g->ram[0x0C] = 1;
	g->ram[0x08] = 0;
	g->irq = g->nmi = false;
	for (int bit = 7; bit >= 0; bit--)
		gamateUartReceiveBit(g, (0xA5 >> bit) & 1);
	assert(g->nmi);
	step(g);
	stateSize = gamateStateSize(g);
	state = malloc(stateSize);
	assert(state);
	bool savedInCallback = false;
	for (unsigned i = 0; i < 100 && g->cpu.pc != RETURN; i++) {
		if (g->cpu.pc >= 0x6023 && g->cpu.pc < 0x602C) {
			assert(gamateSaveState(g, state, stateSize));
			savedInCallback = true;
			break;
		}
		step(g);
	}
	assert(savedInCallback);
	g->cpu.a = 0;
	g->cpu.x = 0;
	g->cpu.y = 0;
	g->ram[0x08] = 0xFF;
	assert(gamateLoadState(g, state, stateSize));
	for (unsigned i = 0; i < 1000 && g->cpu.pc != RETURN; i++) step(g);
	assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
	assert(g->cpu.a == 0xC1 && g->cpu.x == 0x34 && g->cpu.y == 0x56);
	assert(g->cpu.p == 0x24 && g->ram[0x08] == 1);
	assert(g->ram[0x0A] == 0xA5 && !g->nmi);
	free(state);

	g->rom[0x23] = 0x60;
	g->rom[0x24] = 0;
	g->rom[0x25] = 0;
	g->rom[0x26] = 0x4C;
	g->rom[0x27] = 0x30;
	g->rom[0x28] = 0x60;
}

static void testIrqWaits(struct Gamate* g) {
	static const struct {
		uint16_t slot;
		uint8_t threshold;
	} services[] = {
		{ 0xF003, 8 },
		{ 0xF006, 5 },
		{ 0xF009, 24 },
	};
	static const uint8_t waitPs[] = { 0x20, 0x28, 0x60 };
	static const uint8_t readyPs[] = { 0x24, 0x28, 0x60, 0x64 };

	for (size_t service = 0; service < sizeof(services) / sizeof(services[0]); service++) {
		for (unsigned counter = 0; counter <= 0xFF; counter++) {
			const uint8_t* ps = counter < services[service].threshold ? waitPs : readyPs;
			unsigned count = counter < services[service].threshold ?
				sizeof(waitPs) : sizeof(readyPs);
			for (unsigned i = 0; i < count; i++) {
				g->ram[0x0B] = (uint8_t) counter;
				g->ram[0x0C] = 0;
				uint64_t irqs = g->diagnostics.irqsTaken;
				uint64_t clocks = g->masterClocks;
				uint64_t vramWrites = g->diagnostics.vramWrites;
				uint64_t lcdWrites = g->diagnostics.lcdWrites;
				uint8_t p = ps[i];
				call(g, services[service].slot, 0xA5, 0x35, 0x68, p, 1000000);
				unsigned expected = counter < services[service].threshold ?
					services[service].threshold - counter : 0;
				assert(g->diagnostics.irqsTaken - irqs == expected);
				assert(g->ram[0x0B] == 0);
				assert(g->cpu.a == 0 && g->cpu.x == 0x35 && g->cpu.y == 0x68);
				assert(g->cpu.p == (uint8_t) ((p & 0x7C) | 0x03));
				assert(g->cpu.s == 0xFF);
				assert(g->diagnostics.vramWrites == vramWrites);
				assert(g->diagnostics.lcdWrites == lcdWrites);
				if (!expected) assert(g->masterClocks - clocks == 42);
			}
		}

		g->ram[0x0B] = (uint8_t) (services[service].threshold - 1);
		g->ram[0x0C] = 1;
		uint64_t irqs = g->diagnostics.irqsTaken;
		call(g, services[service].slot, 0xA5, 0x35, 0x68, 0x20, 100000);
		assert(g->diagnostics.irqsTaken - irqs == 1);
		assert(g->ram[0x0B] == 0);
		assert(g->cpu.a == 0 && g->cpu.x == 0x44 && g->cpu.y == 0x68);
		assert(g->cpu.p == 0x23 && g->cpu.s == 0xFF);
	}
}

static void testRecords(struct Gamate* g) {
	uint8_t expected[0x100];
	for (unsigned i = 0; i < sizeof(expected); i++) expected[i] = (uint8_t) (i ^ 0x5A);
	memcpy(g->ram, expected, sizeof(expected));
	for (unsigned i = 0; i < 16; i++) expected[0x23 + 8 * i] = expected[0x28 + 8 * i] = 0xFF;
	uint64_t clocks = g->masterClocks;
	call(g, 0xF024, 0x13, 0x49, 0x72, 0x24, 10000);
	assert(g->masterClocks - clocks == 824);
	assert(!memcmp(g->ram, expected, sizeof(expected)));
	assert(g->cpu.a == 0x80 && g->cpu.x == 0 && g->cpu.y == 0x80);
	assert(g->cpu.p == 0x66);
}

static void testClear(struct Gamate* g) {
	for (unsigned control = 0; control <= 0x40; control += 0x40) {
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0x15] = (uint8_t) control;
		uint64_t writes = g->diagnostics.vramWrites, lcd = g->diagnostics.lcdWrites;
		uint64_t clocks = g->masterClocks;
		call(g, 0xF00C, 0x27, 0x81, 0x76, 0x64, 200000);
		for (unsigned row = 0; row < 256; row++) {
			for (unsigned column = 0; column < 32; column++) {
				bool cleared = control ? row <= 230 && column == 0 : row < 200;
				for (unsigned plane = 0; plane < 2; plane++) {
					size_t offset = ((row * 32 + column) << 1) | plane;
					assert(g->vram[offset] == (cleared ? 0 : 0xA5));
				}
			}
		}
		assert(g->diagnostics.vramWrites - writes == 12800);
		assert(g->diagnostics.lcdWrites - lcd == 13602);
		assert(g->masterClocks - clocks == 247326);
		assert(g->cpu.a == 0x40 && g->cpu.x == 0 && g->cpu.y == 0xC8);
		assert(g->cpu.p == 0x65 && g->ram[0x1E] == 0x80);
	}
}

static void testStartupArtService(struct Gamate* g) {
	static const uint8_t statuses[] = { 0x24, 0x2C, 0x34, 0x64 };
	static const uint8_t stacks[] = { 0, 1, 0xFE, 0xFF };
	static const uint8_t controls[] = { 0, 0x20, 0x80 };
	for (unsigned p = 0; p < sizeof(statuses); p++) {
		for (unsigned s = 0; s < sizeof(stacks); s++) {
			for (unsigned c = 0; c < sizeof(controls); c++) {
				memset(g->vram, 0xA5, sizeof(g->vram));
				g->ram[0x15] = controls[c];
				uint8_t lowRam[0x100];
				memcpy(lowRam, g->ram, sizeof(lowRam));
				uint64_t writes = g->diagnostics.vramWrites, lcd = g->diagnostics.lcdWrites;
				prepareCallWithStack(g, 0xF000, 0x12, 0x34, 0x56, statuses[p], stacks[s]);
				uint64_t clocks = g->masterClocks;
				runUntil(g, RETURN, 10000);
				assertStartupVram(g, 0xA5);
				assert(!memcmp(g->ram, lowRam, sizeof(lowRam)));
				assert(g->diagnostics.vramWrites - writes == 64);
				assert(g->diagnostics.lcdWrites - lcd == 81);
				assert(g->masterClocks - clocks == 3278);
				assert(g->cpu.a == 0x38 && g->cpu.x == 0x40 && g->cpu.y == 0x20);
				assert(g->cpu.s == stacks[s] && g->cpu.p == (uint8_t) ((statuses[p] & 0x1C) | 0x22));
				assert(g->vramAddress == 0x128B && g->vramPlane);
			}
		}
	}
	static const unsigned deadlines[] = { 100, 800, 2000, 3200 };
	for (unsigned i = 0; i < sizeof(deadlines) / sizeof(deadlines[0]); i++) {
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0x15] = g->ram[0x0B] = g->ram[0x0C] = 0;
		memset(g->ram + 0x0E, 0, 4);
		prepareCallWithStack(g, 0xF000, 0x12, 0x34, 0x56, 0x20, 0);
		g->irqClocks = 32768 - deadlines[i];
		uint64_t clocks = g->masterClocks, irqs = g->diagnostics.irqsTaken;
		runUntil(g, RETURN, 10000);
		assert(g->diagnostics.irqsTaken == irqs + 1);
		assert(g->masterClocks - clocks == 3278 + 142);
		assertStartupVram(g, 0xA5);
		assert(g->cpu.a == 0x38 && g->cpu.x == 0x40 && g->cpu.y == 0x20);
		assert(g->cpu.s == 0 && g->cpu.p == 0x22);
	}
}

static unsigned glyphIndex(uint8_t selector) {
	if (selector <= 0x20) return 1;
	if (selector <= 0x40) return ((selector + 32u - 0x2F) & 31) + 1;
	return ((selector - 1u) & 31) + 1;
}

static uint16_t glyphAddress(uint8_t selector) {
	unsigned base = selector <= 0x40 ? 0x6021 : selector <= 0x60 ? 0x6079 : 0x6149;
	return (uint16_t) (base + 8 * glyphIndex(selector));
}

static uint64_t authenticGlyphRunClocks(uint8_t selector) {
	unsigned baseLow = selector <= 0x40 ? 0x21 : selector <= 0x60 ? 0x79 : 0x49;
	unsigned offset = 8 * glyphIndex(selector);
	unsigned crossings = 0;
	for (unsigned row = 0; row < 8; row++) crossings += baseLow + offset + row > 0xFF;
	unsigned tile = selector < 0x20 ? 440 : selector == 0x20 ? 428 :
		selector <= 0x40 ? 456 : selector <= 0x60 ? 440 : 426;
	return 68 + tile + 2 * crossings;
}

static void putExpected(uint8_t* vram, unsigned column, unsigned row, uint8_t value) {
	unsigned offset = (((row & 0xFF) * 32 + (column & 31)) << 1) | ((column >> 7) & 1);
	vram[offset] = value;
}

static void testGlyphs(struct Gamate* g) {
	for (unsigned i = 0; i < g->romSize; i++) g->rom[i] = (uint8_t) (i * 73 + i / 7 + 0x5D);
	for (unsigned selector = 0; selector < 256; selector++) {
		for (unsigned initialV = 0; initialV <= 0x40; initialV += 0x40) {
			memset(g->vram, 0xA5, sizeof(g->vram));
			g->ram[0] = 0;
			g->ram[1] = 3;
			g->ram[0x15] = 0;
			g->ram[0x1A] = 0xA5;
			g->ram[0x300] = 1;
			g->ram[0x301] = (uint8_t) selector;
			uint64_t writes = g->diagnostics.vramWrites, lcd = g->diagnostics.lcdWrites;
			uint64_t clocks = g->masterClocks;
			call(g, 0xF012, 0x93, 0xF9, 0xFC, (uint8_t) (0x24 | initialV), 10000);
			assert(g->masterClocks - clocks == authenticGlyphRunClocks((uint8_t) selector));
			for (unsigned row = 0; row < 8; row++) {
				unsigned address = (((0xFC + row) & 0xFF) * 32 + 31) * 2 + 1;
				assert(g->vram[address] == g->rom[glyphAddress(selector) - 0x6000 + row]);
			}
			bool overflow = selector <= 0x20 ? initialV != 0 :
				selector >= 0x80 && selector <= 0xE0;
			assert(g->cpu.a == 1 && g->cpu.y == 1);
			assert(g->cpu.x == (uint8_t) (8 * glyphIndex(selector)));
			assert((g->cpu.p & 0x4C) == (uint8_t) (0x04 | (overflow ? 0x40 : 0)));
			assert(g->diagnostics.vramWrites - writes == 8);
			assert(g->diagnostics.lcdWrites - lcd == 11);
		}
	}

	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x300] = 2;
	for (unsigned pair = 0; pair < 0x10000; pair++) {
		uint8_t first = (uint8_t) (pair >> 8), last = (uint8_t) pair;
		g->ram[0x301] = first;
		g->ram[0x302] = last;
		uint64_t clocks = g->masterClocks;
		call(g, 0xF012, 0, 0, 0, 0x64, 10000);
		assert(g->masterClocks - clocks == authenticGlyphRunClocks(first) +
			authenticGlyphRunClocks(last) - 68);
		bool overflow = last <= 0x20 ?
			(first <= 0x20 || (first >= 0x80 && first <= 0xE0)) :
			(last >= 0x80 && last <= 0xE0);
		assert((g->cpu.p & 0x4C) == (uint8_t) (0x04 | (overflow ? 0x40 : 0)));
	}

	uint8_t expected[0x4000];
	memset(expected, 0xA5, sizeof(expected));
	memset(g->vram, 0xA5, sizeof(g->vram));
	g->ram[0] = 0;
	g->ram[1] = 2;
	g->ram[0x15] = 0;
	g->ram[0x200] = 0;
	for (unsigned i = 1; i < 256; i++) g->ram[0x200 + i] = (uint8_t) (i * 17);
	uint64_t expectedClocks = 68;
	for (unsigned tile = 0; tile < 256; tile++) {
		uint8_t selector = g->ram[0x200 + ((tile + 1) & 0xFF)];
		expectedClocks += authenticGlyphRunClocks(selector) - 68;
		for (unsigned row = 0; row < 8; row++) {
			putExpected(expected, (0x80 + 31 + tile) & 0xFF, 0xFC + row,
				g->rom[glyphAddress(selector) - 0x6000 + row]);
		}
	}
	uint64_t clocks = g->masterClocks;
	call(g, 0xF012, 0x93, 0xF9, 0xFC, 0x24, 1000000);
	assert(g->masterClocks - clocks == expectedClocks);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->cpu.a == 0 && g->cpu.y == 0 && g->cpu.x == 8);

	static const uint8_t selectors[] = { 0x00, 0x20, 0x21, 0x2E, 0x40, 0x60, 0x80, 0xE1 };
	g->ram[0] = 0xFC;
	g->ram[1] = 2;
	g->ram[0x2FC] = sizeof(selectors);
	memcpy(g->ram + 0x2FD, selectors, sizeof(selectors));
	expectedClocks = 68 + 2 * 5;
	for (size_t i = 0; i < sizeof(selectors); i++)
		expectedClocks += authenticGlyphRunClocks(selectors[i]) - 68;
	clocks = g->masterClocks;
	call(g, 0xF012, 0, 0, 0, 0x24, 10000);
	assert(g->masterClocks - clocks == expectedClocks);

	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x300] = 2;
	g->ram[0x301] = 0x80;
	g->ram[0x302] = 0x20;
	call(g, 0xF012, 0, 0, 0, 0x24, 10000);
	assert(g->cpu.a == 2 && g->cpu.y == 2 && (g->cpu.p & 0x4C) == 0x44);
	g->ram[0x301] = 0x41;
	call(g, 0xF012, 0, 0, 0, 0x64, 10000);
	assert((g->cpu.p & 0x4C) == 0x04);

	g->ram[0x300] = 1;
	g->ram[0x301] = 0x41;
	memset(g->rom + glyphAddress(0x41) - 0x6000, 0, 8);
	memset(g->vram, 0x5A, sizeof(g->vram));
	uint64_t writes = g->diagnostics.vramWrites;
	call(g, 0xF012, 0, 0, 0, 0x24, 10000);
	assert(g->diagnostics.vramWrites - writes == 8);
	for (unsigned row = 0; row < 8; row++) assert(g->vram[(row * 32 << 1) | 1] == 0);

	prepareCallWithStack(g, 0xF012, 0, 0, 0, 0x24, 3);
	runUntil(g, RETURN, 10000);
	assert(g->cpu.s == 3 && g->cpu.a == 1 && g->cpu.x == 8 && g->cpu.y == 1);
}

static void testTileStream(struct Gamate* g) {
	static const uint8_t stream[] = {
		3, 1, 0, 0x1F, 0x20, 0xFF, 0xFF, 0xFE, 0xFF, 0xFE,
	};
	uint8_t expected[0x4000];
	memset(expected, 0xA5, sizeof(expected));
	memset(g->vram, 0xA5, sizeof(g->vram));
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[6] = 0xF9;
	g->ram[7] = 0x62;
	g->ram[8] = 0x7F;
	g->ram[9] = 0x6B;
	g->ram[0x15] = 0;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	for (unsigned pass = 0; pass < 2; pass++) {
		unsigned base = pass ? 0x6B7F : 0x62F9;
		const uint8_t selectors[] = { 1, 0x1F, 0x20, 0xFE };
		const uint8_t columns[] = { 0, 2, 3, 0 };
		const uint8_t rows[] = { 3, 3, 3, 0xFF };
		for (unsigned tile = 0; tile < 4; tile++) {
			for (unsigned row = 0; row < 8; row++) {
				putExpected(expected, (pass ? 0x80 : 0) + columns[tile],
					8 * rows[tile] + row, g->rom[base + 8 * selectors[tile] + row - 0x6000]);
			}
		}
	}
	uint64_t writes = g->diagnostics.vramWrites;
	uint64_t clocks = g->masterClocks;
	call(g, 0xF01E, 0x42, 0x55, 0x71, 0x64, 100000);
	assert(g->masterClocks - clocks == 5858);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->diagnostics.vramWrites - writes == 64);
	assert(g->cpu.a == 0xFE && g->cpu.x == 0xFF && g->cpu.y == 9 &&
		(g->cpu.p & 0x7C) == 0x24);
	assert(g->ram[0] == 0 && g->ram[1] == 3 && g->ram[2] == 0x7F && g->ram[3] == 0x72);
	assert(g->ram[0x18] == 0x81 && g->ram[0x19] == 0xFF);
	assert(g->ram[0x1A] == 0xF0 && g->ram[0x1B] == 0);

	g->ram[0x300] = 0xFE;
	memset(g->ram + 0x18, 0xA5, 4);
	g->ram[2] = 0xA5;
	g->ram[3] = 0xA5;
	writes = g->diagnostics.vramWrites;
	clocks = g->masterClocks;
	call(g, 0xF01E, 0x42, 0x55, 0x71, 0x64, 10000);
	assert(g->masterClocks - clocks == 144);
	assert(g->cpu.a == 0xFE && g->cpu.x == 0x55 && g->cpu.y == 0 &&
		(g->cpu.p & 0x7C) == 0x64);
	assert(g->diagnostics.vramWrites == writes && g->ram[2] == 0xA5 && g->ram[3] == 0xA5);
	for (unsigned i = 0x18; i <= 0x1B; i++) assert(g->ram[i] == 0xA5);

	g->ram[0] = 0;
	g->ram[1] = 2;
	memset(g->ram + 0x200, 0, 0x100);
	g->ram[0x2FF] = 0xFF;
	g->ram[0x300] = 0xFE;
	clocks = g->masterClocks;
	call(g, 0xF01E, 0, 0x55, 0, 0x64, 200000);
	assert(g->masterClocks - clocks == 144 + 260 + 392 * 254 + 16);
	assert(g->ram[0] == 0 && g->ram[1] == 3 && g->cpu.y == 0 && g->cpu.x == 0x55);
	assert(g->cpu.a == 0xFE && (g->cpu.p & 0x7C) == 0x24 && g->ram[0x18] == 0x7E);

	g->ram[0] = 0;
	g->ram[1] = 2;
	memset(g->ram + 0x200, 0, 0x100);
	g->ram[0x300] = 0xFF;
	g->ram[0x301] = 0xFE;
	clocks = g->masterClocks;
	call(g, 0xF01E, 0, 0x55, 0, 0x6C, 200000);
	assert(g->masterClocks - clocks == 144 + 260 + 392 * 255 + 16);
	assert(g->ram[1] == 3 && g->cpu.y == 1 && g->cpu.x == 0x55);

	g->ram[0] = 0;
	g->ram[1] = 3;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	for (unsigned stack = 0; stack < 256; stack++) {
		prepareCallWithStack(g, 0xF01E, 0, 0x55, 0, 0x24, (uint8_t) stack);
		runUntil(g, RETURN, 100000);
		assert(g->cpu.s == stack && g->cpu.a == 0xFE && g->cpu.x == 0xFF && g->cpu.y == 9);
	}

	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x300] = 0;
	g->ram[0x302] = 0xFF;
	g->ram[0x303] = 0xFE;
	for (unsigned selector = 0; selector < 0xFF; selector++) {
		unsigned crossings = 0;
		for (unsigned plane = 0; plane < 2; plane++) {
			unsigned low = plane ? 0x7F : 0xF9;
			for (unsigned row = 0; selector && row < 8; row++)
				crossings += low + ((selector << 3) & 0xFF) + row > 0xFF;
		}
		g->ram[0x301] = (uint8_t) selector;
		g->ram[0x1E] = 0xA5;
		g->ram[0x1F] = 0x5A;
		clocks = g->masterClocks;
		call(g, 0xF01E, 0, 0x55, 0, 0x64, 10000);
		assert(g->masterClocks - clocks == 144 + 260 + 392 + 64 * (selector >> 5) +
			(selector ? 660 : 0) + 2 * crossings);
	}
}

static void testTileStreamIrqCallbacks(const struct Gamate* base) {
	static const struct {
		unsigned deadline;
		uint8_t selector;
		uint8_t expectedX;
		unsigned writes;
	} cases[] = {
		{ 98, 1, 0xFF, 16 },
		{ 218, 1, 0xFF, 16 },
		{ 560, 0, 0x44, 0 },
	};
	for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		struct Gamate g = *base;
		memset(g.vram, 0xA5, sizeof(g.vram));
		g.ram[0] = 0;
		g.ram[1] = 3;
		g.ram[0x300] = 0;
		g.ram[0x301] = cases[i].selector;
		g.ram[0x302] = 0xFF;
		g.ram[0x303] = 0xFE;
		g.ram[6] = 0xF9;
		g.ram[7] = 0x62;
		g.ram[8] = 0x7F;
		g.ram[9] = 0x6B;
		g.ram[0x0B] = 0;
		g.ram[0x0C] = 1;
		memset(g.ram + 0x0E, 0, 4);
		g.ram[0x15] = 0;
		memset(g.ram + 0x18, 0xA5, 4);
		prepareCall(&g, 0xF01E, 0x42, 0x55, 0x71, 0x20);
		g.irqClocks = GAMATE_IRQ_PERIOD - cases[i].deadline;
		uint64_t writes = g.diagnostics.vramWrites, irqs = g.diagnostics.irqsTaken;
		runUntil(&g, RETURN, 10000);
		assert(g.diagnostics.irqsTaken == irqs + 1);
		assert(g.diagnostics.vramWrites == writes + cases[i].writes);
		assert(g.cpu.a == 0xFE && g.cpu.x == cases[i].expectedX && g.cpu.y == 3);
		assert(g.cpu.s == 0xFF && (g.cpu.p & 0x7C) == 0x20);
		if (cases[i].writes) assert(g.vram[0] == 0);
	}
}

static void testTileStreamIrqPhase(const struct Gamate* base) {
	// Synthetic row with one transparent tile followed by a group-two opaque tile.
	static const uint8_t stream[] = { 3, 0, 0x41, 0xFF, 0xFE };
	static const struct {
		unsigned deadline;
		unsigned accepted;
	} cases[] = {
		{ 290, 296 }, // UMC IRQ during the advance past the transparent tile.
		{ 418, 420 }, // UMC IRQ before the first graphics source page increment.
	};
	for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		struct Gamate g = *base;
		memcpy(g.ram + 0x300, stream, sizeof(stream));
		g.ram[0] = 0;
		g.ram[1] = 3;
		g.ram[6] = 0x11;
		g.ram[7] = 0x62;
		g.ram[8] = 0x29;
		g.ram[9] = 0x63;
		g.ram[0x0B] = g.ram[0x0C] = g.ram[0x15] = 0;
		memset(g.ram + 0x0E, 0, 4);
		prepareCall(&g, 0xF01E, 0x42, 0x55, 0x71, 0x20);
		g.irqClocks = GAMATE_IRQ_PERIOD - cases[i].deadline;
		g.irq = false;
		uint64_t start = g.masterClocks;
		uint64_t irqs = g.diagnostics.irqsTaken;
		uint64_t elapsed = 0;
		while (g.diagnostics.irqsTaken == irqs) {
			elapsed = g.masterClocks - start;
			assert(elapsed <= cases[i].accepted);
			step(&g);
		}
		assert(elapsed == cases[i].accepted);
		runUntil(&g, RETURN, 10000);
		assert(g.diagnostics.irqsTaken == irqs + 1);
	}
}

static void testRectangle(struct Gamate* g) {
	for (unsigned plane = 0; plane < 2; plane++) {
		for (unsigned shape = 0; shape < 4; shape++) {
			uint8_t expected[0x4000];
			memset(expected, 0xA5, sizeof(expected));
			memset(g->vram, 0xA5, sizeof(g->vram));
			g->ram[0x15] = 0;
			g->ram[0x1C] = shape == 0 ? 16 : shape == 1 ? 0 : shape == 2 ? 8 : 8;
			g->ram[0x1D] = shape == 0 ? 3 : shape == 1 ? 1 : shape == 2 ? 0 : 1;
			unsigned columns = shape == 0 ? 2 : shape == 1 ? 256 : 1;
			unsigned rows = shape == 0 ? 3 : shape == 1 ? 1 : shape == 2 ? 256 : 1;
			for (unsigned column = 0; column < columns; column++) {
				for (unsigned row = 0; row < rows; row++)
					putExpected(expected, (0x80 * plane + 31 + column) & 0xFF, 0xFE + row, 0x5A);
			}
			uint64_t writes = g->diagnostics.vramWrites, lcd = g->diagnostics.lcdWrites;
			uint64_t clocks = g->masterClocks;
			call(g, plane ? 0xF02D : 0xF02A, 0x5A, 0xF8, 0xFE, 0x64, 100000);
			unsigned baseline = plane ? 120u : 126u;
			assert(g->masterClocks - clocks ==
				baseline + columns * 58u + columns * rows * 18u);
			assert(!memcmp(g->vram, expected, sizeof(expected)));
			assert(g->diagnostics.vramWrites - writes == columns * rows);
			assert(g->diagnostics.lcdWrites - lcd == 1 + columns * (2 + rows));
			assert(g->cpu.a == 0x5A && g->cpu.x == 0 && g->cpu.y == 0 && g->cpu.p == 0x66);
			assert(g->ram[0xA8] == 0x80 * plane && g->ram[0x19] == 0xFE && g->ram[0x1A] == 0x5A);
		}
	}
}

static void testRectangleTimingAndIrq(struct Gamate* g) {
	static const uint8_t callback[] = { 0xA2, 0x44, 0xA0, 0x77, 0xA9, 0xB3, 0x60 };
	uint8_t savedCallback[sizeof(callback)];
	memcpy(savedCallback, g->rom + 0x26, sizeof(savedCallback));
	memcpy(g->rom + 0x26, callback, sizeof(callback));

	for (unsigned plane = 0; plane < 2; plane++) {
		uint16_t service = plane ? 0xF02D : 0xF02A;
		g->ram[0x15] = 0;
		g->ram[0x1C] = 8;
		g->ram[0x1D] = 1;
		g->vramAddress = 0;
		g->vramPlane = false;
		prepareCall(g, service, 0x5A, 0x13, 0xF8, 0x24);
		uint64_t start = g->masterClocks, lcd = g->diagnostics.lcdWrites;
		for (unsigned event = 0; event < 4; event++) {
			uint64_t tick = 0;
			for (unsigned instruction = 0; instruction < 1000 &&
					g->diagnostics.lcdWrites == lcd + event; instruction++) {
				tick = g->masterClocks - start;
				step(g);
			}
			assert(g->diagnostics.lcdWrites == lcd + event + 1);
			if (event == 1) {
				assert(tick == (plane ? 116u : 122u));
				assert(g->vramAddress == 0x1F00 && !g->vramPlane);
			} else if (event == 2) {
				assert(tick == (plane ? 130u : 136u));
				assert(g->vramAddress == 0x1F02 && g->vramPlane == (plane != 0));
			} else if (event == 3) {
				assert(tick == (plane ? 150u : 156u));
			}
		}
		runUntil(g, RETURN, 10000);

		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0x0B] = 0;
		g->ram[0x0C] = 1;
		memset(g->ram + 0x0E, 0, 4);
		g->ram[0x1C] = 8;
		g->ram[0x1D] = 1;
		prepareCall(g, service, 0x5A, 0x13, 0xF8, 0x20);
		g->irqClocks = GAMATE_IRQ_PERIOD - (plane ? 94 : 102);
		uint64_t writes = g->diagnostics.vramWrites, irqs = g->diagnostics.irqsTaken;
		runUntil(g, RETURN, 10000);
		assert(g->diagnostics.irqsTaken == irqs + 1);
		assert(g->diagnostics.vramWrites == writes + 1);
		assert(g->vram[(0x1F02 << 1) | plane] == 0x5A);
		assert(g->cpu.a == 0x5A && g->cpu.x == 0 && g->cpu.y == 0);
		assert(g->cpu.s == 0xFF && g->cpu.p == 0x22);
	}
	memcpy(g->rom + 0x26, savedCallback, sizeof(savedCallback));
}

static void testBitmapCopy(struct Gamate* g) {
	static const struct {
		uint8_t horizontal;
		uint8_t rows;
		uint16_t plane0;
		uint16_t plane1;
	} shapes[] = {
		{ 8, 8, 0x6000, 0x6100 },
		{ 8, 1, 0x6000, 0x6100 },
		{ 16, 8, 0x6000, 0x6100 },
		{ 24, 8, 0x6000, 0x6100 },
		{ 32, 8, 0x6000, 0x6100 },
		{ 24, 8, 0x6000, 0x60FE },
		{ 8, 0, 0x6000, 0x6100 },
		{ 24, 0, 0x6000, 0x60FE },
	};
	for (size_t s = 0; s < sizeof(shapes) / sizeof(shapes[0]); s++) {
		for (unsigned i = 0; i < 0x4000; i++)
			g->rom[i] = (uint8_t) (i * 73 + i / 7);
		uint8_t expected[0x4000];
		memset(expected, 0xA5, sizeof(expected));
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0x00] = (uint8_t) shapes[s].plane0;
		g->ram[0x01] = (uint8_t) (shapes[s].plane0 >> 8);
		g->ram[0x02] = (uint8_t) shapes[s].plane1;
		g->ram[0x03] = (uint8_t) (shapes[s].plane1 >> 8);
		g->ram[0x15] = 0x20;
		g->ram[0x1C] = shapes[s].horizontal;
		g->ram[0x1D] = shapes[s].rows;
		unsigned columns = shapes[s].horizontal >> 3;
		unsigned rows = shapes[s].rows ? shapes[s].rows : 256;
		unsigned plane0Offset = shapes[s].plane0 - 0x6000;
		unsigned plane1Offset = shapes[s].plane1 - 0x6000;
		unsigned crossingReads = 0;
		for (unsigned column = 0; column < columns; column++) {
			for (unsigned row = 0; row < rows; row++) {
				unsigned index = (column * rows + row) & 0xFF;
				crossingReads += (shapes[s].plane0 & 0xFF) + index > 0xFF;
				crossingReads += (shapes[s].plane1 & 0xFF) + index > 0xFF;
				uint8_t source0 = g->rom[(plane0Offset + column * rows + row) & 0x3FFF];
				uint8_t source1 = g->rom[(plane1Offset + column * rows + row) & 0x3FFF];
				putExpected(expected, column + 2, row + 0xF8, source0);
				putExpected(expected, 0x80 + column + 2, row + 0xF8, source1);
			}
		}
		uint64_t writes = g->diagnostics.vramWrites;
		uint64_t lcd = g->diagnostics.lcdWrites;
		uint64_t clocks = g->masterClocks;
		call(g, 0xF015, 0xA5, 0x13, 0xF8, 0x64, 100000);
		// A 256-byte source-index wrap retains the ordinary per-row timing.
		assert(g->masterClocks - clocks ==
			234u + columns * (132u + 76u * rows) + 2u * crossingReads);
		assert(!memcmp(g->vram, expected, sizeof(g->vram)));
		assert(g->diagnostics.vramWrites - writes == 2 * columns * rows);
		assert(g->diagnostics.lcdWrites - lcd == 1 + 2 * columns * (2 + rows));
		// A, N/Z/C, `$00`-`$01` and the `$18`-`$1F` scratch bytes are outside the retained contract.
		assert(g->cpu.x == 0x13);
		assert(g->cpu.y == (columns * rows & 0xFF));
		assert((g->cpu.p & 0x4C) == 0x44);
		assert(g->ram[0x002] == (uint8_t) shapes[s].plane1);
		assert(g->ram[0x003] == (uint8_t) (shapes[s].plane1 >> 8));
		if (!rows) {
			assert(g->ram[0x000] == (uint8_t) shapes[s].plane1);
			assert(g->ram[0x001] == (uint8_t) (shapes[s].plane1 >> 8));
			assert((g->cpu.p & 0x83) == 0x02);
		}
	}
}

struct LcdWritePhase {
	uint64_t start, tick[73];
	unsigned events;
};

struct FixedRectangleTrace {
	uint8_t registers[838], values[838];
	uint64_t start, ticks[838];
	unsigned events;
};

static void captureFixedRectangle(void* context, const struct Gamate* g,
		uint8_t reg, uint8_t value) {
	struct FixedRectangleTrace* trace = context;
	if (trace->events < sizeof(trace->registers)) {
		trace->registers[trace->events] = reg;
		trace->values[trace->events] = value;
		trace->ticks[trace->events] = g->masterClocks - trace->start;
	}
	trace->events++;
}

static void captureLcdWritePhase(void* context, const struct Gamate* g,
		uint8_t reg, uint8_t value) {
	struct LcdWritePhase* phase = context;
	(void) reg;
	(void) value;
	if (phase->events < sizeof(phase->tick) / sizeof(phase->tick[0]))
		phase->tick[phase->events] = g->masterClocks - phase->start;
	phase->events++;
}

static void testTileStreamWritePhase(struct Gamate* g) {
	static const uint8_t stream[] = { 3, 1, 0xFF, 0xFE };
	// UMC address and data timestamps for one opaque tile in each plane.
	static const unsigned ticks[] = {
		254, 280, 310, 344, 378, 412, 446, 480, 514, 548,
		982, 1008, 1036, 1068, 1100, 1132, 1164, 1196, 1228, 1260,
	};
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[6] = 0xF9;
	g->ram[7] = 0x62;
	g->ram[8] = 0x7F;
	g->ram[9] = 0x6B;
	g->ram[0x15] = 0;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	struct LcdWritePhase phase = { .start = g->masterClocks };
	gamateSetLcdDiagnosticWatch(g, captureLcdWritePhase, &phase);
	call(g, 0xF01E, 0x42, 0x55, 0x71, 0x24, 10000);
	gamateSetLcdDiagnosticWatch(g, NULL, NULL);
	assert(phase.events == 1 + sizeof(ticks) / sizeof(ticks[0]));
	for (unsigned i = 0; i < sizeof(ticks) / sizeof(ticks[0]); i++)
		assert(phase.tick[i + 1] == ticks[i]);
	assert(g->masterClocks - phase.start == 1472);
}

static void testBitmapWritePhase(struct Gamate* g) {
	static const unsigned columnTicks[] = { 142, 816, 1568, 2242 };
	g->ram[0] = 0;
	g->ram[1] = 0x62;
	g->ram[2] = 0;
	g->ram[3] = 0x6A;
	g->ram[0x15] = 0;
	g->ram[0x1C] = 16;
	g->ram[0x1D] = 16;
	struct LcdWritePhase phase = { .start = g->masterClocks };
	gamateSetLcdDiagnosticWatch(g, captureLcdWritePhase, &phase);
	prepareCall(g, 0xF015, 0xA5, 0x60, 0x18, 0x20);
	runUntil(g, RETURN, 10000);
	gamateSetLcdDiagnosticWatch(g, NULL, NULL);
	assert(phase.events == 73 && phase.tick[0] == 70);
	for (unsigned column = 0; column < 4; column++) {
		unsigned event = 1 + column * 18;
		assert(phase.tick[event] == columnTicks[column]);
		assert(phase.tick[event + 1] == columnTicks[column] + 14);
		for (unsigned row = 0; row < 16; row++)
			assert(phase.tick[event + 2 + row] ==
				columnTicks[column] + 44 + row * 38);
	}
}

static void testBitmapIrqPhase(struct Gamate* g) {
	static const struct {
		unsigned columns, rows, low0, low1, deadline, accepted;
	} cases[] = {
		{ 14, 16, 0x80, 0x60, 3810, 3812 },
		{ 1, 0, 0xF9, 0x7F, 10000, 10000 },
	};
	static const uint8_t flags[] = { 0x20, 0x68 };
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		for (unsigned p = 0; p < sizeof(flags); p++) {
			unsigned columns = cases[i].columns, rows = cases[i].rows ? cases[i].rows : 256;
			unsigned bases[] = { 0x6200 + cases[i].low0, 0x6A00 + cases[i].low1 };
			uint8_t expected[0x4000];
			memset(expected, 0xA5, sizeof(expected));
			memset(g->vram, 0xA5, sizeof(g->vram));
			for (unsigned plane = 0; plane < 2; plane++) {
				g->ram[2 * plane] = (uint8_t) bases[plane];
				g->ram[2 * plane + 1] = (uint8_t) (bases[plane] >> 8);
			}
			g->ram[0x15] = 0;
			g->ram[0x1C] = 8 * columns;
			g->ram[0x1D] = cases[i].rows;
			g->ram[0x0B] = g->ram[0x0C] = 0;
			memset(g->ram + 0x0E, 0, 4);
			unsigned crossings = 0;
			for (unsigned column = 0; column < columns; column++) {
				for (unsigned row = 0; row < rows; row++) {
					unsigned index = column * rows + row;
					for (unsigned plane = 0; plane < 2; plane++) {
						crossings += (bases[plane] & 0xFF) + (index & 0xFF) > 255;
						putExpected(expected, 0x80 * plane + 3 + column, 40 + row,
							g->rom[bases[plane] + index - 0x6000]);
					}
				}
			}
			prepareCall(g, 0xF015, 0xA5, 24, 40, flags[p]);
			g->irqClocks = 32768 - cases[i].deadline;
			uint64_t start = g->masterClocks, irqs = g->diagnostics.irqsTaken, accepted = 0;
			for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
					instruction++) {
				uint64_t before = g->masterClocks;
				step(g);
				if (g->diagnostics.irqsTaken != irqs && !accepted) accepted = before - start;
			}
			assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
			assert(accepted == cases[i].accepted && g->diagnostics.irqsTaken == irqs + 1);
			assert(g->masterClocks - start ==
				234 + columns * (132 + 76 * rows) + 2 * crossings + 142);
			assert(!memcmp(g->vram, expected, sizeof(expected)));
			assert(g->cpu.x == 24 && g->cpu.y == (columns * rows & 0xFF));
			assert((g->cpu.p & 0x4C) == (flags[p] & 0x4C));
			assert(g->ram[2] == cases[i].low1 && g->ram[3] == 0x6A);
			assert(g->ram[0x0B] == 1 && g->ram[0x11] == 1);
		}
	}
}

static void testFixedRectangle(struct Gamate* g) {
	static const uint8_t controls[] = { 0, 0x40, 0x80, 0xFF };
	static const uint8_t ps[] = { 0x24, 0x28, 0x64, 0x68 };
	for (unsigned c = 0; c < sizeof(controls); c++) {
		for (unsigned p = 0; p < sizeof(ps); p++) {
			uint8_t expected[0x4000];
			memset(expected, 0xA5, sizeof(expected));
			memset(g->vram, 0xA5, sizeof(g->vram));
			g->ram[0x15] = controls[c];
			g->ram[0x18] = 0x5A;
			g->ram[0x19] = 0x5A;
			g->ram[0x1A] = 0x5A;
			g->ram[0x1C] = 0x5A;
			g->ram[0x1D] = 0x5A;
			g->ram[0xA8] = 0x5A;
			uint64_t writes = g->diagnostics.vramWrites;
			uint64_t lcd = g->diagnostics.lcdWrites;
			uint64_t clocks = g->masterClocks;
			struct FixedRectangleTrace trace = { .start = clocks };
			gamateSetLcdDiagnosticWatch(g, captureFixedRectangle, &trace);
			prepareCall(g, 0xF00F, 0xA5, 0x35, 0x68, ps[p]);
			for (unsigned instruction = 0; instruction < 20000 && g->cpu.pc != RETURN; instruction++)
				step(g);
			gamateSetLcdDiagnosticWatch(g, NULL, NULL);
			assert(g->cpu.pc == RETURN);
			for (unsigned row = 0xE6; row <= 0xFE; row++) {
				for (unsigned column = 0; column < 31; column++)
					putExpected(expected, column, row, 0);
			}
			assert(!memcmp(g->vram, expected, sizeof(g->vram)));
			assert(g->diagnostics.vramWrites - writes == 775);
			assert(g->diagnostics.lcdWrites - lcd == 838);
			assert(trace.events == 838);
			assert(trace.registers[0] == 1 && trace.values[0] == (uint8_t) (controls[c] | 0x40));
			for (unsigned column = 0; column < 31; column++) {
				unsigned event = 1 + column * 27;
				assert(trace.registers[event] == 5 && trace.values[event] == 0xE6);
				assert(trace.registers[event + 1] == 4 && trace.values[event + 1] == column);
				assert(trace.ticks[event] == 132 + 508 * column);
				assert(trace.ticks[event + 1] == 144 + 508 * column);
				for (unsigned row = 0; row < 25; row++) {
					assert(trace.registers[event + 2 + row] == 7);
					assert(trace.ticks[event + 2 + row] == 164 + 508 * column + 18 * row);
				}
			}
			assert(g->masterClocks - clocks == 15930);
			assert(g->cpu.a == 0 && g->cpu.x == 0 && g->cpu.y == 0);
			assert(g->cpu.p == (uint8_t) ((ps[p] & 0x7C) | 0x03));
			assert(g->cpu.s == 0xFF);
			assert(g->ram[0x18] == 0x1F && g->ram[0x19] == 0xE6);
			assert(g->ram[0x1A] == 0 && g->ram[0x1C] == 0xFF);
			assert(g->ram[0x1D] == 0x19 && g->ram[0xA8] == 0);
			assert(g->vramAddress == 0x1FFE);
			assert(!g->vramPlane && g->incrementRow);
		}
	}
}

static void testFixedRectangleIrqPhase(struct Gamate* g) {
	static const unsigned deadlines[] = { 15000, 15250, 15500, 15750 };
	for (unsigned p = 0x20; p <= 0x60; p += 0x40) {
		for (unsigned i = 0; i < sizeof(deadlines) / sizeof(deadlines[0]); i++) {
			g->ram[0x0B] = g->ram[0x0C] = 0;
			memset(g->ram + 0x0E, 0, 4);
			prepareCall(g, 0xF00F, 0xA5, 0x35, 0x68, (uint8_t) p);
			g->irqClocks = 32768 - deadlines[i];
			uint64_t clocks = g->masterClocks, irqs = g->diagnostics.irqsTaken;
			for (unsigned instruction = 0; instruction < 20000 && g->cpu.pc != RETURN; instruction++)
				step(g);
			assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
			assert(g->masterClocks - clocks == 16072);
			assert(g->diagnostics.irqsTaken == irqs + 1 && g->ram[0x0B] == 1);
			assert(g->cpu.a == 0 && g->cpu.x == 0 && g->cpu.y == 0);
			assert(g->cpu.p == (uint8_t) (p | 3));
		}
	}
}

static void testRandom(struct Gamate* g) {
	for (uint32_t input = 0; input <= UINT16_MAX; input++) {
		for (unsigned p = 0x24; p <= 0x6C; p += 0x48) {
			g->ram[0x12] = (uint8_t) input;
			g->ram[0x13] = (uint8_t) (input >> 8);
			g->ram[0x14] = 0x5A;
			uint64_t clocks = g->masterClocks;
			call(g, 0xF030, 0x11, 0x22, 0x33, (uint8_t) p, 1000);
			uint16_t state = input ? (uint16_t) input : 0xFFFF;
			uint16_t next = (uint16_t) ((state << 1) | (((state >> 4) ^ (state >> 10)) & 1));
			assert(g->ram[0x12] == (uint8_t) next && g->ram[0x13] == next >> 8);
			assert(g->ram[0x14] == ((state >> 3) & 0x80));
			assert(g->cpu.a == (uint8_t) next && g->cpu.x == 0x22 && g->cpu.y == 0x33);
			assert(g->cpu.p == (uint8_t) (0x20 | (p & 0x4C) | (state >> 15) |
				(next & 0x80) | ((next & 0xFF) ? 0 : 2)));
			assert(g->masterClocks - clocks == (input ? 174 : 188));
		}
	}
}

static void testDigits(struct Gamate* g) {
	static const uint32_t inputs[] = { 0x123456, 0x000001, 0x000000, 0x0012FF, 0x0000FF, 0x090807 };
	for (size_t i = 0; i < sizeof(inputs) / sizeof(inputs[0]); i++) {
		uint32_t input = inputs[i];
		memset(g->ram + 0xA1, 0xA5, 8);
		call(g, 0xF033, (uint8_t) (input >> 16), (uint8_t) (input >> 8), (uint8_t) input,
			0x6C, 1000);
		bool blankSuffix = (uint8_t) input == 0xFF;
		unsigned first = 0, limit = blankSuffix ? 4 : 5;
		while (first < limit && !((input >> (20 - 4 * first)) & 15)) first++;
		for (unsigned j = 0; j < 6; j++) {
			uint8_t digit = (uint8_t) (0x30 | ((input >> (20 - 4 * j)) & 15));
			assert(g->ram[0xA2 + j] == (j < first || (blankSuffix && j >= 4) ? 0x20 : digit));
		}
		assert(g->ram[0xA1] == 6 && g->ram[0xA8] == 0xA5);
		assert(g->cpu.a == 6 && g->cpu.x == (uint8_t) (input >> 8) && g->cpu.y == first);
		assert(g->cpu.p == (0x6C | (blankSuffix && first == 4 ? 0 : 1)));
	}
}

static void testGlyphRowLatch(struct Gamate* original) {
	struct Gamate* g = malloc(sizeof(*g));
	assert(g);
	*g = *original;
	uint8_t savedGlyph[8];
	unsigned source = glyphAddress(0x51) - 0x6000;
	memcpy(savedGlyph, g->rom + source, sizeof(savedGlyph));
	memset(g->rom + source, 0xFF, sizeof(savedGlyph));
	memset(g->vram, 0, sizeof(g->vram));
	memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
	memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x300] = 1;
	g->ram[0x301] = 0x51;
	g->ram[0x15] = 0;
	g->scrollX = g->scrollY = 0;
	g->window = g->swapPlanes = g->displayBlank = g->displayStopped = false;
	// The plane-1 row-67 samples occur at clocks 320 and 482 after service entry.
	// UMC writes this row at 310. The earlier SWK writer misses the first sample at 334.
	g->lcdRowEvent = 67 * 3;
	g->lcdClock = 4;
	struct LcdWritePhase phase = { .start = g->masterClocks };
	gamateSetLcdDiagnosticWatch(g, captureLcdWritePhase, &phase);
	call(g, 0xF012, 0, 8, 64, 0x24, 1000);
	assert(g->masterClocks - phase.start == 524);
	assert(phase.events == 11 && phase.tick[3] == 214);
	for (unsigned x = 8; x < 16; x++)
		assert(g->frameBuffer[67 * GAMATE_WIDTH + x] == 2);
	memcpy(g->rom + source, savedGlyph, sizeof(savedGlyph));
	free(g);
}

static void testPairStream(struct Gamate* g) {
	static const uint8_t stream[] = {
		2, 0, 3, 0x21, 2, 0xFF, 5, 1, 1, 0xFF, 0xFE,
	};
	uint8_t expected[0x4000];
	memset(expected, 0xA5, sizeof(expected));
	memset(g->vram, 0xA5, sizeof(g->vram));
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[6] = 0xF9;
	g->ram[7] = 0x62;
	g->ram[8] = 0x7F;
	g->ram[9] = 0x6B;
	g->ram[0x15] = 0;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	for (unsigned plane = 0; plane < 2; plane++) {
		unsigned base = plane ? 0x6B7F : 0x62F9;
		const uint8_t tiles[] = { 0x21, 0x21, 1 };
		const uint8_t columns[] = { 3, 4, 0 };
		const uint8_t rows[] = { 2, 2, 5 };
		for (unsigned i = 0; i < 3; i++) {
			for (unsigned row = 0; row < 8; row++) {
				putExpected(expected, 0x80 * plane + columns[i], 8 * rows[i] + row,
					g->rom[base + 8 * tiles[i] + row - 0x6000]);
			}
		}
	}
	uint64_t writes = g->diagnostics.vramWrites;
	uint64_t clocks = g->masterClocks;
	call(g, 0xF018, 0x42, 0x55, 0x71, 0x74, 100000);
	assert(g->masterClocks - clocks == 4172);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->diagnostics.vramWrites - writes == 48);
	// A, N, Z, C and the $18-$1D scratch bytes are not part of the retained return contract.
	assert(g->cpu.x == 0xFF && g->cpu.y == 10 && (g->cpu.p & 0x7C) == 0x34);
	assert(g->ram[0] == 0 && g->ram[1] == 3 && g->ram[2] == 0x7F && g->ram[3] == 0x6B);
	assert(g->ram[0x1E] == 0xFF && g->ram[0x1F] == 2);

	static const uint8_t transparent[] = { 1, 0, 0x80, 0xFF, 0xFE };
	memcpy(g->ram + 0x300, transparent, sizeof(transparent));
	writes = g->diagnostics.vramWrites;
	clocks = g->masterClocks;
	call(g, 0xF018, 0x42, 0x55, 0x71, 0x24, 100000);
	assert(g->masterClocks - clocks == 876);
	assert(g->diagnostics.vramWrites == writes);
	assert(g->cpu.x == 0x55 && g->cpu.y == 4 && (g->cpu.p & 0x7C) == 0x64);
	assert(g->ram[0x1E] == 0x55 && g->ram[0x1F] == 2);
}

static void testPairStreamIrqPhase(struct Gamate* g) {
	static const struct {
		unsigned selector, rows, deadline, accepted;
	} cases[] = {
		{ 128, 1, 324, 324 },
		{ 224, 1, 328, 328 },
		// UMC also accepts these deadlines at the measured high-index delay boundaries.
		{ 128, 1, 358, 360 },
		{ 128, 1, 362, 364 },
		{ 1, 4, 3432, 3434 },
		// UMC accepts these deadlines at the column-tail comparison boundary.
		{ 1, 1, 558, 562 },
		{ 1, 1, 560, 562 },
		{ 1, 1, 562, 562 },
		{ 32, 1, 590, 594 },
		{ 32, 1, 592, 594 },
		{ 32, 1, 594, 594 },
	};
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		unsigned selector = cases[i].selector, rows = cases[i].rows;
		unsigned low = rows == 4 ? 0xF9 : 0;
		uint8_t expected[0x4000];
		memset(expected, 0xA5, sizeof(expected));
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0] = 0;
		g->ram[1] = 3;
		g->ram[6] = low;
		g->ram[7] = 0x62;
		g->ram[8] = 0;
		g->ram[9] = 0x6A;
		g->ram[0x15] = 0;
		g->ram[0x0B] = g->ram[0x0C] = 0;
		memset(g->ram + 0x0E, 0, 4);
		unsigned crossings = 0;
		for (unsigned row = 0; row < rows; row++) {
			g->ram[0x300 + 4 * row] = 3 + row;
			g->ram[0x301 + 4 * row] = selector;
			g->ram[0x302 + 4 * row] = 1;
			g->ram[0x303 + 4 * row] = 0xFF;
			for (unsigned plane = 0; plane < 2; plane++) {
				unsigned base = plane ? 0x6A00 : 0x6200 + low;
				for (unsigned byte = 0; byte < 8; byte++) {
					unsigned offset = (uint8_t) (selector << 3) + byte;
					crossings += (base & 0xFF) + offset > 255;
					putExpected(expected, 0x80 * plane, 8 * (3 + row) + byte,
						g->rom[base + 8 * selector + byte - 0x6000]);
				}
			}
		}
		g->ram[0x300 + 4 * rows] = 0xFE;
		prepareCall(g, 0xF018, 0, 0x55, 0, 0x20);
		g->irqClocks = 32768 - cases[i].deadline;
		uint64_t start = g->masterClocks, irqs = g->diagnostics.irqsTaken, accepted = 0;
		for (unsigned instruction = 0; instruction < 10000 && g->cpu.pc != RETURN;
				instruction++) {
			uint64_t before = g->masterClocks;
			step(g);
			if (g->diagnostics.irqsTaken != irqs && !accepted) accepted = before - start;
		}
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
		assert(accepted == cases[i].accepted && g->diagnostics.irqsTaken == irqs + 1);
		assert(g->masterClocks - start ==
			144 + rows * (1392 + 64 * (selector >> 5)) + 2 * crossings + 142);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
		assert(g->cpu.x == 0xFF && g->cpu.y == 4 * rows && (g->cpu.p & 0x7C) == 0x20);
		assert(g->ram[0x0B] == 1 && g->ram[0x11] == 1);
	}
}

static void testPairStreamWritePhase(struct Gamate* g) {
	static const uint8_t stream[] = { 3, 32, 1, 0xFF, 0xFE };
	static const unsigned umcDataStart[] = { 380, 1164 };
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[6] = 0;
	g->ram[7] = 0x62;
	g->ram[8] = 0;
	g->ram[9] = 0x6A;
	g->ram[0x15] = 0;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	struct LcdWritePhase phase = { .start = g->masterClocks };
	gamateSetLcdDiagnosticWatch(g, captureLcdWritePhase, &phase);
	call(g, 0xF018, 0x42, 0x55, 0x71, 0x24, 10000);
	gamateSetLcdDiagnosticWatch(g, NULL, NULL);
	assert(phase.events == 21 && phase.tick[0] == 38);
	for (unsigned plane = 0; plane < 2; plane++) {
		// The first plane still starts four clocks after UMC.
		unsigned start = umcDataStart[plane] + (plane == 0 ? 4 : 0);
		for (unsigned byte = 0; byte < 8; byte++)
			assert(phase.tick[3 + plane * 10 + byte] == start + byte * 32);
	}
	assert(g->masterClocks - phase.start == 1600);
}

static void putLinear(uint8_t* vram, unsigned address, uint8_t value) {
	vram[(address & 0x1FFF) << 1] = value;
}

static void testRowRuns(struct Gamate* g) {
	static const uint8_t stream[] = {
		2, 0x11, 3, 0x22, 0, 0xFF, 0x80, 0x33, 1, 0xFF, 0xFE,
	};
	uint8_t expected[0x4000];
	for (size_t i = 0; i < sizeof(expected); i++) expected[i] = (uint8_t) (i * 37 + i / 5);
	memcpy(g->vram, expected, sizeof(expected));
	for (unsigned address = 0xE6 * 32; address < 0xFF * 32; address++)
		putLinear(expected, address, 0);
	unsigned address = 0xE8 * 32;
	for (unsigned i = 0; i < 3; i++) putLinear(expected, address++, 0x11);
	for (unsigned i = 0; i < 256; i++) putLinear(expected, address++, 0x22);
	putLinear(expected, 0x66 * 32, 0x33);
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x15] = 0;
	g->ram[0x1A] = 0xA5;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	uint64_t writes = g->diagnostics.vramWrites;
	call(g, 0xF01B, 0x42, 0x55, 0x71, 0x34, 100000);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->diagnostics.vramWrites - writes == 25 * 32 + 260);
	assert(g->cpu.a == 0xFE && g->cpu.x == 0 && g->cpu.y == 10 && g->cpu.p == 0x77);
	assert(g->ram[0] == 0 && g->ram[1] == 3 && g->ram[0x1A] == 0x33);
}

static void testRowLiterals(struct Gamate* g) {
	static const uint8_t stream[] = {
		2, 0x11, 0x22, 0xFF, 5, 0x33, 0xFF, 0xFE,
	};
	uint8_t expected[0x4000];
	for (unsigned i = 0; i < sizeof(expected); i++) expected[i] = (uint8_t) (i * 37 + i / 5);
	memcpy(g->vram, expected, sizeof(expected));
	for (unsigned address = 0xE6 * 32; address < 0xFF * 32; address++)
		putLinear(expected, address, 0);
	putLinear(expected, 0xE8 * 32, 0x11);
	putLinear(expected, 0xE8 * 32 + 1, 0x22);
	putLinear(expected, 0xEB * 32, 0x33);
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x15] = 0;
	g->ram[0x1A] = 0xA5;
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	uint64_t writes = g->diagnostics.vramWrites;
	uint64_t lcd = g->diagnostics.lcdWrites;
	call(g, 0xF021, 0x42, 0x55, 0x71, 0x24, 100000);
	assert(!memcmp(g->vram, expected, sizeof(g->vram)));
	assert(g->diagnostics.vramWrites - writes == 25 * 32 + 3);
	assert(g->diagnostics.lcdWrites - lcd == 858);
	assert(g->cpu.a == 0xFE && g->cpu.x == 0 && g->cpu.y == 7);
	assert(g->cpu.p == 0x27);
	assert(g->ram[0] == 0 && g->ram[1] == 3);
	assert(g->ram[0x1A] == 0xA5);
}

static void testRowLiteralCrossings(struct Gamate* g) {
	static const uint8_t stream[] = { 2, 0x11, 0x22, 0xFF, 5, 0x33, 0xFF, 0xFE };
	static const struct {
		uint8_t p, returnS, secondOffset, firstRow, secondRow, status;
	} cases[] = {
		{ 0x24, 0x00, 5, 0xE8, 0xEB, 0x27 },
		{ 0x2C, 0x01, 5, 0x48, 0x51, 0x2F },
		{ 0x24, 0xFF, 0x80, 0xE8, 0x66, 0x67 },
	};
	uint8_t saved[261], expected[0x4000];
	memcpy(saved, g->rom + 0x2FC, sizeof(saved));
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		memcpy(g->rom + 0x2FC, stream, sizeof(stream));
		g->rom[0x300] = cases[i].secondOffset;
		memset(expected, 0xA5, sizeof(expected));
		for (unsigned address = 0xE6 * 32; address < 0xFF * 32; address++)
			putLinear(expected, address, 0);
		putLinear(expected, cases[i].firstRow * 32, 0x11);
		putLinear(expected, cases[i].firstRow * 32 + 1, 0x22);
		putLinear(expected, cases[i].secondRow * 32, 0x33);
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[0] = 0xFC;
		g->ram[1] = 0x62;
		g->ram[0x15] = 0;
		g->ram[0x1A] = 0xA5;
		prepareCallWithStack(g, 0xF021, 0x42, 0x55, 0x71, cases[i].p, cases[i].returnS);
		uint64_t start = g->masterClocks;
		runUntil(g, RETURN, 100000);
		assert(g->masterClocks - start == 15848);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
		assert(g->cpu.a == 0xFE && g->cpu.x == 0 && g->cpu.y == 7);
		assert(g->cpu.s == cases[i].returnS && g->cpu.p == cases[i].status);
		assert(g->ram[0] == 0xFC && g->ram[1] == 0x62 && g->ram[0x1A] == 0xA5);
	}

	g->rom[0x2FC] = 2;
	memset(g->rom + 0x2FD, 0x11, 258);
	g->rom[0x3FF] = 0xFF;
	g->rom[0x400] = 0xFE;
	memset(expected, 0xA5, sizeof(expected));
	for (unsigned address = 0xE6 * 32; address < 0xFF * 32; address++)
		putLinear(expected, address, 0);
	for (unsigned i = 0; i < 258; i++) putLinear(expected, 0xE8 * 32 + i, 0x11);
	memset(g->vram, 0xA5, sizeof(g->vram));
	g->ram[0] = 0xFC;
	g->ram[1] = 0x62;
	g->ram[0x15] = 0;
	prepareCall(g, 0xF021, 0, 0, 0, 0x24);
	uint64_t start = g->masterClocks;
	runUntil(g, RETURN, 100000);
	assert(g->masterClocks - start == 33044);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->cpu.a == 0xFE && g->cpu.x == 0 && g->cpu.y == 4 && g->cpu.p == 0x27);
	assert(g->cpu.s == 0xFF);
	assert(g->ram[0] == 0xFC && g->ram[1] == 0x63);

	g->rom[0x2FC] = 0xFE;
	g->ram[1] = 0x62;
	start = g->masterClocks;
	call(g, 0xF021, 0, 0, 0, 0x64, 100000);
	assert(g->masterClocks - start == 15362);
	assert(g->cpu.p == 0x67);
	memcpy(g->rom + 0x2FC, saved, sizeof(saved));
}

static void testRowLiteralIrq(struct Gamate* g) {
	static const uint8_t stream[] = { 2, 0x11, 0x22, 0xFF, 0xFE };
	static const uint8_t callback[] = { 0xA2, 0x44, 0xA0, 0x77, 0xA9, 0xB3, 0x60 };
	uint8_t savedCallback[sizeof(callback)];
	memcpy(savedCallback, g->rom + 0x26, sizeof(savedCallback));
	memcpy(g->rom + 0x26, callback, sizeof(callback));
	memcpy(g->ram + 0x300, stream, sizeof(stream));
	g->ram[0] = 0;
	g->ram[1] = 3;
	g->ram[0x0B] = 0;
	g->ram[0x0C] = 1;
	memset(g->ram + 0x0E, 0, 4);
	g->ram[0x15] = 0;
	prepareCall(g, 0xF021, 0x42, 0x55, 0x71, 0x20);
	g->irqClocks = GAMATE_IRQ_PERIOD - 15310;
	uint64_t writes = g->diagnostics.vramWrites;
	uint64_t irqs = g->diagnostics.irqsTaken;
	runUntil(g, RETURN, 100000);
	assert(g->diagnostics.irqsTaken == irqs + 1);
	assert(g->diagnostics.vramWrites == writes + 802);
	assert(g->cpu.a == 0xFE && g->cpu.x == 0x44 && g->cpu.y == 4);
	assert(g->cpu.s == 0xFF && g->cpu.p == 0x23);
	memcpy(g->rom + 0x26, savedCallback, sizeof(savedCallback));
}

static uint8_t vramAt(const uint8_t* vram, unsigned column, unsigned row) {
	return vram[(((row & 0xFF) * 32 + (column & 31)) << 1) | ((column >> 7) & 1)];
}

static uint8_t sourceRow(const struct Gamate* g, unsigned plane, uint8_t selector, unsigned row) {
	unsigned base = g->ram[6 + 2 * plane] | g->ram[7 + 2 * plane] << 8;
	return g->rom[((base + 8 * selector + row) & 0xFFFF) - 0x6000];
}

static unsigned compositorTileClocks(const struct Gamate* g, uint8_t selector) {
	unsigned clocks = 64 * (selector >> 5);
	for (unsigned plane = 0; plane < 2; plane++) {
		unsigned low = g->ram[6 + 2 * plane] + 8 * (selector & 31);
		for (unsigned row = 0; row < 8; row++) clocks += low + row > 0xFF ? 2 : 0;
	}
	return clocks;
}

struct ObjectDataTrace {
	uint64_t ticks[144];
	uint16_t addresses[144];
	uint8_t planes[144];
	unsigned count;
};

static void objectDataWrite(void* context, const struct Gamate* g, uint8_t reg, uint8_t value) {
	struct ObjectDataTrace* trace = context;
	(void) value;
	if (reg != 7) return;
	if (trace->count < sizeof(trace->ticks) / sizeof(trace->ticks[0])) {
		trace->ticks[trace->count] = g->masterClocks;
		trace->addresses[trace->count] = g->vramAddress;
		trace->planes[trace->count] = g->vramPlane;
	}
	trace->count++;
}

static void modelRedraw(const struct Gamate* g, uint8_t* vram, const uint8_t* record, unsigned q) {
	uint8_t selectors[9];
	for (unsigned c = 0; c < q; c++) {
		for (unsigned r = 0; r < q; r++)
			selectors[c * q + r] = vramAt(vram, (record[5] >> 3) + c, 0xE6 + (record[6] >> 3) + r);
	}
	for (unsigned plane = 0; plane < 2; plane++) {
		for (unsigned c = 0; c < q; c++) {
			for (unsigned r = 0; r < q; r++) {
				for (unsigned k = 0; k < 8; k++) {
					putExpected(vram, 0x80 * plane + (((record[5] >> 3) + c) & 31),
						(record[6] & 0xF8) + 8 * r + k,
						sourceRow(g, plane, selectors[c * q + r], k));
				}
			}
		}
	}
}

static void modelObject(const struct Gamate* g, uint8_t* vram, const uint8_t* record, bool large) {
	unsigned height = large ? 16 : 8, columns = large ? 3 : 2, shift = record[0] & 7;
	for (unsigned row = 0; row < height; row++) {
		uint8_t source[2][3];
		for (unsigned plane = 0; plane < 2; plane++) {
			uint32_t bits;
			if (large) {
				uint8_t s = (uint8_t) (record[2] + 2 * (row >> 3));
				bits = (uint32_t) sourceRow(g, plane, s, row & 7) << 16 |
					(uint32_t) sourceRow(g, plane, (uint8_t) (s + 1), row & 7) << 8;
			} else {
				bits = (uint32_t) sourceRow(g, plane, record[2], row) << 16;
			}
			bits >>= shift;
			for (unsigned c = 0; c < columns; c++) source[plane][c] = (uint8_t) (bits >> (16 - 8 * c));
		}
		for (unsigned c = 0; c < columns; c++) {
			unsigned column = (record[0] >> 3) + c, y = record[1] + row;
			uint8_t mask = (uint8_t) ~(source[0][c] | source[1][c]);
			for (unsigned plane = 0; plane < 2; plane++) {
				uint8_t old = vramAt(vram, 0x80 * plane + column, y);
				putExpected(vram, 0x80 * plane + (column & 31), y,
					(uint8_t) (source[plane][c] | (old & mask)));
			}
		}
	}
}

static void testLargeRedrawIrqPhase(struct Gamate* g) {
	static const struct {
		unsigned record, x, y, low0, low1, deadline, accepted, captured;
	} cases[] = {
		{ 0, 40, 104, 0, 0, 260, 260, 1 },
		{ 0, 40, 104, 0, 0, 550, 552, 6 },
		{ 7, 0xF9, 0xFF, 0xF9, 0x7F, 820, 822, 5 },
		// UMC accepts the two render setup IRQs at 842 and 894.
		{ 0, 40, 104, 0, 0, 842, 848, 9 },
		{ 0, 40, 104, 0, 0, 890, 892, 9 },
	};
	static const uint8_t flags[] = { 0x20, 0x61 };
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		for (unsigned p = 0; p < sizeof(flags); p++) {
			uint8_t record[8] = { 0, 0, 0xFF, 0, 0, cases[i].x, cases[i].y, 0 };
			memset(g->ram + 0x21, 0xFF, 0x80);
			memcpy(g->ram + 0x21 + 8 * cases[i].record, record, sizeof(record));
			g->ram[6] = cases[i].low0;
			g->ram[7] = 0x70;
			g->ram[8] = cases[i].low1;
			g->ram[9] = 0x78;
			g->ram[0x15] = 0;
			g->ram[0x0B] = g->ram[0x0C] = 0;
			memset(g->ram + 0x0E, 0, 4);
			uint8_t expected[0x4000];
			memset(expected, 0xA5, sizeof(expected));
			for (unsigned c = 0; c < 3; c++)
				for (unsigned r = 0; r < 3; r++)
					putExpected(expected, (record[5] >> 3) + c,
						0xE6 + (record[6] >> 3) + r, 0);
			memcpy(g->vram, expected, sizeof(expected));
			modelRedraw(g, expected, record, 3);
			memset(g->ram + 0x308, 0x5A, 9);
			unsigned clocks = 6326 + 9084 + 9 * compositorTileClocks(g, 0) + 142;
			prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, flags[p]);
			g->irqClocks = 32768 - cases[i].deadline;
			uint64_t start = g->masterClocks, irqs = g->diagnostics.irqsTaken, accepted = 0;
			for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
					instruction++) {
				uint64_t before = g->masterClocks;
				step(g);
				if (g->diagnostics.irqsTaken != irqs && !accepted) {
					accepted = before - start;
					for (unsigned selector = 0; selector < 9; selector++)
						assert(g->ram[0x308 + selector] ==
							(selector < cases[i].captured ? 0 : 0x5A));
				}
			}
			assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
			if (accepted != cases[i].accepted || g->diagnostics.irqsTaken != irqs + 1)
				fprintf(stderr, "F027 redraw case=%u flags=%02X IRQ=%llu target=%u count=%llu clocks=%llu\n",
					i, flags[p], (unsigned long long) accepted, cases[i].accepted,
					(unsigned long long) (g->diagnostics.irqsTaken - irqs),
					(unsigned long long) (g->masterClocks - start));
			assert(accepted == cases[i].accepted && g->diagnostics.irqsTaken == irqs + 1);
			if (g->masterClocks - start != clocks)
				fprintf(stderr, "F027 IRQ case=%u flags=%02X clocks=%llu target=%u\n",
					i, flags[p], (unsigned long long) (g->masterClocks - start), clocks);
			assert(g->masterClocks - start == clocks);
			assert(!memcmp(g->vram, expected, sizeof(expected)));
			assert(g->cpu.a == 0xA5 && g->cpu.x == 0x35 && g->cpu.y == 0x68);
			assert(g->cpu.p == 0xA1);
			assert(g->ram[0x0B] == 1 && g->ram[0x11] == 1);
			assert(g->ram[0x1B] == 0 && g->ram[0x1C] == 0 && g->ram[0x1D] == 0);
			assert(g->ram[0x1E] == record[5] >> 3);
			assert(g->ram[0x1F] == (uint8_t) (0xE6 + (record[6] >> 3)));
		}
	}
}

static void testLargeRedrawWritePhase(struct Gamate* g) {
	static const uint8_t selectors[] = { 0x1F, 0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0, 0xE0, 0xFF };
	static const uint8_t sourceLows[] = { 0, 1, 0x7F, 0xF8, 0xFF };
	static const unsigned captureTicks[] = { 250, 300, 350, 430, 480, 530, 610, 660, 710 };
	static const unsigned referenceStarts[] = {
		934, 1366, 1798, 2280, 2712, 3144, 3626, 4058, 4490,
		5042, 5496, 5950, 6454, 6908, 7362, 7866, 8320, 8774,
	};
	static const int startResiduals[] = {
		62, 62, 62, 74, 74, 74, 86, 86, 86, 76, 54, 32, 22, 0, -22, -32, -54, -76,
	};
	for (unsigned i = 0; i < sizeof(sourceLows); i++) {
		bool wrap = (i & 1) != 0;
		uint8_t record[8] = { 0, 0, 0xFF, 0, 0, wrap ? 0xF8 : 0x50, wrap ? 0xF8 : 0x58, 0 };
		uint8_t expected[sizeof(g->vram)];
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21, record, sizeof(record));
		memset(g->ram + 0x308, 0x5A, 9);
		g->ram[6] = sourceLows[i];
		g->ram[7] = 0x70;
		g->ram[8] = sourceLows[sizeof(sourceLows) - 1 - i];
		g->ram[9] = 0x78;
		g->ram[0x15] = 0;
		memset(expected, 0xA5, sizeof(expected));
		for (unsigned tile = 0; tile < 9; tile++)
			putExpected(expected, (record[5] >> 3) + tile / 3,
				0xE6 + (record[6] >> 3) + tile % 3, selectors[tile]);
		memcpy(g->vram, expected, sizeof(expected));
		modelRedraw(g, expected, record, 3);

		struct ObjectDataTrace trace = { 0 };
		prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
		gamateSetLcdDiagnosticWatch(g, objectDataWrite, &trace);
		uint64_t start = g->masterClocks;
		unsigned captured = 0;
		for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN; instruction++) {
			uint64_t before = g->masterClocks;
			step(g);
			if (captured < 9 && g->ram[0x308 + captured] != 0x5A) {
				assert(g->ram[0x308 + captured] == selectors[captured]);
				assert(before - start == captureTicks[captured]);
				captured++;
			}
		}
		gamateSetLcdDiagnosticWatch(g, NULL, NULL);
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF && captured == 9);
		assert(trace.count == 144);
		unsigned extra = 0;
		for (unsigned group = 0; group < 18; group++) {
			unsigned plane = group / 9, tile = group % 9;
			uint8_t selector = selectors[tile];
			unsigned sourceLow = g->ram[6 + 2 * plane] + 8 * (selector & 31);
			unsigned column = ((record[5] >> 3) + tile / 3) & 31;
			unsigned firstRow = (record[6] & 0xF8) + 8 * (tile % 3);
			unsigned tileStart = (unsigned) ((int) referenceStarts[group] + startResiduals[group]);
			extra += 32 * (selector >> 5);
			for (unsigned row = 0; row < 8; row++) {
				unsigned write = group * 8 + row;
				extra += sourceLow + row > 0xFF ? 2 : 0;
				assert(trace.ticks[write] - start == tileStart + 32 * row + extra);
				assert(trace.addresses[write] == ((firstRow + row) & 0xFF) * 32 + column);
				assert(trace.planes[write] == plane);
			}
		}
		assert(g->masterClocks - start == 15410 + extra);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
	}
}

struct ObjectFetchTrace {
	uint64_t start, tileStarts[8];
	unsigned reads;
};

static void recordObjectFetch(void* context, const struct Gamate* g, uint16_t address, size_t offset) {
	struct ObjectFetchTrace* trace = context;
	(void) address;
	(void) offset;
	if (trace->reads < 64 && trace->reads % 8 == 0)
		trace->tileStarts[trace->reads / 8] = g->masterClocks - trace->start;
	trace->reads++;
}

static void testLargeObjectSelectorTiming(struct Gamate* g) {
	struct ObjectFetchTrace traces[2] = { 0 };
	for (unsigned i = 0; i < 2; i++) {
		uint8_t record[8] = { 40, 104, i ? 0x80 : 0, 0, 0, 0, 0, 0xFF };
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21, record, sizeof(record));
		g->ram[6] = 0;
		g->ram[7] = 0x70;
		g->ram[8] = 0;
		g->ram[9] = 0x78;
		g->ram[0x15] = 0;
		prepareCall(g, 0xF027, 0, 0, 0, 0x24);
		traces[i].start = g->masterClocks;
		gamateResetRomDiagnostics(g);
		gamateSetRomDiagnosticWatch(g, recordObjectFetch, &traces[i]);
		runUntil(g, RETURN, 100000);
		gamateSetRomDiagnosticWatch(g, NULL, NULL);
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
		assert(traces[i].reads >= 64);
	}
	// A four-group selector increase adds 128 master clocks at every tile start, on either plane.
	for (unsigned tile = 0; tile < 8; tile++)
		assert(traces[1].tileStarts[tile] - traces[0].tileStarts[tile] == 128 * (tile + 1));
}

static void testObjectBackgroundPhase(struct Gamate* g) {
	static const struct {
		unsigned record, x, y, firstData;
	} cases[] = {
		{ 0, 40, 104, 20862 }, { 6, 249, 255, 24468 },
		{ 8, 40, 104, 0 }, { 15, 249, 255, 0 },
	};
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		bool large = cases[i].record < 8;
		uint8_t record[8] = { cases[i].x, cases[i].y, 0x80, 0, 0, 0, 0, 0xFF };
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21 + 8 * cases[i].record, record, sizeof(record));
		g->ram[6] = i & 1 ? 0xF9 : 0;
		g->ram[7] = 0x70;
		g->ram[8] = i & 1 ? 0x7F : 0;
		g->ram[9] = 0x78;
		g->ram[0x15] = 0;
		g->ram[0x0B] = g->ram[0x0C] = 0;
		uint8_t expected[0x4000];
		memset(expected, 0xA5, sizeof(expected));
		memcpy(g->vram, expected, sizeof(expected));
		modelObject(g, expected, record, large);
		memset(g->ram + 0x308, 0x5A, 0x60);
		unsigned clocks = 6326 + (large ? 23326 + 1516 * (record[0] & 7) :
			7556 + 540 * (record[0] & 7));
		for (unsigned tile = 0; tile < (large ? 4 : 1); tile++)
			clocks += compositorTileClocks(g, record[2] + tile);
		prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
		uint64_t start = g->masterClocks, writes = g->diagnostics.lcdWrites, high = 0;
		struct ObjectDataTrace dataTrace = { 0 };
		if (large) gamateSetLcdDiagnosticWatch(g, objectDataWrite, &dataTrace);
		unsigned control = 1132 + 340 * cases[i].record + (large ? 0 : 44);
		unsigned height = large ? 16 : 8, columns = large ? 3 : 2;
		unsigned rowClocks = large ? 82 : 74;
		unsigned planeClocks = large ? 4034 : 1276;
		unsigned pairs = 0, reads = 0, stores = 0, capturedRows = large ? 96 : 32;
		for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
				instruction++) {
			uint64_t before = g->masterClocks, previous = g->diagnostics.lcdWrites;
			uint16_t address = g->vramAddress;
			step(g);
			uint64_t event = g->diagnostics.lcdWrites - writes;
			if (pairs && reads < capturedRows && previous == g->diagnostics.lcdWrites &&
					address != g->vramAddress) {
				assert(before - high == 16);
				reads++;
			}
			if (stores < capturedRows) {
				unsigned plane = stores / (height * columns);
				unsigned index = 0x308 + 48 * plane + stores % (height * columns);
				if (g->ram[index] == 0xA5) {
					assert(before - high == 24);
					stores++;
				}
			}
			if (previous == g->diagnostics.lcdWrites)
				continue;
			if (event == 1) {
				assert(before - start == control);
				continue;
			}
			if (large && event == 2 * capturedRows + 2)
				assert(before - start == control + 8190);
			if (event > 2 * capturedRows + 1) continue;
			if (!(event & 1)) {
				unsigned row = pairs % height, column = pairs / height % columns;
				unsigned plane = pairs / (height * columns);
				unsigned columnClocks = large ? (column ? 1332 + 1326 * (column - 1) : 0) :
					612 * column;
				uint64_t target = control + 96 + planeClocks * plane + columnClocks +
					rowClocks * row;
				high = before;
				if (before - start != target)
					fprintf(stderr, "F027 background case=%u pair=%u high=%llu target=%llu\n",
						i, pairs, (unsigned long long) (before - start),
						(unsigned long long) target);
				assert(before - start == target);
			} else {
				if (before - high != 8)
					fprintf(stderr, "F027 background case=%u pair=%u address spacing=%llu\n",
						i, pairs, (unsigned long long) (before - high));
				assert(before - high == 8);
				pairs++;
			}
		}
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF && pairs == capturedRows);
		assert(reads == capturedRows && stores == capturedRows);
		assert(g->masterClocks - start == clocks);
		if (large) {
			gamateSetLcdDiagnosticWatch(g, NULL, NULL);
			assert(dataTrace.count == 96);
			// The first write and the cadence within each column match UMC.
			// The column changes still have a different cadence.
			uint64_t tick = cases[i].firstData;
			for (unsigned row = 0; row < dataTrace.count; row++) {
				uint64_t actual = dataTrace.ticks[row] - start;
				if (actual != tick)
					fprintf(stderr, "F027 data case=%u row=%u tick=%llu target=%llu\n",
						i, row, (unsigned long long) actual, (unsigned long long) tick);
				assert(actual == tick);
				unsigned next = row + 1;
				if (next == 48) tick += 82;
				else if (next % 16 == 0) tick += 78;
				else tick += 46;
			}
		}
		assert(!memcmp(g->vram, expected, sizeof(expected)));
		assert(g->cpu.a == 0xA5 && g->cpu.x == 0x35 && g->cpu.y == 0x68);
		assert(g->cpu.p == 0xA5);
	}
}

static void testObjectIrqPhase(struct Gamate* g) {
	static const struct {
		unsigned record, shift, low0, low1, deadline, accepted;
	} cases[] = {
		{ 0, 1, 0, 0, 15604, 15604 },
		{ 6, 7, 0xF9, 0x7F, 20432, 20432 },
		{ 0, 0, 0, 0, 1382, 1386 },
	};
	static const uint8_t flags[] = { 0x20, 0x61 };
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		for (unsigned p = 0; p < sizeof(flags); p++) {
			uint8_t record[8] = { 40 + cases[i].shift, 104, 0x80, 0, 0, 0, 0, 0xFF };
			memset(g->ram + 0x21, 0xFF, 0x80);
			memcpy(g->ram + 0x21 + 8 * cases[i].record, record, sizeof(record));
			g->ram[6] = cases[i].low0;
			g->ram[7] = 0x70;
			g->ram[8] = cases[i].low1;
			g->ram[9] = 0x78;
			g->ram[0x15] = 0;
			g->ram[0x0B] = g->ram[0x0C] = 0;
			memset(g->ram + 0x0E, 0, 4);
			uint8_t expected[0x4000];
			memset(expected, 0xA5, sizeof(expected));
			memcpy(g->vram, expected, sizeof(expected));
			modelObject(g, expected, record, true);
			unsigned clocks = 6326 + 23326 + 1516 * cases[i].shift + 142;
			for (unsigned tile = 0; tile < 4; tile++)
				clocks += compositorTileClocks(g, record[2] + tile);
			uint8_t sourceSentinel = (uint8_t) ~sourceRow(g, 0, record[2], 0);
			g->ram[0x308] = 0x5A;
			g->ram[0x368] = sourceSentinel;
			prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, flags[p]);
			g->irqClocks = 32768 - cases[i].deadline;
			uint64_t start = g->masterClocks, irqs = g->diagnostics.irqsTaken, accepted = 0;
			bool backgroundRead = false, sourceWritten = false;
			for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
					instruction++) {
				uint64_t before = g->masterClocks;
				step(g);
				if (g->ram[0x308] != 0x5A) backgroundRead = true;
				if (g->ram[0x368] != sourceSentinel) {
					assert(backgroundRead);
					sourceWritten = true;
				}
				if (g->diagnostics.irqsTaken != irqs && !accepted) accepted = before - start;
			}
			assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
			assert(backgroundRead && sourceWritten);
			if (accepted != cases[i].accepted || g->diagnostics.irqsTaken != irqs + 1)
				fprintf(stderr, "F027 object case=%u flags=%02X IRQ=%llu target=%u count=%llu\n",
					i, flags[p], (unsigned long long) accepted, cases[i].accepted,
					(unsigned long long) (g->diagnostics.irqsTaken - irqs));
			assert(accepted == cases[i].accepted && g->diagnostics.irqsTaken == irqs + 1);
			assert(g->masterClocks - start == clocks);
			assert(!memcmp(g->vram, expected, sizeof(expected)));
			assert(g->cpu.a == 0xA5 && g->cpu.x == 0x35 && g->cpu.y == 0x68);
			assert(g->cpu.p == 0xA1);
			assert(g->ram[0x0B] == 1 && g->ram[0x11] == 1);
		}
	}
}

static void testObjectCompositePhase(struct Gamate* g) {
	static const struct {
		unsigned record, shift;
	} cases[] = { { 0, 0 }, { 6, 7 }, { 7, 3 }, { 8, 4 } };
	for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		bool large = cases[i].record < 8;
		unsigned last = large ? 47 : 15;
		uint8_t record[8] = { 40 + cases[i].shift, 104, 0, 0, 0, 0, 0, 0xFF };
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21 + 8 * cases[i].record, record, sizeof(record));
		memset(g->ram + 0x200, 0, 0x80);
		memset(g->ram + 0x308, 0x5A, 0xC0);
		memset(g->vram, 0xA5, sizeof(g->vram));
		g->ram[6] = 0;
		g->ram[7] = 2;
		g->ram[8] = 0x40;
		g->ram[9] = 2;
		g->ram[0x15] = 0;
		g->ram[0x0B] = g->ram[0x0C] = 0;
		unsigned clocks = 6326 + (large ? 23326 + 1516 * cases[i].shift :
			7556 + 540 * cases[i].shift);
		for (unsigned tile = 0; tile < (large ? 4 : 1); tile++)
			clocks += compositorTileClocks(g, tile);
		prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
		uint64_t start = g->masterClocks, ticks[4] = { 0 };
		for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
				instruction++) {
			uint64_t before = g->masterClocks - start;
			step(g);
			for (unsigned event = 0; event < 4; event++) {
				unsigned address = 0x368 + 0x30 * (event & 1) + last - event / 2;
				if (!ticks[event] && g->ram[address] == 0xA5) {
					assert(g->ram[0x368] == 0 && g->ram[0x398] == 0);
					ticks[event] = before;
				}
			}
		}
		assert(g->cpu.pc == RETURN && g->cpu.s == 0xFF);
		if (!ticks[0] || ticks[1] != ticks[0] + 30 ||
				(large && ticks[2] != ticks[0] + 90) || ticks[3] != ticks[2] + 30)
			fprintf(stderr, "F027 composite case=%u ticks=%llu/%llu/%llu/%llu\n", i,
				(unsigned long long) ticks[0], (unsigned long long) ticks[1],
				(unsigned long long) ticks[2], (unsigned long long) ticks[3]);
		assert(ticks[0] && ticks[1] == ticks[0] + 30);
		assert(ticks[2] > ticks[1] && ticks[3] == ticks[2] + 30);
		if (large) assert(ticks[2] == ticks[0] + 90);
		assert(g->masterClocks - start == clocks);
		for (unsigned address = 0; address < sizeof(g->vram); address++)
			assert(g->vram[address] == 0xA5);
		assert(g->cpu.a == 0xA5 && g->cpu.x == 0x35 && g->cpu.y == 0x68);
		assert(g->cpu.p == 0xA5);
	}
}

static void testSmallRedrawPhase(struct Gamate* g) {
	/* Final row-105 latches at clocks 3880 and 3910 straddle the plane-1 write at 3896. */
	static const struct {
		unsigned row, clock;
		uint16_t pixel;
	} phases[] = {
		{ 294, 8, 0 },
		{ 293, 140, 1 },
	};
	for (unsigned phase = 0; phase < sizeof(phases) / sizeof(phases[0]); phase++) {
		memset(g->ram + 0x21, 0xFF, 0x80);
		g->ram[0x66] = 40;
		g->ram[0x67] = 104;
		g->ram[0x68] = 0;
		g->ram[6] = 0;
		g->ram[7] = 2;
		g->ram[8] = 0x40;
		g->ram[9] = 2;
		g->ram[0x15] = 0;
		memset(g->ram + 0x200, 0, 0x80);
		memset(g->ram + 0x240, 0x60, 8);
		memset(g->vram, 0, sizeof(g->vram));
		memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
		memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
		g->scrollX = g->scrollY = 0;
		g->displayBlank = g->displayStopped = g->swapPlanes = g->window = false;
		g->lcdRowEvent = phases[phase].row;
		g->lcdClock = phases[phase].clock;
		prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
		uint64_t start = g->masterClocks;
		unsigned address = 2 * (105 * 32 + 6) + 1;
		uint64_t byteClock = 0;
		for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
				instruction++) {
			uint64_t before = g->masterClocks;
			step(g);
			if (g->vram[address] == 0x60 && !byteClock)
				byteClock = before - start;
		}
		assert(g->cpu.pc == RETURN && g->masterClocks - start == 10596);
		assert(byteClock == 3896);
		assert(g->vram[address] == 0x60);
		assert(g->frameBuffer[105 * GAMATE_WIDTH + 49] == phases[phase].pixel);
		assert(g->frameBuffer[105 * GAMATE_WIDTH + 50] == phases[phase].pixel);
	}
}

static void testSmallObjectPhase(struct Gamate* g) {
	static const unsigned writeClocks[] = { 16596, 16634, 17272, 17310 };
	for (unsigned record = 8; record < 16; record += 7) {
		unsigned remaining = 340 * (15 - record);
		for (unsigned phase = 0; phase < 2; phase++) {
			memset(g->ram + 0x21, 0xFF, 0x80);
			g->ram[0x21 + 8 * record] = 47;
			g->ram[0x22 + 8 * record] = 104;
			g->ram[0x23 + 8 * record] = 0;
			g->ram[6] = 0;
			g->ram[7] = 2;
			g->ram[8] = 0x40;
			g->ram[9] = 2;
			g->ram[0x15] = 0;
			memset(g->ram + 0x200, 0x60, 0x80);
			memset(g->vram, 0, sizeof(g->vram));
			memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
			memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
			g->scrollX = g->scrollY = 0;
			g->displayBlank = g->displayStopped = g->swapPlanes = g->window = false;
			unsigned latch = 16570 + 50 * phase - remaining;
			unsigned events = (latch + 161) / 162;
			g->lcdRowEvent = 316 - events;
			g->lcdClock = 162 * events - latch;
			prepareCall(g, 0xF027, 0xA5, 0x35, 0x68, 0x24);
			uint64_t start = g->masterClocks, actual[4] = { 0 };
			for (unsigned instruction = 0; instruction < 100000 && g->cpu.pc != RETURN;
					instruction++) {
				uint64_t before = g->masterClocks;
				step(g);
				for (unsigned byte = 0; byte < 4; byte++) {
					unsigned address = 2 * ((105 + byte % 2) * 32 + 6) + byte / 2;
					if (g->vram[address] == 0xC0 && !actual[byte])
						actual[byte] = before - start;
				}
			}
			assert(g->cpu.pc == RETURN && g->masterClocks - start == 17662);
			for (unsigned byte = 0; byte < 4; byte++) {
				if (actual[byte] != writeClocks[byte] - remaining)
					fprintf(stderr, "F027 small record=%u byte=%u tick=%llu target=%u\n",
						record, byte, (unsigned long long) actual[byte], writeClocks[byte] - remaining);
				assert(actual[byte] == writeClocks[byte] - remaining);
			}
			assert(g->frameBuffer[105 * GAMATE_WIDTH + 48] == phase);
			assert(g->frameBuffer[106 * GAMATE_WIDTH + 48] == 2);
		}
	}
}

static void testCompositor(struct Gamate* g) {
	g->ram[6] = 0xF9;
	g->ram[7] = 0x62;
	g->ram[8] = 0x7F;
	g->ram[9] = 0x6B;
	g->ram[0x15] = 0;
	memset(g->ram + 0x21, 0xFF, 0x80);
	memset(g->ram + 0x300, 0xA5, 0xC8);
	uint64_t writes = g->diagnostics.vramWrites, lcd = g->diagnostics.lcdWrites;
	uint64_t clocks = g->masterClocks;
	call(g, 0xF027, 0x8C, 0x47, 0x19, 0x64, 100000);
	assert(g->masterClocks - clocks == 6326);
	assert(g->diagnostics.vramWrites == writes && g->diagnostics.lcdWrites == lcd);
	assert(g->cpu.a == 0x8C && g->cpu.x == 0x47 && g->cpu.y == 0x19 && g->cpu.p == 0xA5);
	for (unsigned i = 0; i < 8; i++) assert(g->ram[0x300 + i] == 0xFF);
	assert(g->ram[0x308] == 0xA5);

	static const uint8_t largeObject[8] = { 0x46, 0x70, 0x1E, 0, 0, 0, 0, 0xFF };
	static const uint8_t largeRedraw[8] = { 0, 0, 0xFF, 0, 0, 0x50, 0x58, 0 };
	static const uint8_t smallBoth[8] = { 0x2B, 0x31, 0x05, 0, 0, 0x13, 0x0A, 0 };
	memcpy(g->ram + 0x21, largeObject, 8);
	memcpy(g->ram + 0x29, largeRedraw, 8);
	memcpy(g->ram + 0x21 + 8 * 8, smallBoth, 8);
	uint8_t expected[0x4000];
	for (size_t i = 0; i < sizeof(expected); i++) expected[i] = (uint8_t) (i * 37 + i / 5);
	memcpy(g->vram, expected, sizeof(expected));
	unsigned expectedClocks = 6326;
	for (unsigned c = 0; c < 3; c++)
		for (unsigned r = 0; r < 3; r++) {
			uint8_t selector = vramAt(expected, (largeRedraw[5] >> 3) + c,
				0xE6 + (largeRedraw[6] >> 3) + r);
			expectedClocks += compositorTileClocks(g, selector);
		}
	expectedClocks += 9084;
	modelRedraw(g, expected, largeRedraw, 3);
	for (unsigned c = 0; c < 2; c++)
		for (unsigned r = 0; r < 2; r++)
			expectedClocks += compositorTileClocks(g,
				vramAt(expected, (smallBoth[5] >> 3) + c,
					0xE6 + (smallBoth[6] >> 3) + r));
	expectedClocks += 4270;
	modelRedraw(g, expected, smallBoth, 2);
	for (unsigned selector = largeObject[2]; selector <= (unsigned) largeObject[2] + 3; selector++)
		expectedClocks += compositorTileClocks(g, (uint8_t) selector);
	expectedClocks += 23326 + 1516 * (largeObject[0] & 7);
	expectedClocks += compositorTileClocks(g, smallBoth[2]);
	expectedClocks += 7556 + 540 * (smallBoth[0] & 7);
	modelObject(g, expected, largeObject, true);
	modelObject(g, expected, smallBoth, false);
	writes = g->diagnostics.vramWrites;
	clocks = g->masterClocks;
	call(g, 0xF027, 0x0C, 0x47, 0x19, 0x65, 1000000);
	if (g->masterClocks - clocks != expectedClocks)
		fprintf(stderr, "F027 combined clocks=%llu target=%u residual=%lld\n",
			(unsigned long long) (g->masterClocks - clocks), expectedClocks,
			(long long) (g->masterClocks - clocks) - expectedClocks);
	assert(g->masterClocks - clocks == expectedClocks);
	assert(!memcmp(g->vram, expected, sizeof(expected)));
	assert(g->diagnostics.vramWrites - writes == 144 + 64 + 96 + 32);
	assert(g->cpu.a == 0x0C && g->cpu.x == 0x47 && g->cpu.y == 0x19 && g->cpu.p == 0x25);
	for (unsigned i = 0; i < 8; i++) assert(g->ram[0x300 + i] == 0xFF);
	assert(g->ram[0] == 0xA0 && g->ram[1] == 3 && g->ram[2] == 0x7F && g->ram[3] == 0x6B);
	assert(g->ram[0x18] == 0x85 && g->ram[0x19] == 0x31 && g->ram[0x1A] == 5);
	assert(g->ram[0x1B] == 1 && g->ram[0x1C] == 0 && g->ram[0x1D] == 0);
	assert(g->ram[0x1E] == 2 && g->ram[0x1F] == 0xE7);

	static const struct {
		const uint8_t* record;
		unsigned index;
		bool redraw;
		bool large;
	} isolated[] = {
		{ largeRedraw, 0, true, true },
		{ smallBoth, 8, true, false },
		{ largeObject, 0, false, true },
		{ smallBoth, 8, false, false },
	};
	for (size_t i = 0; i < sizeof(isolated) / sizeof(isolated[0]); i++) {
		unsigned shiftCases = isolated[i].redraw ? 1 : 8;
		for (unsigned shift = 0; shift < shiftCases; shift++) {
			uint8_t record[8];
			memcpy(record, isolated[i].record, sizeof(record));
			if (!isolated[i].redraw) record[0] = (uint8_t) ((record[0] & 0xF8) | shift);
			memset(g->ram + 0x21, 0xFF, 0x80);
			memcpy(g->ram + 0x21 + 8 * isolated[i].index, record, sizeof(record));
			g->ram[0x21 + 8 * isolated[i].index + (isolated[i].redraw ? 2 : 7)] = 0xFF;
			for (size_t j = 0; j < sizeof(expected); j++)
				expected[j] = (uint8_t) (j * 37 + j / 5);
			memcpy(g->vram, expected, sizeof(expected));
			unsigned target = 6326;
			if (isolated[i].redraw) {
				unsigned q = isolated[i].large ? 3 : 2;
				for (unsigned c = 0; c < q; c++)
					for (unsigned r = 0; r < q; r++) {
						uint8_t selector = vramAt(expected, (record[5] >> 3) + c,
							0xE6 + (record[6] >> 3) + r);
						target += compositorTileClocks(g, selector);
					}
				target += isolated[i].large ? 9084 : 4270;
			} else if (isolated[i].large) {
				for (unsigned selector = record[2]; selector <= (unsigned) record[2] + 3;
						selector++)
					target += compositorTileClocks(g, (uint8_t) selector);
				target += 23326 + 1516 * shift;
			} else {
				target += compositorTileClocks(g, record[2]);
				target += 7556 + 540 * shift;
			}
			clocks = g->masterClocks;
			call(g, 0xF027, 0, 0, 0, 0x24, 1000000);
			if (g->masterClocks - clocks != target)
				fprintf(stderr, "F027 isolated=%zu shift=%u clocks=%llu target=%u residual=%lld\n",
					i, shift, (unsigned long long) (g->masterClocks - clocks), target,
					(long long) (g->masterClocks - clocks) - target);
			assert(g->masterClocks - clocks == target);
		}
	}

	for (unsigned selector = 0; selector < 0xFF; selector++) {
		uint8_t record[8];
		memcpy(record, smallBoth, sizeof(record));
		record[0] &= 0xF8;
		record[2] = (uint8_t) selector;
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21 + 8 * 8, record, sizeof(record));
		g->ram[0x21 + 8 * 8 + 7] = 0xFF;
		for (size_t j = 0; j < sizeof(expected); j++) expected[j] = (uint8_t) (j * 37 + j / 5);
		memcpy(g->vram, expected, sizeof(expected));
		modelObject(g, expected, record, false);
		unsigned target = 6326 + 7556 + compositorTileClocks(g, (uint8_t) selector);
		clocks = g->masterClocks;
		call(g, 0xF027, 0, 0, 0, 0x24, 1000000);
		if (g->masterClocks - clocks != target)
			fprintf(stderr, "F027 selector=%02X clocks=%llu target=%u residual=%lld\n",
				selector, (unsigned long long) (g->masterClocks - clocks), target,
				(long long) (g->masterClocks - clocks) - target);
		assert(g->masterClocks - clocks == target);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
	}

	static const uint8_t objectSelectors[] = {
		0, 0x1F, 0x20, 0x3F, 0x40, 0x5F, 0x60, 0x7D, 0x7E, 0x7F,
		0x80, 0x9F, 0xA0, 0xBF, 0xC0, 0xDF, 0xE0, 0xFD, 0xFE,
	};
	static const uint8_t sourceLows[] = { 0, 1, 0x7F, 0xF8, 0xFF };
	for (unsigned large = 0; large < 2; large++) {
		for (size_t i = 0; i < sizeof(objectSelectors); i++) {
			for (unsigned shift = 0; shift < 8; shift++) {
				g->ram[6] = sourceLows[(i + shift) % 5];
				g->ram[8] = sourceLows[(2 * i + shift) % 5];
				uint8_t record[8] = {
					(uint8_t) ((i & 1 ? 0xF8 : 0x40) | shift), 0xF9,
					objectSelectors[i], 0, 0, 0, 0, 0xFF
				};
				memset(g->ram + 0x21, 0xFF, 0x80);
				memcpy(g->ram + 0x21 + 8 * (large ? 0 : 8), record, sizeof(record));
				for (size_t j = 0; j < sizeof(expected); j++)
					expected[j] = (uint8_t) (j * 37 + j / 5);
				memcpy(g->vram, expected, sizeof(expected));
				modelObject(g, expected, record, large != 0);
				unsigned target = 6326 + (large ? 23326 + 1516 * shift :
					7556 + 540 * shift);
				for (unsigned tile = 0; tile < (large ? 4u : 1u); tile++)
					target += compositorTileClocks(g, (uint8_t) (record[2] + tile));
				clocks = g->masterClocks;
				call(g, 0xF027, 0, 0, 0, 0x24, 1000000);
				if (g->masterClocks - clocks != target)
					fprintf(stderr, "F027 object size=%u selector=%02X shift=%u residual=%lld\n",
						large ? 16 : 8, record[2], shift,
						(long long) (g->masterClocks - clocks) - target);
				assert(g->masterClocks - clocks == target);
				assert(!memcmp(g->vram, expected, sizeof(expected)));
			}
		}
	}

	for (unsigned selector = 0; selector < 256; selector++) {
		uint8_t record[8];
		memcpy(record, smallBoth, sizeof(record));
		record[2] = 0xFF;
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21 + 8 * 8, record, sizeof(record));
		for (size_t j = 0; j < sizeof(expected); j++) expected[j] = (uint8_t) (j * 37 + j / 5);
		for (unsigned column = 0; column < 2; column++)
			for (unsigned row = 0; row < 2; row++)
				putExpected(expected, (record[5] >> 3) + column,
					0xE6 + (record[6] >> 3) + row, (uint8_t) selector);
		memcpy(g->vram, expected, sizeof(expected));
		modelRedraw(g, expected, record, 2);
		unsigned target = 6326 + 4270 + 4 * compositorTileClocks(g, (uint8_t) selector);
		clocks = g->masterClocks;
		call(g, 0xF027, 0, 0, 0, 0x24, 1000000);
		if (g->masterClocks - clocks != target)
			fprintf(stderr, "F027 redraw-selector=%02X clocks=%llu target=%u residual=%lld\n",
				selector, (unsigned long long) (g->masterClocks - clocks), target,
				(long long) (g->masterClocks - clocks) - target);
		assert(g->masterClocks - clocks == target);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
	}

	for (unsigned seed = 0; seed < 272; seed++) {
		uint8_t record[8];
		memcpy(record, largeRedraw, sizeof(record));
		record[5] = seed & 1 ? 0xF8 : 0x50;
		record[6] = seed & 2 ? 0xF8 : 0x58;
		g->ram[6] = sourceLows[seed % 5];
		g->ram[8] = sourceLows[(seed / 5) % 5];
		memset(g->ram + 0x21, 0xFF, 0x80);
		memcpy(g->ram + 0x21 + 8 * (seed & 1 ? 7 : 0), record, sizeof(record));
		for (size_t j = 0; j < sizeof(expected); j++) expected[j] = (uint8_t) (j * 37 + j / 5);
		unsigned target = 6326 + 9084;
		for (unsigned column = 0; column < 3; column++) {
			for (unsigned row = 0; row < 3; row++) {
				uint8_t selector = seed < 256 ? (uint8_t) seed :
					(uint8_t) (seed * 31 + column * 41 + row * 67);
				putExpected(expected, (record[5] >> 3) + column,
					0xE6 + (record[6] >> 3) + row, selector);
				target += compositorTileClocks(g, selector);
			}
		}
		memcpy(g->vram, expected, sizeof(expected));
		modelRedraw(g, expected, record, 3);
		clocks = g->masterClocks;
		call(g, 0xF027, 0, 0, 0, 0x24, 1000000);
		if (g->masterClocks - clocks != target)
			fprintf(stderr, "F027 large-redraw seed=%u clocks=%llu target=%u residual=%lld\n",
				seed, (unsigned long long) (g->masterClocks - clocks), target,
				(long long) (g->masterClocks - clocks) - target);
		assert(g->masterClocks - clocks == target);
		assert(!memcmp(g->vram, expected, sizeof(expected)));
	}
}

int main(int argc, char** argv) {
	assert(argc == 2);
	FILE* image = fopen(argv[1], "rb");
	if (!image) {
		fprintf(stderr, "could not open experimental firmware\n");
		return 1;
	}
	uint8_t bios[GAMATE_BIOS_SIZE], rom[0x4000];
	assert(fread(bios, 1, sizeof(bios), image) == sizeof(bios));
	assert(fgetc(image) == EOF && !ferror(image));
	assert(!fclose(image));
	makeCartridge(rom, sizeof(rom));
	struct Gamate g;
	gamateInit(&g);
	assert(gamateLoad(&g, rom, sizeof(rom), bios, sizeof(bios)));
	testStartupPresentation(&g);
	testBoot(&g);
	testTileStreamIrqCallbacks(&g);
	testTileStreamIrqPhase(&g);
	testIrq(&g);
	testIrqWaitRollover(&g);
	testNmi(&g);
	testIrqWaits(&g);
	testRecords(&g);
	testClear(&g);
	testStartupArtService(&g);
	testGlyphs(&g);
	testGlyphRowLatch(&g);
	testTileStream(&g);
	testTileStreamWritePhase(&g);
	testRectangle(&g);
	testRectangleTimingAndIrq(&g);
	testBitmapCopy(&g);
	testBitmapWritePhase(&g);
	testBitmapIrqPhase(&g);
	testFixedRectangle(&g);
	testFixedRectangleIrqPhase(&g);
	testRandom(&g);
	testDigits(&g);
	testPairStream(&g);
	testPairStreamIrqPhase(&g);
	testPairStreamWritePhase(&g);
	testRowRuns(&g);
	testRowLiterals(&g);
	testRowLiteralCrossings(&g);
	testRowLiteralIrq(&g);
	testCompositor(&g);
	testLargeRedrawIrqPhase(&g);
	testLargeRedrawWritePhase(&g);
	testObjectBackgroundPhase(&g);
	testLargeObjectSelectorTiming(&g);
	testObjectIrqPhase(&g);
	testObjectCompositePhase(&g);
	testSmallRedrawPhase(&g);
	testSmallObjectPhase(&g);
	gamateFree(&g);
	puts("experimental firmware synthetic tests passed");
	return 0;
}
