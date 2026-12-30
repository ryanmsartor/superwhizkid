/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_NEO6502_BUS_H
#define SUPERWHIZKID_NEO6502_BUS_H

#include "core/gamate.h"

/* Host-side experimental boundary. The board driver owns clock phases and must
 * supply each actual read and write in order, including discarded accesses. */
uint8_t neo6502BusRead(struct Gamate* machine, uint16_t address);
void neo6502BusWrite(struct Gamate* machine, uint16_t address, uint8_t value);
/* Advance one physical CPU cycle after its bus access (two master clocks).
 * The exact physical phase relationship remains subject to board measurement. */
void neo6502BusAdvanceCycle(struct Gamate* machine);
/* Call only when the physical driver has positively identified interrupt entry.
 * Reading a vector address alone is not proof of an interrupt. */
void neo6502BusAcknowledgeIrq(struct Gamate* machine);
void neo6502BusAcknowledgeNmi(struct Gamate* machine);
#endif
