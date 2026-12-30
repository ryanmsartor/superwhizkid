/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "bus.h"

uint8_t neo6502BusRead(struct Gamate* machine, uint16_t address) {
	return gamateRead(machine, address);
}

void neo6502BusWrite(struct Gamate* machine, uint16_t address, uint8_t value) {
	gamateWrite(machine, address, value);
}

void neo6502BusAdvanceCycle(struct Gamate* machine) {
	gamateRunClocks(machine, 2);
}

void neo6502BusAcknowledgeIrq(struct Gamate* machine) {
	machine->irq = false;
	machine->irqClocks = 0;
}

void neo6502BusAcknowledgeNmi(struct Gamate* machine) {
	machine->nmi = false;
}
