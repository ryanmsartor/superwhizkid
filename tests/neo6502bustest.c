/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "neo6502/bus.h"
#include <assert.h>
#include <stddef.h>

/* Purpose-written BIOS and cartridge bytes; no commercial content. */
static uint8_t bios[GAMATE_BIOS_SIZE];
static uint8_t rom[0x10000];

static void unlock(struct Gamate* machine) {
	static const char key[] = "BIT CORPORATION";
	for (size_t i = 0; i < sizeof(key) - 1; i++) {
		for (int bit = 7; bit >= 0; bit--)
			neo6502BusWrite(machine, 0x6000, ((key[i] >> bit) & 1) << 2);
		neo6502BusWrite(machine, 0x6000, 0);
	}
}

int main(void) {
	struct Gamate machine;
	gamateInit(&machine);
	for (size_t i = 0; i < sizeof(bios); i++) bios[i] = (uint8_t)i;
	for (size_t i = 0; i < sizeof(rom); i++) rom[i] = (uint8_t)(i >> 14);
	assert(gamateLoad(&machine, rom, sizeof(rom), bios, sizeof(bios)));
	neo6502BusWrite(&machine, 0x0042, 0xA5);
	assert(neo6502BusRead(&machine, 0x0442) == 0xA5);
	assert(neo6502BusRead(&machine, 0xE123) == 0x23);
	assert(neo6502BusRead(&machine, 0xF123) == 0x23);
	assert(neo6502BusRead(&machine, 0x6000) == 0);
	unlock(&machine);
	uint8_t reply = 0;
	for (int bit = 0; bit < 8; bit++)
		reply = (uint8_t)((reply << 1) | (neo6502BusRead(&machine, 0x6000) >> 1));
	assert(reply == 0x47 && machine.protectionPassed);
	assert(neo6502BusRead(&machine, 0xA000) == 0);
	neo6502BusWrite(&machine, 0xC000, 3);
	assert(neo6502BusRead(&machine, 0xA000) == 3);
	gamateSetMapper(&machine, GAMATE_MAPPER_4IN1);
	neo6502BusWrite(&machine, 0x8000, 2);
	assert(neo6502BusRead(&machine, 0x6000) == 2);
	neo6502BusWrite(&machine, 0x5004, 0);
	neo6502BusWrite(&machine, 0x5005, 0);
	neo6502BusWrite(&machine, 0x5007, 0xA5);
	assert(machine.vram[0] == 0xA5);
	neo6502BusWrite(&machine, 0x4001, 0xFF);
	assert(machine.ayRegisters[1] == 0x0F);
	uint64_t before = machine.masterClocks;
	neo6502BusAdvanceCycle(&machine);
	assert(machine.masterClocks == before + 2);
	machine.irqClocks = GAMATE_IRQ_PERIOD - 2;
	neo6502BusAdvanceCycle(&machine);
	assert(machine.irq);
	neo6502BusAcknowledgeIrq(&machine);
	assert(!machine.irq && machine.irqClocks == 0);
	machine.nmi = true;
	neo6502BusAcknowledgeNmi(&machine);
	assert(!machine.nmi);
	gamateFree(&machine);
	return 0;
}
