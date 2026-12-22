/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "gamate.h"

#include <stdlib.h>
#include <string.h>

#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#endif

// The LCD receives 72,900 clocks per frame from the 4.433 MHz master oscillator.
enum { STATE_MAGIC = 0x54414D47, STATE_VERSION = 5 };

static bool is4In1Rom(const uint8_t* rom, size_t romSize) {
	static const uint8_t copyright[] = "COPYRIGHT BIT CORPORATION";
	enum { COMPONENT_SIZE = 0x8000, HEADER_OFFSET = 5, CHECKSUM_START = 0x1000 };

	if (romSize != COMPONENT_SIZE * 4) return false;
	for (size_t component = 0; component < romSize; component += COMPONENT_SIZE) {
		if (memcmp(rom + component + HEADER_OFFSET, copyright, sizeof(copyright) - 1)) return false;
	}
	for (size_t component = 0; component < romSize; component += COMPONENT_SIZE) {
		uint16_t stored = rom[component] | (uint16_t) rom[component + 1] << 8;
		uint16_t checksum = 0;
		for (size_t offset = CHECKSUM_START; offset < COMPONENT_SIZE / 4; offset++) {
			checksum += rom[component + offset];
		}
		if (checksum != stored) return false;
	}
	return true;
}

struct GamateState {
	uint32_t magic, version, size, romSize;
	uint8_t ram[0x400];
	uint8_t vram[0x4000];
	uint16_t vramAddress;
	uint8_t scrollX, scrollY, bank, firstBank, mapper;
	uint8_t flags;
	uint8_t protectionFlags, protectionPosition, protectionByte, protectionSequence;
	uint8_t buttons, openBus;
	uint8_t uartTx, uartRx, uartTxBits, uartRxBits, uartTxLine;
	uint64_t masterClocks;
	uint32_t frameClocks, irqClocks;
	uint8_t ayAddress, ayRegisters[16];
	struct GamateAy ay;
	uint64_t samplePhase;
	struct GamateCpu cpu;
	uint8_t lcdAccum[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t frameBuffer[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t lcdClock, lcdRowEvent;
};

static uint32_t tonePeriodFromRegisters(const struct Gamate* g, unsigned channel) {
	uint32_t period = g->ayRegisters[channel * 2] |
		(uint32_t) g->ayRegisters[channel * 2 + 1] << 8;
	return (period ? period : 1) * 32;
}

static void updateAyPeriods(struct Gamate* g) {
	for (unsigned channel = 0; channel < 3; channel++) {
		g->ayTonePeriod[channel] = tonePeriodFromRegisters(g, channel);
	}
	g->ayNoisePeriod = (g->ayRegisters[6] ? g->ayRegisters[6] : 1) * 64;
	uint32_t envelope = g->ayRegisters[11] | (uint32_t) g->ayRegisters[12] << 8;
	// Sixteen envelope levels span 256 AY clocks per period; the AY clock is master / 4.
	g->ayEnvelopePeriod = (envelope ? envelope : 1) * 64;
}

void gamateInit(struct Gamate* g) {
	memset(g, 0, sizeof(*g));
	g->sampleRate = 48000;
}

bool gamateLoad(struct Gamate* g, const uint8_t* rom, size_t romSize,
		const uint8_t* bios, size_t biosSize) {
	if (!rom || !romSize || romSize > GAMATE_MAX_ROM_SIZE || !bios || biosSize != GAMATE_BIOS_SIZE) {
		return false;
	}
	uint8_t* copy = malloc(romSize);
	if (!copy) {
		return false;
	}
	memcpy(copy, rom, romSize);
	free(g->rom);
	g->rom = copy;
	g->romSize = romSize;
	memcpy(g->bios, bios, GAMATE_BIOS_SIZE);
	// Four independently valid 32 KiB component headers identify the observed 4-in-1 layout.
	// Other large cartridges retain the common banked mapper.
	g->mapper = is4In1Rom(rom, romSize) ? GAMATE_MAPPER_4IN1 :
		romSize >= 0x10000 ? GAMATE_MAPPER_BANKED : GAMATE_MAPPER_PLAIN;
	gamateReset(g);
	return true;
}

void gamateSetMapper(struct Gamate* g, enum GamateMapper mapper) {
	if (mapper >= GAMATE_MAPPER_PLAIN && mapper <= GAMATE_MAPPER_4IN1) {
		g->mapper = mapper;
		g->bank = g->firstBank = 0;
	}
}

void gamateFree(struct Gamate* g) {
	free(g->rom);
	g->rom = NULL;
	g->romSize = 0;
}

void gamateReset(struct Gamate* g) {
#ifdef GAMATE_ACCESS_DIAGNOSTICS
	uint8_t watchpointRead[0x10000 / 8];
	uint8_t watchpointWrite[0x10000 / 8];
	uint8_t watchpointAccess[0x10000 / 8];
	GamateWatchpointCallback watchpointCallback = g->diagnostics.watchpointCallback;
	void* watchpointContext = g->diagnostics.watchpointContext;
	memcpy(watchpointRead, g->diagnostics.watchpointRead, sizeof(watchpointRead));
	memcpy(watchpointWrite, g->diagnostics.watchpointWrite, sizeof(watchpointWrite));
	memcpy(watchpointAccess, g->diagnostics.watchpointAccess, sizeof(watchpointAccess));
#endif
	memset(g->ram, 0xFF, sizeof(g->ram));
	memset(g->vram, 0, sizeof(g->vram));
	g->vramAddress = 0;
	g->scrollX = 0;
	g->scrollY = 10;
	g->bank = 0;
	g->firstBank = 0;
	g->vramPlane = false;
	g->incrementRow = false;
	g->window = false;
	g->swapPlanes = false;
	g->displayBlank = false;
	g->displayStopped = false;
	g->protectionPassed = false;
	g->protectionFailed = false;
	g->protectionReply = false;
	g->protectionPosition = 0;
	g->protectionByte = 0;
	g->protectionSequence = 0;
	g->masterClocks = 0;
	g->frameClocks = 0;
	g->irqClocks = 0;
	g->frameDone = false;
	g->irq = g->nmi = false;
	g->buttons = 0xFF; // all controls are active low
	g->openBus = 0xFF;
	g->uartTx = g->uartRx = g->uartTxBits = g->uartRxBits = 0;
	g->uartTxLine = false;
	g->ayAddress = 0;
	memset(g->ayRegisters, 0, sizeof(g->ayRegisters));
	updateAyPeriods(g);
	memset(&g->ay, 0, sizeof(g->ay));
	g->ay.noiseLfsr = 0x1FFFF;
	g->ay.noiseLevel = true;
	g->ay.envelopeStep = 15;
	g->samplePhase = 0;
	g->audioCount = 0;
	g->lcdClock = g->lcdRowEvent = 0;
	memset(g->lcdAccum, 0, sizeof(g->lcdAccum));
	memset(g->frameBuffer, 0, sizeof(g->frameBuffer));
	memset(&g->diagnostics, 0, sizeof(g->diagnostics));
#ifdef GAMATE_ACCESS_DIAGNOSTICS
	memcpy(g->diagnostics.watchpointRead, watchpointRead, sizeof(watchpointRead));
	memcpy(g->diagnostics.watchpointWrite, watchpointWrite, sizeof(watchpointWrite));
	memcpy(g->diagnostics.watchpointAccess, watchpointAccess, sizeof(watchpointAccess));
	g->diagnostics.watchpointCallback = watchpointCallback;
	g->diagnostics.watchpointContext = watchpointContext;
#endif
	g->debug.mode = GAMATE_DEBUG_MODE_NONE;
	g->debug.runToAddress = g->debug.stepAddress = 0;
	g->debug.stepStackPointer = 0;
	g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
	gamateCpuReset(g);
}

static size_t romOffset(const struct Gamate* g, uint16_t address) {
	size_t offset = address - 0x6000;
	if (g->mapper == GAMATE_MAPPER_4IN1 && offset < 0x4000) {
		offset = (size_t) g->firstBank * 0x4000 + offset;
	} else if (g->mapper != GAMATE_MAPPER_PLAIN && offset >= 0x4000) {
		offset = (size_t) g->bank * 0x4000 + (offset & 0x3FFF);
	}
	if (!g->romSize) return 0;
	return offset < g->romSize ? offset : offset % g->romSize;
}

static void incrementVram(struct Gamate* g) {
	g->vramAddress = (g->vramAddress + (g->incrementRow ? 0x20 : 1)) & 0x1FFF;
}

#ifdef GAMATE_ACCESS_DIAGNOSTICS
static bool setDiagnosticBit(uint8_t* bits, size_t offset) {
	uint8_t mask = (uint8_t) 1 << (offset & 7);
	uint8_t* byte = &bits[offset >> 3];
	bool newlySet = !(*byte & mask);
	*byte |= mask;
	return newlySet;
}

void gamateResetVramDiagnostics(struct Gamate* g) {
	g->diagnostics.vramCoverageEnabled = true;
	g->diagnostics.vramTrackedWrites = 0;
	g->diagnostics.vramReads = 0;
	g->diagnostics.vramReadBeforeWrite = 0;
	g->diagnostics.vramDisplayReads = 0;
	g->diagnostics.vramDisplayReadBeforeWrite = 0;
	g->diagnostics.vramUniqueWritten = 0;
	g->diagnostics.vramUniqueReadBeforeWrite = 0;
	g->diagnostics.vramUniqueDisplayReadBeforeWrite = 0;
	memset(g->diagnostics.vramWritten, 0, sizeof(g->diagnostics.vramWritten));
	memset(g->diagnostics.vramReadBeforeWriteMap, 0,
		sizeof(g->diagnostics.vramReadBeforeWriteMap));
	memset(g->diagnostics.vramDisplayReadBeforeWriteMap, 0,
		sizeof(g->diagnostics.vramDisplayReadBeforeWriteMap));
}

static void markVramRead(struct Gamate* g, uint16_t offset, bool display) {
	if (!g->diagnostics.vramCoverageEnabled) return;
	if (display) g->diagnostics.vramDisplayReads++;
	else g->diagnostics.vramReads++;
	if (g->diagnostics.vramWritten[offset >> 3] & ((uint8_t) 1 << (offset & 7))) return;
	if (display) {
		g->diagnostics.vramDisplayReadBeforeWrite++;
		g->diagnostics.vramUniqueDisplayReadBeforeWrite += setDiagnosticBit(
			g->diagnostics.vramDisplayReadBeforeWriteMap, offset);
	} else {
		g->diagnostics.vramReadBeforeWrite++;
		g->diagnostics.vramUniqueReadBeforeWrite += setDiagnosticBit(
			g->diagnostics.vramReadBeforeWriteMap, offset);
	}
}

static void markVramWrite(struct Gamate* g, uint16_t offset) {
	if (!g->diagnostics.vramCoverageEnabled) return;
	g->diagnostics.vramTrackedWrites++;
	g->diagnostics.vramUniqueWritten += setDiagnosticBit(g->diagnostics.vramWritten, offset);
}

void gamateResetRamDiagnostics(struct Gamate* g) {
	g->diagnostics.ramCoverageEnabled = true;
	g->diagnostics.ramUniqueWritten = 0;
	memset(g->diagnostics.ramTrackedWrites, 0, sizeof(g->diagnostics.ramTrackedWrites));
	memset(g->diagnostics.ramReads, 0, sizeof(g->diagnostics.ramReads));
	memset(g->diagnostics.ramReadBeforeWrite, 0, sizeof(g->diagnostics.ramReadBeforeWrite));
	memset(g->diagnostics.ramUniqueReadBeforeWrite, 0,
		sizeof(g->diagnostics.ramUniqueReadBeforeWrite));
	memset(g->diagnostics.ramWritten, 0, sizeof(g->diagnostics.ramWritten));
	memset(g->diagnostics.ramReadBeforeWriteMap, 0,
		sizeof(g->diagnostics.ramReadBeforeWriteMap));
}

void gamateResetRomDiagnostics(struct Gamate* g) {
	g->diagnostics.romCoverageEnabled = true;
	g->diagnostics.romTrackedReads = 0;
	g->diagnostics.romUniqueRead = 0;
	memset(g->diagnostics.romRead, 0, sizeof(g->diagnostics.romRead));
}

static void markRomRead(struct Gamate* g, uint16_t address, size_t offset) {
	if (!g->diagnostics.romCoverageEnabled || g->diagnostics.diagnosticInstructionPc < 0xE000) return;
	g->diagnostics.romTrackedReads++;
	g->diagnostics.romUniqueRead += setDiagnosticBit(g->diagnostics.romRead, offset);
	if (g->diagnostics.romReadCallback) {
		g->diagnostics.romReadCallback(g->diagnostics.romReadContext, g, address, offset);
	}
}

void gamateSetRomDiagnosticWatch(struct Gamate* g,
		GamateRomReadCallback callback, void* context) {
	g->diagnostics.romReadCallback = callback;
	g->diagnostics.romReadContext = context;
}

void gamateSetLcdDiagnosticWatch(struct Gamate* g,
		GamateLcdWriteCallback callback, void* context) {
	g->diagnostics.lcdWriteCallback = callback;
	g->diagnostics.lcdWriteContext = context;
}

void gamateSetWatchpoint(struct Gamate* g, uint16_t address,
		enum GamateWatchpointMode mode, GamateWatchpointCallback callback, void* context) {
	size_t offset = (size_t) address;
	uint8_t mask = (uint8_t) 1 << (offset & 7);
	uint8_t* map = mode == GAMATE_WATCHPOINT_READ ? g->diagnostics.watchpointRead :
		mode == GAMATE_WATCHPOINT_WRITE ? g->diagnostics.watchpointWrite :
		g->diagnostics.watchpointAccess;
	if (callback) {
		map[offset >> 3] |= mask;
		g->diagnostics.watchpointCallback = callback;
		g->diagnostics.watchpointContext = context;
	} else {
		map[offset >> 3] &= (uint8_t) ~mask;
	}
}

void gamateClearWatchpoint(struct Gamate* g, uint16_t address,
		enum GamateWatchpointMode mode) {
	gamateSetWatchpoint(g, address, mode, NULL, NULL);
}

void gamateClearWatchpoints(struct Gamate* g) {
	memset(g->diagnostics.watchpointRead, 0, sizeof(g->diagnostics.watchpointRead));
	memset(g->diagnostics.watchpointWrite, 0, sizeof(g->diagnostics.watchpointWrite));
	memset(g->diagnostics.watchpointAccess, 0, sizeof(g->diagnostics.watchpointAccess));
	g->diagnostics.watchpointCallback = NULL;
	g->diagnostics.watchpointContext = NULL;
}

bool gamateWatchpointEnabled(const struct Gamate* g, uint16_t address,
		enum GamateWatchpointMode mode) {
	size_t offset = (size_t) address;
	uint8_t mask = (uint8_t) 1 << (offset & 7);
	const uint8_t* map = mode == GAMATE_WATCHPOINT_READ ? g->diagnostics.watchpointRead :
		mode == GAMATE_WATCHPOINT_WRITE ? g->diagnostics.watchpointWrite :
		g->diagnostics.watchpointAccess;
	return (map[offset >> 3] & mask) != 0;
}

static void markWatchpointAccess(struct Gamate* g, uint16_t address, bool write,
		uint8_t previous, uint8_t value) {
	size_t offset = (size_t) address;
	uint8_t mask = (uint8_t) 1 << (offset & 7);
	const uint8_t* modeMap = write ?
		g->diagnostics.watchpointWrite : g->diagnostics.watchpointRead;
	if (!g->diagnostics.watchpointCallback ||
			(!((modeMap[offset >> 3] & mask) ||
			(g->diagnostics.watchpointAccess[offset >> 3] & mask)))) {
		return;
	}
	g->diagnostics.watchpointCallback(g->diagnostics.watchpointContext, g, write,
		g->diagnostics.watchpointDummyAccess, address, previous, value);
}

void gamateSetRamDiagnosticWatch(struct Gamate* g, uint16_t address,
		GamateRamAccessCallback callback, void* context) {
	g->diagnostics.ramWatchAddress = address & 0x3FF;
	g->diagnostics.ramWatchEnabled = callback != NULL;
	g->diagnostics.ramAccessCallback = callback;
	g->diagnostics.ramAccessContext = context;
}

static unsigned ramDiagnosticOwner(const struct Gamate* g) {
	uint16_t pc = g->diagnostics.diagnosticInstructionPc;
	return pc >= 0x6000 && pc < 0xE000 ? 0 : pc >= 0xE000 ? 1 : 2;
}

static void markRamRead(struct Gamate* g, uint16_t offset) {
	if (!g->diagnostics.ramCoverageEnabled) return;
	unsigned owner = ramDiagnosticOwner(g);
	g->diagnostics.ramReads[owner]++;
	if (g->diagnostics.ramWritten[offset >> 3] & ((uint8_t) 1 << (offset & 7))) return;
	g->diagnostics.ramReadBeforeWrite[owner]++;
	g->diagnostics.ramUniqueReadBeforeWrite[owner] += setDiagnosticBit(
		g->diagnostics.ramReadBeforeWriteMap[owner], offset);
}

static void markRamWrite(struct Gamate* g, uint16_t offset) {
	if (!g->diagnostics.ramCoverageEnabled) return;
	unsigned owner = ramDiagnosticOwner(g);
	g->diagnostics.ramTrackedWrites[owner]++;
	g->diagnostics.ramUniqueWritten += setDiagnosticBit(g->diagnostics.ramWritten, offset);
}
#endif

static void protectionWrite(struct Gamate* g, bool bit) {
	static const uint8_t key[] = "BIT CORPORATION";
	if (g->protectionPosition < 8) {
		g->protectionByte |= bit << (7 - g->protectionPosition++);
		return;
	}
	if (!g->protectionFailed && g->protectionSequence < sizeof(key) - 1 &&
			g->protectionByte != key[g->protectionSequence]) {
		g->protectionFailed = true;
	}
	g->protectionPosition = 0;
	g->protectionByte = 0;
	if (++g->protectionSequence == sizeof(key) - 1 && !g->protectionFailed) {
		g->protectionByte = 0x47;
		g->protectionReply = true;
	}
}

static uint8_t protectionRead(struct Gamate* g) {
	if (!g->protectionReply) {
		return 0;
	}
	uint8_t bit = (g->protectionByte >> (7 - g->protectionPosition++)) & 1;
	if (g->protectionPosition == 8) {
		g->protectionPassed = true;
		g->protectionPosition = 0;
		g->protectionByte = 0;
	}
	return bit;
}

static uint8_t readValue(const struct Gamate* g, uint16_t address) {
	if (address < 0x2000) return g->ram[address & 0x3FF];
	if (address >= 0x6000) {
		if (address >= 0xE000) return g->bios[address & 0x0FFF];
		if (g->protectionPassed && g->rom) return g->rom[romOffset(g, address)];
		// The next protection read returns this bit; observing it must not advance the stream.
		return g->protectionReply ? ((g->protectionByte >> (7 - g->protectionPosition)) & 1) << 1 : 0;
	}
	if ((address & 0xFC00) == 0x4000) return address >> 8;
	if ((address & 0xFC00) == 0x4400) return g->buttons;
	if ((address & 0xFC00) == 0x4800) return g->uartRx;
	if ((address & 0xFC00) == 0x4C00) return address >> 8;
	if ((address & 0xFC00) == 0x5000 && (address & 7) == 6) {
		return g->vram[(g->vramAddress << 1) | g->vramPlane];
	}
	if ((address & 0xFF00) == 0x5A00) return (address >> 8) | 3;
	return address >= 0x5400 && address < 0x5800 ? 0xFF : address >> 8;
}

static void uartClock(struct Gamate* g) {
	g->diagnostics.uartClocks++;
	if (g->linkBitCallback) g->linkBitCallback(g->linkBitContext, g->uartTxLine);
	if (g->uartTxBits < 8) {
		g->uartTx <<= 1;
		g->uartTxBits++;
	}
	g->uartTxLine = g->uartTxBits < 8 && (g->uartTx & 0x80);
}

void gamateSetLink(struct Gamate* g, GamateLinkBitCallback callback, void* context) {
	g->linkBitCallback = callback;
	g->linkBitContext = context;
}

void gamateUartReceiveBit(struct Gamate* g, bool bit) {
	g->diagnostics.uartReceivedBits++;
	g->uartRx = (uint8_t) (g->uartRx << 1 | bit);
	if (++g->uartRxBits == 8) {
		g->uartRxBits = 0;
		g->nmi = true;
	}
}

uint8_t gamateRead(struct Gamate* g, uint16_t address) {
	uint8_t value;
	if (address < 0x2000) {
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		uint16_t offset = address & 0x3FF;
		markRamRead(g, offset);
		if (g->diagnostics.ramWatchEnabled && offset == g->diagnostics.ramWatchAddress) {
			uint8_t value = g->ram[offset];
			g->diagnostics.ramAccessCallback(g->diagnostics.ramAccessContext,
				g, false, offset, value, value);
		}
#endif
		value = readValue(g, address);
		goto done;
	}
	if (address >= 0xE000) {
		value = readValue(g, address);
		goto done;
	}
	if (address >= 0x6000) {
		if (g->protectionPassed && g->rom) {
			size_t offset = romOffset(g, address);
#ifdef GAMATE_ACCESS_DIAGNOSTICS
			markRomRead(g, address, offset);
#endif
			value = g->rom[offset];
		} else {
			value = protectionRead(g) << 1;
		}
		goto done;
	}
	if ((address & 0xFC00) == 0x4000) {
		value = readValue(g, address);
		goto done;
	}
	if ((address & 0xFC00) == 0x4400) {
		g->diagnostics.controllerReads++;
		value = readValue(g, address);
		g->diagnostics.pressedControllerReads += value != 0xFF;
		goto done;
	}
	if ((address & 0xFC00) == 0x4800) {
		value = readValue(g, address);
		goto done;
	}
	if ((address & 0xFC00) == 0x4C00) {
		uartClock(g);
		value = readValue(g, address);
		goto done;
	}
	if ((address & 0xFC00) == 0x5000 && (address & 7) == 6) {
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		uint16_t offset = (g->vramAddress << 1) | g->vramPlane;
		markVramRead(g, offset, false);
#endif
		value = readValue(g, address);
		incrementVram(g);
		goto done;
	}
	value = readValue(g, address);
done:
#ifdef GAMATE_ACCESS_DIAGNOSTICS
	markWatchpointAccess(g, address, false, value, value);
#endif
	g->openBus = value;
	return value;
}

void gamateWrite(struct Gamate* g, uint16_t address, uint8_t value) {
#ifdef GAMATE_ACCESS_DIAGNOSTICS
	uint8_t watchpointPrevious = gamatePeek(g, address);
#endif
	if (address < 0x2000) {
		uint16_t offset = address & 0x3FF;
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		uint8_t previous = g->ram[offset];
#endif
		g->ram[offset] = value;
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markRamWrite(g, offset);
		if (g->diagnostics.ramWatchEnabled && offset == g->diagnostics.ramWatchAddress) {
			g->diagnostics.ramAccessCallback(g->diagnostics.ramAccessContext,
				g, true, offset, previous, value);
		}
		markWatchpointAccess(g, address, true, previous, value);
#endif
		return;
	}
	if ((address & 0xFC00) == 0x5000) {
		g->diagnostics.lcdWrites++;
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		if (g->diagnostics.lcdWriteCallback) {
			g->diagnostics.lcdWriteCallback(g->diagnostics.lcdWriteContext, g,
				(uint8_t) (address & 7), value);
		}
#endif
		switch (address & 7) {
		case 1:
			g->displayBlank = value & 0x80;
			g->incrementRow = value & 0x40;
			g->window = value & 0x20;
			g->swapPlanes = value & 0x10;
			g->displayStopped = value & 0x01;
			break;
		case 2: g->scrollX = value; break;
		case 3: g->scrollY = value; break;
		case 4:
			g->vramPlane = value & 0x80;
			g->vramAddress = (g->vramAddress & 0x3FE0) | (value & 0x1F);
			break;
		case 5: g->vramAddress = (g->vramAddress & 0x001F) | ((uint16_t) value << 5); break;
		case 7: {
			uint16_t offset = (g->vramAddress << 1) | g->vramPlane;
			g->vram[offset] = value;
#ifdef GAMATE_ACCESS_DIAGNOSTICS
			markVramWrite(g, offset);
#endif
			g->diagnostics.vramWrites++;
			incrementVram(g);
			break;
		}
		default: break;
		}
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
		return;
	}
	if ((address & 0xFC00) == 0x4000) {
		static const uint8_t masks[16] = {
			0xFF, 0x0F, 0xFF, 0x0F, 0xFF, 0x0F, 0x1F, 0x3F,
			0x1F, 0x1F, 0x1F, 0xFF, 0xFF, 0x0F, 0xFF, 0xFF,
		};
		g->ayAddress = address & 0x0F;
		g->diagnostics.ayWrites++;
		g->diagnostics.ayRegisterWrites[g->ayAddress]++;
		g->ayRegisters[g->ayAddress] = value & masks[g->ayAddress];
		if (g->ayAddress <= 5) {
			g->ayTonePeriod[g->ayAddress >> 1] = tonePeriodFromRegisters(g, g->ayAddress >> 1);
		} else if (g->ayAddress == 6) {
			g->ayNoisePeriod = (g->ayRegisters[6] ? g->ayRegisters[6] : 1) * 64;
		} else if (g->ayAddress == 11 || g->ayAddress == 12) {
			uint32_t envelope = g->ayRegisters[11] | (uint32_t) g->ayRegisters[12] << 8;
			g->ayEnvelopePeriod = (envelope ? envelope : 1) * 64;
		}
		if (g->ayAddress == 13) {
			uint8_t shape = value & 0x0F;
			g->ay.envelopeAttack = shape & 4 ? 15 : 0;
			if (!(shape & 8)) {
				g->ay.envelopeHold = true;
				g->ay.envelopeAlternate = g->ay.envelopeAttack != 0;
			} else {
				g->ay.envelopeHold = shape & 1;
				g->ay.envelopeAlternate = shape & 2;
			}
			g->ay.envelopeHolding = false;
			g->ay.envelopeStep = 15;
			g->ay.envelopeCounter = 0;
		}
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
		return;
	}
	if ((address & 0xFC00) == 0x4400) {
		g->uartTx = value;
		g->uartTxBits = 0;
		g->uartTxLine = value & 0x80;
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
		return;
	}
	if ((address & 0xFC00) == 0x4C00) {
		uartClock(g);
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
		return;
	}
	if (address >= 0x6000 && address < 0xE000 && !g->protectionPassed) {
		protectionWrite(g, (value & 4) != 0);
#ifdef GAMATE_ACCESS_DIAGNOSTICS
		markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
		return;
	}
	if (g->mapper == GAMATE_MAPPER_4IN1 && address == 0x8000) {
		if (g->firstBank != value) g->diagnostics.bankWrites++;
		g->firstBank = value;
	} else if (g->mapper != GAMATE_MAPPER_PLAIN && address == 0xC000) {
		if (g->bank != value) g->diagnostics.bankWrites++;
		g->bank = value;
	}
#ifdef GAMATE_ACCESS_DIAGNOSTICS
	markWatchpointAccess(g, address, true, watchpointPrevious, value);
#endif
}

uint8_t gamatePeek(const struct Gamate* g, uint16_t address) {
	return readValue(g, address);
}

bool gamatePoke(struct Gamate* g, uint16_t address, uint8_t value) {
	if (address < 0x2000) {
		g->ram[address & 0x3FF] = value;
		return true;
	}
	if (address >= 0xE000) {
		g->bios[address & 0x0FFF] = value;
		return true;
	}
	if (address >= 0x6000 && g->rom) {
		g->rom[romOffset(g, address)] = value;
		return true;
	}
	return false;
}

size_t gamateRomOffset(const struct Gamate* g, uint16_t address) {
	return address >= 0x6000 && address < 0xE000 ? romOffset(g, address) : SIZE_MAX;
}

static int channelLevel(const struct Gamate* g, int channel) {
	static const uint8_t levels[16] = { 0, 1, 2, 3, 5, 7, 11, 15, 22, 31, 45, 63, 90, 127, 180, 255 };
	bool toneDisabled = g->ayRegisters[7] & (1 << channel);
	bool noise = (g->ayRegisters[7] & (8 << channel)) || g->ay.noiseLevel;
	if (!noise) return 0;
	uint8_t volume = g->ayRegisters[8 + channel];
	uint8_t index = volume & 0x10 ? (g->ay.envelopeStep ^ g->ay.envelopeAttack) : volume & 0x0F;
	int level = levels[index];
	if (toneDisabled) return level;

	// A point-sampled square wave above Nyquist aliases into a loud, false whistle. The physical
	// speaker cannot reproduce these ultrasonic periods; retain their average (50% duty) level so
	// noise mixing remains correct, then let the output high-pass remove the resulting DC.
	uint32_t period = g->ayTonePeriod[channel];
	if ((uint64_t) period * g->sampleRate <= 4433000) return level / 2;
	return g->ay.toneLevel[channel] ? level : 0;
}

static void audioSample(struct Gamate* g) {
	int a = channelLevel(g, 0), b = channelLevel(g, 1), c = channelLevel(g, 2);
	g->diagnostics.ayActiveSamples[0] += a != 0;
	g->diagnostics.ayActiveSamples[1] += b != 0;
	g->diagnostics.ayActiveSamples[2] += c != 0;
	int input[2] = { a * 80 + c * 40, b * 80 + c * 40 };
	int16_t sample[2];
	for (int side = 0; side < 2; side++) {
		// First-order high-pass filter removes the AY's unipolar DAC offset.
		int32_t out = input[side] - g->ay.previousInput[side] +
			(int32_t) ((int64_t) g->ay.highPass[side] * 32700 / 32768);
		g->ay.previousInput[side] = input[side];
		g->ay.highPass[side] = out;
		if (out > 32767) out = 32767;
		if (out < -32768) out = -32768;
		sample[side] = out;
	}
	if (g->audioOut && g->audioCount < g->audioCapacity) {
		g->audioOut[g->audioCount * 2] = sample[0];
		g->audioOut[g->audioCount * 2 + 1] = sample[1];
	}
	g->audioCount++;
}

static bool silentAudio(const struct Gamate* g) {
	return g->ayTonePeriod[0] && g->ayTonePeriod[1] && g->ayTonePeriod[2] &&
		g->ayNoisePeriod && g->ayEnvelopePeriod &&
		!(g->ayRegisters[8] & 0x1F) &&
		!(g->ayRegisters[9] & 0x1F) &&
		!(g->ayRegisters[10] & 0x1F) &&
		g->ay.previousInput[0] == 0 && g->ay.previousInput[1] == 0 &&
		g->ay.highPass[0] == 0 && g->ay.highPass[1] == 0;
}

static void advanceSilentAudio(struct Gamate* g, unsigned clocks) {
	uint64_t sampleAfter = g->samplePhase + (uint64_t) clocks * g->sampleRate;
	uint64_t samples = sampleAfter / 4433000;
	if (samples > clocks) samples = clocks;
	g->samplePhase = sampleAfter - samples * 4433000;
	if (g->audioOut && samples && g->audioCount < g->audioCapacity) {
		size_t writable = g->audioCapacity - g->audioCount;
		if (samples < writable) writable = (size_t) samples;
		memset(g->audioOut + g->audioCount * 2, 0, writable * 2 * sizeof(*g->audioOut));
	}
	g->audioCount += (size_t) samples;
}

static void advanceAyEnvelope(struct Gamate* g, unsigned clocks);

static void advanceSilentAy(struct Gamate* g, unsigned clocks) {
	for (unsigned channel = 0; channel < 3; ++channel) {
		uint64_t total = (uint64_t) g->ay.toneCounter[channel] + clocks;
		uint64_t toggles = total / g->ayTonePeriod[channel];
		g->ay.toneCounter[channel] = (uint32_t) (total % g->ayTonePeriod[channel]);
		if (toggles & 1) g->ay.toneLevel[channel] = !g->ay.toneLevel[channel];
	}
	uint64_t noiseEvents = ((uint64_t) g->ay.noiseCounter + clocks) / g->ayNoisePeriod;
	g->ay.noiseCounter =
		(uint32_t) (((uint64_t) g->ay.noiseCounter + clocks) % g->ayNoisePeriod);
	while (noiseEvents--) {
		uint32_t feedback = (g->ay.noiseLfsr ^ (g->ay.noiseLfsr >> 3)) & 1;
		g->ay.noiseLfsr = g->ay.noiseLfsr >> 1 | feedback << 16;
		g->ay.noiseLevel = g->ay.noiseLfsr & 1;
	}
	advanceAyEnvelope(g, clocks);
}

static uint8_t audibleAyChannels(const struct Gamate* g) {
	return (uint8_t) (((g->ayRegisters[8] & 0x1F) != 0) |
		((g->ayRegisters[9] & 0x1F) != 0) << 1 |
		((g->ayRegisters[10] & 0x1F) != 0) << 2);
}

static void advanceAyTone(struct Gamate* g, unsigned channel, unsigned clocks) {
	uint64_t total = (uint64_t) g->ay.toneCounter[channel] + clocks;
	uint64_t toggles = total / g->ayTonePeriod[channel];
	g->ay.toneCounter[channel] = (uint32_t) (total % g->ayTonePeriod[channel]);
	if (toggles & 1) g->ay.toneLevel[channel] = !g->ay.toneLevel[channel];
}

static uint32_t advanceNoise1024(uint32_t state) {
	static const uint32_t transitions[17] = {
		0x10DDE, 0x01BBC, 0x03779, 0x1632C, 0x0C658, 0x18CB0,
		0x11961, 0x032C3, 0x06586, 0x0CB0D, 0x1961B, 0x12C37,
		0x0586E, 0x0B0DD, 0x161BB, 0x0C377, 0x186EF
	};
	uint32_t advanced = 0;
	while (state) {
		unsigned bit = (unsigned) __builtin_ctz(state);
		advanced ^= transitions[bit];
		state &= state - 1;
	}
	return advanced & 0x1FFFF;
}

static void advanceAyNoise(struct Gamate* g, unsigned clocks) {
	uint64_t events = ((uint64_t) g->ay.noiseCounter + clocks) / g->ayNoisePeriod;
	g->ay.noiseCounter =
		(uint32_t) (((uint64_t) g->ay.noiseCounter + clocks) % g->ayNoisePeriod);
	while (events >= 1024) {
		g->ay.noiseLfsr = advanceNoise1024(g->ay.noiseLfsr);
		events -= 1024;
	}
	while (events--) {
		uint32_t feedback = (g->ay.noiseLfsr ^ (g->ay.noiseLfsr >> 3)) & 1;
		g->ay.noiseLfsr = g->ay.noiseLfsr >> 1 | feedback << 16;
		g->ay.noiseLevel = g->ay.noiseLfsr & 1;
	}
}

static void advanceAyEnvelope(struct Gamate* g, unsigned clocks) {
	uint64_t events =
		((uint64_t) g->ay.envelopeCounter + clocks) / g->ayEnvelopePeriod;
	g->ay.envelopeCounter =
		(uint32_t) (((uint64_t) g->ay.envelopeCounter + clocks) % g->ayEnvelopePeriod);
	if (!events || g->ay.envelopeHolding) return;
	uint64_t eventsToWrap = (uint64_t) g->ay.envelopeStep + 1;
	if (events < eventsToWrap) {
		g->ay.envelopeStep -= (int8_t) events;
		return;
	}
	events -= eventsToWrap;
	if (g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
	if (g->ay.envelopeHold) {
		g->ay.envelopeHolding = true;
		g->ay.envelopeStep = 0;
		return;
	}
	uint64_t cycles = events / 16;
	if ((cycles & 1) && g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
	g->ay.envelopeStep = (int8_t) (15 - events % 16);
}

void gamateSetAudio(struct Gamate* g, int16_t* output, size_t frameCapacity, unsigned sampleRate) {
	g->audioOut = output;
	g->audioCapacity = frameCapacity;
	g->sampleRate = sampleRate ? sampleRate : 48000;
}

static void displayPosition(const struct Gamate* g, int line, int* x, int* y, bool* fixedWindow) {
	if (fixedWindow) *fixedWindow = false;
	if (g->window && line < 0x10) {
		*x = 0;
		*y = 0xD0 + line;
		if (fixedWindow) *fixedWindow = true;
		return;
	}
	if (g->scrollY < 0xC8) {
		*y = line + g->scrollY;
		if (*y >= 0xC8) {
			*y -= 0xC8;
		}
		*x = g->scrollX;
		return;
	}
	*x = g->scrollX;
	if (g->scrollY & 8) {
		*y = line;
		return;
	}
	int first = g->scrollY & 7;
	int fixedLines = 8 - first;
	if (line < fixedLines) {
		*x = 0;
		*y = 0xF8 + first + line;
		if (fixedWindow) *fixedWindow = true;
	} else {
		*y = line - fixedLines;
	}
}

bool gamateDisplaySourcePosition(const struct Gamate* g, unsigned line,
	uint8_t* sourceX, uint8_t* sourceY, bool* fixedWindow) {
	if (line >= GAMATE_HEIGHT || !sourceX || !sourceY) return false;
	int x, y;
	bool fixed = false;
	displayPosition(g, (int) line, &x, &y, &fixed);
	*sourceX = (uint8_t) x;
	*sourceY = (uint8_t) y;
	if (fixedWindow) *fixedWindow = fixed;
	return true;
}

static void lcdRefreshRow(struct Gamate* g) {
	if (g->displayStopped) return;
	int line = g->lcdRowEvent / 3;
	int pass = g->lcdRowEvent % 3;
	size_t pixel = (size_t) line * GAMATE_WIDTH;
	if (g->displayBlank) {
		if (pass == 0) {
			memset(g->lcdAccum + pixel, 0, GAMATE_WIDTH);
		} else if (pass == 2) {
			for (int x = 0; x < GAMATE_WIDTH; ++x)
				g->frameBuffer[pixel + x] = g->lcdAccum[pixel + x];
		}
		return;
	}
	int sx, sy;
	displayPosition(g, line, &sx, &sy, NULL);
	int plane = pass != 0;
	if (g->swapPlanes) plane ^= 1;
#if (defined(__ARM_NEON) || defined(__ARM_NEON__)) && !defined(GAMATE_ACCESS_DIAGNOSTICS)
	const int8x8_t bitShifts = { -7, -6, -5, -4, -3, -2, -1, 0 };
	const uint8x8_t bitMask = vdup_n_u8(1);
	int x = 0;
	// Expand each output group, combining adjacent source bytes when horizontal scroll is unaligned.
	for (; x + 8 <= GAMATE_WIDTH; x += 8) {
		int px = (x + sx) & 0xFF;
		int sourceColumn = px >> 3;
		int offset = (((sy & 0xFF) * 0x20) + sourceColumn) << 1 | plane;
		int bitOffset = px & 7;
		uint8_t bits = g->vram[offset];
		if (bitOffset) {
			int nextColumn = (sourceColumn + 1) & 0x1F;
			int nextOffset = (((sy & 0xFF) * 0x20) + nextColumn) << 1 | plane;
			bits = (uint8_t) ((bits << bitOffset) |
				(g->vram[nextOffset] >> (8 - bitOffset)));
		}
		uint8x8_t pixels = vand_u8(vshl_u8(vdup_n_u8(bits), bitShifts), bitMask);
		size_t pixel = (size_t) line * GAMATE_WIDTH + x;
		if (pass == 0) {
			vst1_u8(g->lcdAccum + pixel, pixels);
		} else {
			uint8x8_t accumulated = vadd_u8(vld1_u8(g->lcdAccum + pixel), pixels);
			vst1_u8(g->lcdAccum + pixel, accumulated);
			if (pass == 2) vst1q_u16(g->frameBuffer + pixel, vmovl_u8(accumulated));
		}
	}
#else
	// Each row pass is latched at one clock edge, so pixels within one source byte share its value.
	for (int x = 0; x < GAMATE_WIDTH;) {
		int px = (x + sx) & 0xFF;
		int offset = (((sy & 0xFF) * 0x20) + (px >> 3)) << 1 | plane;
		int count = 8 - (px & 7);
		if (count > GAMATE_WIDTH - x) count = GAMATE_WIDTH - x;
		uint8_t bits = g->vram[offset];
		int shift = 7 - (px & 7);
		while (count--) {
#ifdef GAMATE_ACCESS_DIAGNOSTICS
			markVramRead(g, (uint16_t) offset, true);
#endif
			uint8_t bit = (bits >> shift--) & 1;
			size_t pixel = (size_t) line * GAMATE_WIDTH + x++;
			if (pass == 0) g->lcdAccum[pixel] = bit;
			else g->lcdAccum[pixel] += bit;
			if (pass == 2) g->frameBuffer[pixel] = g->lcdAccum[pixel];
		}
	}
#endif
}

void gamateRenderSnapshot(struct Gamate* g) {
	if (g->displayStopped) {
		return;
	}
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
	const int8x8_t bitShifts = { -7, -6, -5, -4, -3, -2, -1, 0 };
	const uint8x8_t bitMask = vdup_n_u8(1);
	for (int y = 0; y < GAMATE_HEIGHT; y++) {
		int sx, sy;
		displayPosition(g, y, &sx, &sy, NULL);
		int x = 0;
		for (; x + 8 <= GAMATE_WIDTH; x += 8) {
			int px = (x + sx) & 0xFF;
			int sourceColumn = px >> 3;
			int offset = (((sy & 0xFF) * 0x20) + sourceColumn) << 1;
			int bitOffset = px & 7;
			uint8_t plane0 = g->displayBlank ? 0 : g->vram[offset];
			uint8_t plane1 = g->displayBlank ? 0 : g->vram[offset + 1];
			if (!g->displayBlank && bitOffset) {
				int nextColumn = (sourceColumn + 1) & 0x1F;
				int nextOffset = (((sy & 0xFF) * 0x20) + nextColumn) << 1;
				plane0 = (uint8_t) ((plane0 << bitOffset) |
					(g->vram[nextOffset] >> (8 - bitOffset)));
				plane1 = (uint8_t) ((plane1 << bitOffset) |
					(g->vram[nextOffset + 1] >> (8 - bitOffset)));
			}
			uint8x8_t bits0 = vand_u8(vshl_u8(vdup_n_u8(plane0), bitShifts), bitMask);
			uint8x8_t bits1 = vand_u8(vshl_u8(vdup_n_u8(plane1), bitShifts), bitMask);
			uint8x8_t shade = g->swapPlanes ?
				vorr_u8(bits1, vshl_n_u8(bits0, 1)) :
				vorr_u8(bits0, vshl_n_u8(bits1, 1));
			vst1q_u16(g->frameBuffer + y * GAMATE_WIDTH + x, vmovl_u8(shade));
		}
		for (; x < GAMATE_WIDTH; ++x) {
			int sourceX = (x + sx) & 0xFF;
			int offset = (((sy & 0xFF) * 0x20) + (sourceX >> 3)) << 1;
			int shift = 7 - (sourceX & 7);
			int a = (g->vram[offset] >> shift) & 1;
			int b = (g->vram[offset + 1] >> shift) & 1;
			int pixel = g->swapPlanes ? b | (a << 1) : a | (b << 1);
			g->frameBuffer[y * GAMATE_WIDTH + x] = g->displayBlank ? 0 : (uint16_t) pixel;
		}
	}
#else
	for (int y = 0; y < GAMATE_HEIGHT; y++) {
		int sx, sy;
		displayPosition(g, y, &sx, &sy, NULL);
		for (int x = 0; x < GAMATE_WIDTH; x++) {
			int px = (x + sx) & 0xFF;
			int offset = (((sy & 0xFF) * 0x20) + (px >> 3)) << 1;
			int shift = 7 - (px & 7);
			int a = (g->vram[offset] >> shift) & 1;
			int b = (g->vram[offset + 1] >> shift) & 1;
			int pixel = g->swapPlanes ? b | (a << 1) : a | (b << 1);
			g->frameBuffer[y * GAMATE_WIDTH + x] = g->displayBlank ? 0 : (uint16_t) pixel;
		}
	}
#endif
}

static unsigned earlierEvent(unsigned current, uint32_t counter, uint32_t period) {
	unsigned until = counter < period ? period - counter : 1;
	return until < current ? until : current;
}

static void gamateRunSilentClocks(struct Gamate* g, unsigned clocks) {
	uint64_t sampleAfter = g->samplePhase + (uint64_t) clocks * g->sampleRate;
	if ((g->displayStopped || g->lcdClock >= 162 || g->lcdClock + clocks < 162) &&
		g->ay.noiseCounter + clocks < g->ayNoisePeriod &&
		g->ay.toneCounter[2] + clocks < g->ayTonePeriod[2] &&
		g->ay.toneCounter[1] + clocks < g->ayTonePeriod[1] &&
		g->ay.toneCounter[0] + clocks < g->ayTonePeriod[0] &&
		g->ay.envelopeCounter + clocks < g->ayEnvelopePeriod &&
		sampleAfter < 4433000 &&
		(g->irqClocks >= GAMATE_IRQ_PERIOD ||
			g->irqClocks + clocks < GAMATE_IRQ_PERIOD) &&
		(g->frameClocks >= GAMATE_CLOCKS_PER_FRAME ||
			g->frameClocks + clocks < GAMATE_CLOCKS_PER_FRAME)) {
		g->masterClocks += clocks;
		for (int channel = 0; channel < 3; channel++)
			g->ay.toneCounter[channel] += clocks;
		g->ay.noiseCounter += clocks;
		g->ay.envelopeCounter += clocks;
		g->samplePhase = sampleAfter;
		g->irqClocks += clocks;
		if (!g->displayStopped) g->lcdClock += clocks;
		g->frameClocks += clocks;
		return;
	}
	while (clocks) {
		unsigned step = clocks;
		if (g->irqClocks < GAMATE_IRQ_PERIOD)
			step = earlierEvent(step, g->irqClocks, GAMATE_IRQ_PERIOD);
		if (!g->displayStopped && g->lcdClock < 162)
			step = earlierEvent(step, g->lcdClock, 162);
		if (g->frameClocks < GAMATE_CLOCKS_PER_FRAME)
			step = earlierEvent(step, g->frameClocks, GAMATE_CLOCKS_PER_FRAME);

		g->masterClocks += step;
		advanceSilentAy(g, step);
		advanceSilentAudio(g, step);
		g->irqClocks += step;
		if (g->irqClocks == GAMATE_IRQ_PERIOD) g->irq = true;
		if (!g->displayStopped) {
			g->lcdClock += step;
			if (g->lcdClock == 162) {
				g->lcdClock = 0;
				lcdRefreshRow(g);
				if (++g->lcdRowEvent == GAMATE_HEIGHT * 3) g->lcdRowEvent = 0;
			}
		}
		g->frameClocks += step;
		if (g->frameClocks == GAMATE_CLOCKS_PER_FRAME) {
			g->frameClocks = 0;
			g->frameDone = true;
		}
		clocks -= step;
	}
}

static void gamateRunPartialClocks(struct Gamate* g, unsigned clocks) {
	// Most CPU instructions end before the next observable device edge. Advance those counters in
	// one step; the event loop below retains the original ordering whenever any boundary is crossed.
	uint8_t audibleChannels = audibleAyChannels(g);
	bool batchTone[3], batchNoise = g->ayNoisePeriod != 0;
	bool batchEnvelope = g->ayEnvelopePeriod != 0;
	for (unsigned channel = 0; channel < 3; ++channel) {
		batchTone[channel] = !(audibleChannels & (1u << channel)) &&
			g->ayTonePeriod[channel] != 0;
		if (!(audibleChannels & (1u << channel))) continue;
		if (!(g->ayRegisters[7] & (8u << channel))) batchNoise = false;
		if (g->ayRegisters[8 + channel] & 0x10) batchEnvelope = false;
	}
	uint64_t sampleAfter = g->samplePhase + (uint64_t) clocks * g->sampleRate;
	if ((g->displayStopped || g->lcdClock >= 162 || g->lcdClock + clocks < 162) &&
		(batchNoise || g->ay.noiseCounter + clocks < g->ayNoisePeriod) &&
		(batchTone[2] ||
			g->ay.toneCounter[2] + clocks < g->ayTonePeriod[2]) &&
		(batchTone[1] ||
			g->ay.toneCounter[1] + clocks < g->ayTonePeriod[1]) &&
		(batchTone[0] ||
			g->ay.toneCounter[0] + clocks < g->ayTonePeriod[0]) &&
		(batchEnvelope || g->ay.envelopeCounter + clocks < g->ayEnvelopePeriod) &&
		(!g->audioOut || sampleAfter < 4433000) &&
		(g->irqClocks >= GAMATE_IRQ_PERIOD ||
			g->irqClocks + clocks < GAMATE_IRQ_PERIOD) &&
		(g->frameClocks >= GAMATE_CLOCKS_PER_FRAME ||
			g->frameClocks + clocks < GAMATE_CLOCKS_PER_FRAME)) {
		g->masterClocks += clocks;
		for (int channel = 0; channel < 3; channel++)
			if (batchTone[channel])
				advanceAyTone(g, (unsigned) channel, clocks);
			else
				g->ay.toneCounter[channel] += clocks;
		if (batchNoise) advanceAyNoise(g, clocks);
		else g->ay.noiseCounter += clocks;
		if (batchEnvelope) advanceAyEnvelope(g, clocks);
		else g->ay.envelopeCounter += clocks;
		if (g->audioOut) g->samplePhase = sampleAfter;
		else {
			g->audioCount += sampleAfter / 4433000;
			g->samplePhase = sampleAfter % 4433000;
		}
		g->irqClocks += clocks;
		if (!g->displayStopped) g->lcdClock += clocks;
		g->frameClocks += clocks;
		return;
	}
	while (clocks) {
		unsigned step = clocks;
		for (int channel = 0; channel < 3; channel++) {
			if (!batchTone[channel])
				step = earlierEvent(step, g->ay.toneCounter[channel], g->ayTonePeriod[channel]);
		}
		if (!batchNoise) step = earlierEvent(step, g->ay.noiseCounter, g->ayNoisePeriod);
		if (!batchEnvelope)
			step = earlierEvent(step, g->ay.envelopeCounter, g->ayEnvelopePeriod);
		if (g->irqClocks < GAMATE_IRQ_PERIOD) {
			step = earlierEvent(step, g->irqClocks, GAMATE_IRQ_PERIOD);
		}
		if (!g->displayStopped && g->lcdClock < 162) {
			step = earlierEvent(step, g->lcdClock, 162);
		}
		if (g->frameClocks < GAMATE_CLOCKS_PER_FRAME) {
			step = earlierEvent(step, g->frameClocks, GAMATE_CLOCKS_PER_FRAME);
		}
		// Avoid dividing unless the next device interval actually reaches a sample boundary.
		if (g->audioOut && g->sampleRate && (g->samplePhase >= 4433000 ||
				g->samplePhase + (uint64_t) step * g->sampleRate >= 4433000)) {
			uint64_t remaining = g->samplePhase < 4433000 ? 4433000 - g->samplePhase : 0;
			uint64_t untilSample = remaining ?
				(remaining + g->sampleRate - 1) / g->sampleRate : 1;
			if (untilSample < step) step = (unsigned) untilSample;
		}

		g->masterClocks += step;
		for (int channel = 0; channel < 3; channel++) {
			if (batchTone[channel]) {
				advanceAyTone(g, (unsigned) channel, step);
			} else {
				g->ay.toneCounter[channel] += step;
				if (g->ay.toneCounter[channel] >= g->ayTonePeriod[channel]) {
					g->ay.toneCounter[channel] = 0;
					g->ay.toneLevel[channel] = !g->ay.toneLevel[channel];
				}
			}
		}
		if (batchNoise) advanceAyNoise(g, step);
		else {
			g->ay.noiseCounter += step;
			if (g->ay.noiseCounter >= g->ayNoisePeriod) {
				g->ay.noiseCounter = 0;
				uint32_t feedback = (g->ay.noiseLfsr ^ (g->ay.noiseLfsr >> 3)) & 1;
				g->ay.noiseLfsr = g->ay.noiseLfsr >> 1 | feedback << 16;
				g->ay.noiseLevel = g->ay.noiseLfsr & 1;
			}
		}
		if (batchEnvelope) advanceAyEnvelope(g, step);
		else {
			g->ay.envelopeCounter += step;
			if (g->ay.envelopeCounter >= g->ayEnvelopePeriod) {
				g->ay.envelopeCounter = 0;
				if (!g->ay.envelopeHolding && --g->ay.envelopeStep < 0) {
					if (g->ay.envelopeHold) {
						if (g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
						g->ay.envelopeHolding = true;
						g->ay.envelopeStep = 0;
					} else {
						if (g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
						g->ay.envelopeStep = 15;
					}
				}
			}
		}
		g->samplePhase += (uint64_t) step * g->sampleRate;
		if (g->samplePhase >= 4433000) {
			if (g->audioOut) {
				g->samplePhase -= 4433000;
				audioSample(g);
			} else {
				g->audioCount += g->samplePhase / 4433000;
				g->samplePhase %= 4433000;
			}
		}
		g->irqClocks += step;
		if (g->irqClocks == GAMATE_IRQ_PERIOD) g->irq = true;
		if (!g->displayStopped) {
			g->lcdClock += step;
			if (g->lcdClock == 162) {
				g->lcdClock = 0;
				lcdRefreshRow(g);
				if (++g->lcdRowEvent == GAMATE_HEIGHT * 3) g->lcdRowEvent = 0;
			}
		}
		g->frameClocks += step;
		if (g->frameClocks == GAMATE_CLOCKS_PER_FRAME) {
			g->frameClocks = 0;
			g->frameDone = true;
		}
		clocks -= step;
	}
}

void gamateRunClocks(struct Gamate* g, unsigned clocks) {
	uint8_t volumes = (uint8_t) ((g->ayRegisters[8] & 0x1F) != 0) |
		(uint8_t) ((g->ayRegisters[9] & 0x1F) != 0) << 1 |
		(uint8_t) ((g->ayRegisters[10] & 0x1F) != 0) << 2;
	if (volumes == 0) {
		if (silentAudio(g)) gamateRunSilentClocks(g, clocks);
		else gamateRunPartialClocks(g, clocks);
		return;
	}
	if (volumes != 7) {
		gamateRunPartialClocks(g, clocks);
		return;
	}

	uint64_t sampleAfter = g->samplePhase + (uint64_t) clocks * g->sampleRate;
	if ((g->displayStopped || g->lcdClock >= 162 || g->lcdClock + clocks < 162) &&
		g->ay.noiseCounter + clocks < g->ayNoisePeriod &&
		g->ay.toneCounter[2] + clocks < g->ayTonePeriod[2] &&
		g->ay.toneCounter[1] + clocks < g->ayTonePeriod[1] &&
		g->ay.toneCounter[0] + clocks < g->ayTonePeriod[0] &&
		g->ay.envelopeCounter + clocks < g->ayEnvelopePeriod &&
		(!g->audioOut || sampleAfter < 4433000) &&
		(g->irqClocks >= GAMATE_IRQ_PERIOD ||
			g->irqClocks + clocks < GAMATE_IRQ_PERIOD) &&
		(g->frameClocks >= GAMATE_CLOCKS_PER_FRAME ||
			g->frameClocks + clocks < GAMATE_CLOCKS_PER_FRAME)) {
		g->masterClocks += clocks;
		for (int channel = 0; channel < 3; channel++) g->ay.toneCounter[channel] += clocks;
		g->ay.noiseCounter += clocks;
		g->ay.envelopeCounter += clocks;
		if (g->audioOut) g->samplePhase = sampleAfter;
		else {
			g->audioCount += sampleAfter / 4433000;
			g->samplePhase = sampleAfter % 4433000;
		}
		g->irqClocks += clocks;
		if (!g->displayStopped) g->lcdClock += clocks;
		g->frameClocks += clocks;
		return;
	}
	while (clocks) {
		unsigned step = clocks;
		for (int channel = 0; channel < 3; channel++)
			step = earlierEvent(step, g->ay.toneCounter[channel], g->ayTonePeriod[channel]);
		step = earlierEvent(step, g->ay.noiseCounter, g->ayNoisePeriod);
		step = earlierEvent(step, g->ay.envelopeCounter, g->ayEnvelopePeriod);
		if (g->irqClocks < GAMATE_IRQ_PERIOD)
			step = earlierEvent(step, g->irqClocks, GAMATE_IRQ_PERIOD);
		if (!g->displayStopped && g->lcdClock < 162)
			step = earlierEvent(step, g->lcdClock, 162);
		if (g->frameClocks < GAMATE_CLOCKS_PER_FRAME)
			step = earlierEvent(step, g->frameClocks, GAMATE_CLOCKS_PER_FRAME);
		if (g->audioOut && g->sampleRate && (g->samplePhase >= 4433000 ||
			g->samplePhase + (uint64_t) step * g->sampleRate >= 4433000)) {
			uint64_t remaining = g->samplePhase < 4433000 ? 4433000 - g->samplePhase : 0;
			uint64_t untilSample = remaining ?
				(remaining + g->sampleRate - 1) / g->sampleRate : 1;
			if (untilSample < step) step = (unsigned) untilSample;
		}

		g->masterClocks += step;
		for (int channel = 0; channel < 3; channel++) {
			g->ay.toneCounter[channel] += step;
			if (g->ay.toneCounter[channel] >= g->ayTonePeriod[channel]) {
				g->ay.toneCounter[channel] = 0;
				g->ay.toneLevel[channel] = !g->ay.toneLevel[channel];
			}
		}
		g->ay.noiseCounter += step;
		if (g->ay.noiseCounter >= g->ayNoisePeriod) {
			g->ay.noiseCounter = 0;
			uint32_t feedback = (g->ay.noiseLfsr ^ (g->ay.noiseLfsr >> 3)) & 1;
			g->ay.noiseLfsr = g->ay.noiseLfsr >> 1 | feedback << 16;
			g->ay.noiseLevel = g->ay.noiseLfsr & 1;
		}
		g->ay.envelopeCounter += step;
		if (g->ay.envelopeCounter >= g->ayEnvelopePeriod) {
			g->ay.envelopeCounter = 0;
			if (!g->ay.envelopeHolding && --g->ay.envelopeStep < 0) {
				if (g->ay.envelopeHold) {
					if (g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
					g->ay.envelopeHolding = true;
					g->ay.envelopeStep = 0;
				} else {
					if (g->ay.envelopeAlternate) g->ay.envelopeAttack ^= 15;
					g->ay.envelopeStep = 15;
				}
			}
		}
		g->samplePhase += (uint64_t) step * g->sampleRate;
		if (g->samplePhase >= 4433000) {
			if (g->audioOut) {
				g->samplePhase -= 4433000;
				audioSample(g);
			} else {
				g->audioCount += g->samplePhase / 4433000;
				g->samplePhase %= 4433000;
			}
		}
		g->irqClocks += step;
		if (g->irqClocks == GAMATE_IRQ_PERIOD) g->irq = true;
		if (!g->displayStopped) {
			g->lcdClock += step;
			if (g->lcdClock == 162) {
				g->lcdClock = 0;
				lcdRefreshRow(g);
				if (++g->lcdRowEvent == GAMATE_HEIGHT * 3) g->lcdRowEvent = 0;
			}
		}
		g->frameClocks += step;
		if (g->frameClocks == GAMATE_CLOCKS_PER_FRAME) {
			g->frameClocks = 0;
			g->frameDone = true;
		}
		clocks -= step;
	}
}

void gamateRunFrame(struct Gamate* g) {
	g->frameDone = false;
	g->audioCount = 0;
	while (!g->frameDone) {
		gamateRunClocks(g, gamateCpuStep(g) * 2);
	}
}

unsigned gamateStep(struct Gamate* g) {
	unsigned cycles = gamateCpuStep(g);
	gamateRunClocks(g, cycles * 2);
	return cycles;
}

void gamateDebugSetBreakpoint(struct Gamate* g, uint16_t address, bool enabled) {
	size_t offset = (size_t) address;
	uint8_t mask = (uint8_t) 1 << (offset & 7);
	if (enabled) g->debug.breakpoints[offset >> 3] |= mask;
	else g->debug.breakpoints[offset >> 3] &= (uint8_t) ~mask;
}

void gamateDebugClearBreakpoint(struct Gamate* g, uint16_t address) {
	gamateDebugSetBreakpoint(g, address, false);
}

void gamateDebugClearBreakpoints(struct Gamate* g) {
	memset(g->debug.breakpoints, 0, sizeof(g->debug.breakpoints));
}

bool gamateDebugBreakpointEnabled(const struct Gamate* g, uint16_t address) {
	size_t offset = (size_t) address;
	return g->debug.breakpoints[offset >> 3] & (uint8_t) (1 << (offset & 7));
}

void gamateDebugSetBreakOnInterrupt(struct Gamate* g, bool irq, bool nmi, bool brk) {
	g->debug.breakOnIrq = irq;
	g->debug.breakOnNmi = nmi;
	g->debug.breakOnBrk = brk;
}

void gamateDebugSetBreakOnUnsupportedOpcode(struct Gamate* g, bool enabled) {
	g->debug.breakOnUnsupportedOpcode = enabled;
}

void gamateDebugSetBreakOnBiosTrap(struct Gamate* g, bool enabled) {
	g->debug.breakOnBiosTrap = enabled;
}

void gamateSetBreakpoint(struct Gamate* g, uint16_t address) {
	gamateDebugSetBreakpoint(g, address, true);
}

void gamateClearBreakpoint(struct Gamate* g, uint16_t address) {
	gamateDebugClearBreakpoint(g, address);
}

void gamateClearBreakpoints(struct Gamate* g) {
	gamateDebugClearBreakpoints(g);
}

void gamateSetBreakOnIrq(struct Gamate* g, bool enabled) {
	g->debug.breakOnIrq = enabled;
}

void gamateSetBreakOnNmi(struct Gamate* g, bool enabled) {
	g->debug.breakOnNmi = enabled;
}

void gamateSetBreakOnBrk(struct Gamate* g, bool enabled) {
	g->debug.breakOnBrk = enabled;
}

void gamateSetBreakOnUnsupported(struct Gamate* g, bool enabled) {
	g->debug.breakOnUnsupportedOpcode = enabled;
}

void gamateSetBreakOnBiosTrap(struct Gamate* g, bool enabled) {
	g->debug.breakOnBiosTrap = enabled;
}

void gamateSetBreakOnInterrupt(struct Gamate* g, bool irq, bool nmi, bool brk) {
	gamateDebugSetBreakOnInterrupt(g, irq, nmi, brk);
}

static enum GamateDebugStopReason gamateDebugStop(struct Gamate* g,
		enum GamateDebugStopReason reason) {
	g->debug.mode = GAMATE_DEBUG_MODE_NONE;
	g->debug.runToAddress = 0;
	g->debug.stepAddress = 0;
	g->debug.stepStackPointer = 0;
	g->debug.stopReason = reason;
	return reason;
}

static enum GamateDebugStopReason gamateDebugEvaluateStep(struct Gamate* g,
		uint16_t startPc, uint8_t startOpcode,
		uint64_t irqsBefore, uint64_t nmisBefore, uint64_t unsupportedBefore) {
	if (gamateDebugBreakpointEnabled(g, g->cpu.pc)) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_BREAKPOINT);
	}
	if (g->debug.mode == GAMATE_DEBUG_MODE_RUN_TO &&
			g->cpu.pc == g->debug.runToAddress) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_RUN_TO);
	}
	if (g->debug.mode == GAMATE_DEBUG_MODE_STEP_OVER &&
			g->cpu.pc == g->debug.stepAddress &&
			g->cpu.s == g->debug.stepStackPointer) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_STEP_OVER);
	}
	if (g->debug.mode == GAMATE_DEBUG_MODE_STEP_OUT &&
			(startOpcode == 0x40 || startOpcode == 0x60) &&
			g->cpu.s == (uint8_t) (g->debug.stepStackPointer + 2)) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_STEP_OUT);
	}
	if (g->debug.breakOnNmi && g->diagnostics.nmisTaken != nmisBefore) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_NMI);
	}
	if (g->debug.breakOnIrq && g->diagnostics.irqsTaken != irqsBefore) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_IRQ);
	}
	if (g->debug.breakOnBrk && startOpcode == 0x00) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_BRK);
	}
	if (g->debug.breakOnUnsupportedOpcode &&
			g->diagnostics.unsupportedOpcodes != unsupportedBefore) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_UNSUPPORTED_OPCODE);
	}
	if (g->debug.breakOnBiosTrap && g->cpu.pc >= 0xF036 && g->cpu.pc <= 0xF03F) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_BIOS_TRAP);
	}
	(void) startPc;
	return GAMATE_DEBUG_STOP_NONE;
}

enum GamateDebugStopReason gamateDebugRun(struct Gamate* g) {
	g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
	for (;;) {
		if (g->cpu.stopped) {
			return gamateDebugStop(g, GAMATE_DEBUG_STOP_NONE);
		}
		if (gamateDebugBreakpointEnabled(g, g->cpu.pc)) {
			return gamateDebugStop(g, GAMATE_DEBUG_STOP_BREAKPOINT);
		}
		if (g->debug.mode == GAMATE_DEBUG_MODE_RUN_TO &&
				g->cpu.pc == g->debug.runToAddress) {
			return gamateDebugStop(g, GAMATE_DEBUG_STOP_RUN_TO);
		}

		uint16_t startPc = g->cpu.pc;
		uint8_t startOpcode = gamatePeek(g, startPc);
		uint64_t irqsBefore = g->diagnostics.irqsTaken;
		uint64_t nmisBefore = g->diagnostics.nmisTaken;
		uint64_t unsupportedBefore = g->diagnostics.unsupportedOpcodes;
		gamateStep(g);
		enum GamateDebugStopReason reason = gamateDebugEvaluateStep(g, startPc,
			startOpcode, irqsBefore, nmisBefore, unsupportedBefore);
		if (reason != GAMATE_DEBUG_STOP_NONE) return reason;
	}
}

enum GamateDebugStopReason gamateDebugRunTo(struct Gamate* g, uint16_t address) {
	g->debug.mode = GAMATE_DEBUG_MODE_RUN_TO;
	g->debug.runToAddress = address;
	g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
	return gamateDebugRun(g);
}

enum GamateDebugStopReason gamateDebugStepOver(struct Gamate* g) {
	uint16_t startPc = g->cpu.pc;
	uint8_t startOpcode = gamatePeek(g, startPc);
	if (startOpcode == 0x20) {
		g->debug.mode = GAMATE_DEBUG_MODE_STEP_OVER;
		g->debug.stepAddress = (uint16_t) (startPc + 3);
		g->debug.stepStackPointer = g->cpu.s;
		g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
		return gamateDebugRun(g);
	}

	g->debug.mode = GAMATE_DEBUG_MODE_NONE;
	uint64_t irqsBefore = g->diagnostics.irqsTaken;
	uint64_t nmisBefore = g->diagnostics.nmisTaken;
	uint64_t unsupportedBefore = g->diagnostics.unsupportedOpcodes;
	gamateStep(g);
	enum GamateDebugStopReason reason = gamateDebugEvaluateStep(g, startPc,
		startOpcode, irqsBefore, nmisBefore, unsupportedBefore);
	if (reason == GAMATE_DEBUG_STOP_NONE) {
		return gamateDebugStop(g, GAMATE_DEBUG_STOP_STEP_OVER);
	}
	return reason;
}

enum GamateDebugStopReason gamateDebugStepOut(struct Gamate* g) {
	g->debug.mode = GAMATE_DEBUG_MODE_STEP_OUT;
	g->debug.stepAddress = 0;
	g->debug.stepStackPointer = g->cpu.s;
	g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
	return gamateDebugRun(g);
}

enum GamateDebugStopReason gamateDebugGetStopReason(const struct Gamate* g) {
	return g->debug.stopReason;
}

void gamateSetCpuPc(struct Gamate* g, uint16_t pc) {
	g->cpu.pc = pc;
}

void gamateSetCpuA(struct Gamate* g, uint8_t a) {
	g->cpu.a = a;
}

void gamateSetCpuX(struct Gamate* g, uint8_t x) {
	g->cpu.x = x;
}

void gamateSetCpuY(struct Gamate* g, uint8_t y) {
	g->cpu.y = y;
}

void gamateSetCpuS(struct Gamate* g, uint8_t s) {
	g->cpu.s = s;
}

void gamateSetCpuP(struct Gamate* g, uint8_t p) {
	g->cpu.p = (uint8_t) ((p | 0x20) & ~0x10);
	g->cpu.irqMask = (g->cpu.p & 0x04) != 0;
}

void gamateSetCpuStopped(struct Gamate* g, bool stopped) {
	g->cpu.stopped = stopped;
}

void gamateSetCpuRegisters(struct Gamate* g, uint16_t pc,
		uint8_t a, uint8_t x, uint8_t y, uint8_t s, uint8_t p) {
	g->cpu.pc = pc;
	g->cpu.a = a;
	g->cpu.x = x;
	g->cpu.y = y;
	g->cpu.s = s;
	gamateSetCpuP(g, p);
}

void gamateGetPeripheralState(const struct Gamate* g,
		struct GamatePeripheralState* state) {
	if (!state) return;
	memset(state, 0, sizeof(*state));
	state->lcd.vramAddress = g->vramAddress;
	state->lcd.scrollX = g->scrollX;
	state->lcd.scrollY = g->scrollY;
	state->lcd.lcdClock = g->lcdClock;
	state->lcd.lcdRowEvent = g->lcdRowEvent;
	state->lcd.vramPlane = g->vramPlane;
	state->lcd.incrementRow = g->incrementRow;
	state->lcd.window = g->window;
	state->lcd.swapPlanes = g->swapPlanes;
	state->lcd.displayBlank = g->displayBlank;
	state->lcd.displayStopped = g->displayStopped;
	state->protection.passed = g->protectionPassed;
	state->protection.failed = g->protectionFailed;
	state->protection.reply = g->protectionReply;
	state->protection.position = g->protectionPosition;
	state->protection.byte = g->protectionByte;
	state->protection.sequence = g->protectionSequence;
	state->uart.tx = g->uartTx;
	state->uart.rx = g->uartRx;
	state->uart.txBits = g->uartTxBits;
	state->uart.rxBits = g->uartRxBits;
	state->uart.txLine = g->uartTxLine;
	state->ay.address = g->ayAddress;
	memcpy(state->ay.registers, g->ayRegisters, sizeof(state->ay.registers));
	memcpy(state->ay.tonePeriod, g->ayTonePeriod, sizeof(state->ay.tonePeriod));
	state->ay.noisePeriod = g->ayNoisePeriod;
	state->ay.envelopePeriod = g->ayEnvelopePeriod;
	state->cartridge.mapper = g->mapper;
	state->cartridge.bank = g->bank;
	state->cartridge.firstBank = g->firstBank;
	state->interrupt.irq = g->irq;
	state->interrupt.nmi = g->nmi;
	state->interrupt.irqClocks = g->irqClocks;
	state->clocks.masterClocks = g->masterClocks;
	state->clocks.frameClocks = g->frameClocks;
	state->clocks.frameDone = g->frameDone;
}

uint8_t gamateGetVramByte(const struct Gamate* g, uint16_t offset) {
	return offset < sizeof(g->vram) ? g->vram[offset] : 0;
}

bool gamateSetVramByte(struct Gamate* g, uint16_t offset, uint8_t value) {
	if (offset >= sizeof(g->vram)) return false;
	g->vram[offset] = value;
	return true;
}

bool gamateGetVramTile(const struct Gamate* g, unsigned tile,
		unsigned plane, uint8_t pixels[64]) {
	if (!pixels || tile >= 32 * 32 || plane > 1) return false;
	unsigned tileX = tile & 31;
	unsigned tileY = tile >> 5;
	size_t rowOffset = ((size_t) tileY * 32 + tileX) * 2 + plane;
	for (unsigned y = 0; y < 8; y++) {
		uint8_t row = g->vram[rowOffset + (size_t) y * 64];
		for (unsigned x = 0; x < 8; x++) {
			pixels[y * 8 + x] = (uint8_t) ((row >> (7 - x)) & 1);
		}
	}
	return true;
}

void gamateTraceEnable(struct Gamate* g, bool enabled) {
	g->debug.traceEnabled = enabled;
	if (enabled) gamateTraceClear(g);
}

void gamateTraceClear(struct Gamate* g) {
	g->debug.traceCount = 0;
	g->debug.traceHead = 0;
	memset(g->debug.trace, 0, sizeof(g->debug.trace));
}

bool gamateTraceIsEnabled(const struct Gamate* g) {
	return g->debug.traceEnabled;
}

size_t gamateTraceCount(const struct Gamate* g) {
	return g->debug.traceCount;
}

bool gamateTraceGet(const struct Gamate* g, size_t index,
		struct GamateTraceEntry* entry) {
	if (!entry || index >= g->debug.traceCount) return false;
	size_t oldest = g->debug.traceCount < GAMATE_TRACE_CAPACITY ? 0 :
		g->debug.traceHead;
	size_t position = (oldest + index) % GAMATE_TRACE_CAPACITY;
	*entry = g->debug.trace[position];
	return true;
}

void gamateTraceRecord(struct Gamate* g, const struct GamateTraceEntry* entry) {
	if (!g->debug.traceEnabled || !entry) return;
	g->debug.trace[g->debug.traceHead] = *entry;
	g->debug.traceHead = (g->debug.traceHead + 1) % GAMATE_TRACE_CAPACITY;
	if (g->debug.traceCount < GAMATE_TRACE_CAPACITY) g->debug.traceCount++;
}

size_t gamateStateSize(const struct Gamate* g) {
	(void) g;
	return sizeof(struct GamateState);
}

bool gamateSaveState(const struct Gamate* g, void* data, size_t size) {
	if (!data || size != sizeof(struct GamateState)) {
		return false;
	}
	struct GamateState state = {
		.magic = STATE_MAGIC, .version = STATE_VERSION, .size = sizeof(state), .romSize = (uint32_t) g->romSize,
		.vramAddress = g->vramAddress, .scrollX = g->scrollX, .scrollY = g->scrollY,
		.bank = g->bank, .firstBank = g->firstBank, .mapper = g->mapper,
		.flags = g->vramPlane | g->incrementRow << 1 | g->window << 2 | g->swapPlanes << 3 |
			g->displayBlank << 4 | g->displayStopped << 5 | g->irq << 6 | g->nmi << 7,
		.protectionFlags = g->protectionPassed | g->protectionFailed << 1 | g->protectionReply << 2,
		.protectionPosition = g->protectionPosition, .protectionByte = g->protectionByte,
		.protectionSequence = g->protectionSequence,
		.buttons = g->buttons, .openBus = g->openBus,
		.uartTx = g->uartTx, .uartRx = g->uartRx, .uartTxBits = g->uartTxBits,
		.uartRxBits = g->uartRxBits,
		.uartTxLine = g->uartTxLine,
		.masterClocks = g->masterClocks, .frameClocks = g->frameClocks, .irqClocks = g->irqClocks,
		.ayAddress = g->ayAddress,
		.cpu = g->cpu,
		.ay = g->ay, .samplePhase = g->samplePhase,
		.lcdClock = g->lcdClock, .lcdRowEvent = g->lcdRowEvent,
	};
	memcpy(state.ram, g->ram, sizeof(state.ram));
	memcpy(state.vram, g->vram, sizeof(state.vram));
	memcpy(state.ayRegisters, g->ayRegisters, sizeof(state.ayRegisters));
	memcpy(state.lcdAccum, g->lcdAccum, sizeof(state.lcdAccum));
	memcpy(state.frameBuffer, g->frameBuffer, sizeof(state.frameBuffer));
	memcpy(data, &state, sizeof(state));
	return true;
}

bool gamateLoadState(struct Gamate* g, const void* data, size_t size) {
	if (!data || size != sizeof(struct GamateState)) {
		return false;
	}
	struct GamateState state;
	memcpy(&state, data, sizeof(state));
	if (state.magic != STATE_MAGIC || state.version != STATE_VERSION || state.size != sizeof(state) ||
			state.romSize != g->romSize) {
		return false;
	}
	g->debug.mode = GAMATE_DEBUG_MODE_NONE;
	g->debug.runToAddress = 0;
	g->debug.stepAddress = 0;
	g->debug.stepStackPointer = 0;
	g->debug.stopReason = GAMATE_DEBUG_STOP_NONE;
	memcpy(g->ram, state.ram, sizeof(g->ram));
	memcpy(g->vram, state.vram, sizeof(g->vram));
	g->vramAddress = state.vramAddress;
	g->scrollX = state.scrollX;
	g->scrollY = state.scrollY;
	g->bank = state.bank;
	g->firstBank = state.firstBank;
	g->mapper = state.mapper <= GAMATE_MAPPER_4IN1 ? state.mapper : GAMATE_MAPPER_PLAIN;
	g->vramPlane = state.flags & 1;
	g->incrementRow = state.flags & 2;
	g->window = state.flags & 4;
	g->swapPlanes = state.flags & 8;
	g->displayBlank = state.flags & 16;
	g->displayStopped = state.flags & 32;
	g->irq = state.flags & 64;
	g->nmi = state.flags & 128;
	g->protectionPassed = state.protectionFlags & 1;
	g->protectionFailed = state.protectionFlags & 2;
	g->protectionReply = state.protectionFlags & 4;
	g->protectionPosition = state.protectionPosition;
	g->protectionByte = state.protectionByte;
	g->protectionSequence = state.protectionSequence;
	g->buttons = state.buttons;
	g->openBus = state.openBus;
	g->uartTx = state.uartTx;
	g->uartRx = state.uartRx;
	g->uartTxBits = state.uartTxBits;
	g->uartRxBits = state.uartRxBits;
	g->uartTxLine = state.uartTxLine;
	g->masterClocks = state.masterClocks;
	g->frameClocks = state.frameClocks;
	g->irqClocks = state.irqClocks;
	g->ayAddress = state.ayAddress;
	g->cpu = state.cpu;
	g->ay = state.ay;
	g->samplePhase = state.samplePhase;
	g->lcdClock = state.lcdClock;
	g->lcdRowEvent = state.lcdRowEvent;
	memcpy(g->lcdAccum, state.lcdAccum, sizeof(g->lcdAccum));
	memcpy(g->frameBuffer, state.frameBuffer, sizeof(g->frameBuffer));
	memcpy(g->ayRegisters, state.ayRegisters, sizeof(g->ayRegisters));
	updateAyPeriods(g);
	return true;
}
