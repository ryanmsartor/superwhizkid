/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "neo6502/bus.h"
#include <assert.h>

int main(void) {
	struct Gamate machine;
	gamateInit(&machine);
	neo6502BusWrite(&machine, 0x0042, 0xA5);
	assert(neo6502BusRead(&machine, 0x0442) == 0xA5);
	assert(machine.masterClocks == 0);
	neo6502BusAdvanceCycle(&machine);
	assert(machine.masterClocks == 2);
	assert(machine.frameClocks == 2);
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
