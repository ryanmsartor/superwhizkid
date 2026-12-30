/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Synthetic, flat-bus instruction probes for future Neo6502 comparison. */
#include "core/gamate.h"
#include <stdio.h>
#include <string.h>

static uint8_t memory[65536];
static unsigned accesses;
uint8_t gamateRead(struct Gamate* g, uint16_t address) {
	(void)g;
	uint8_t value = memory[address];
	printf("  %u R %04X %02X\n", accesses++, address, value);
	return value;
}
void gamateWrite(struct Gamate* g, uint16_t address, uint8_t value) {
	(void)g;
	printf("  %u W %04X %02X\n", accesses++, address, value);
	memory[address] = value;
}
uint8_t gamatePeek(const struct Gamate* g, uint16_t address) { (void)g; return memory[address]; }
void gamateTraceRecord(struct Gamate* g, const struct GamateTraceEntry* e) { (void)g; (void)e; }
uint8_t gamateDisassemble(const struct Gamate* g, uint16_t address, char* out, size_t size,
		GamateDisassemblyLabelCallback callback, void* context) {
	(void)g; (void)address; (void)out; (void)size; (void)callback; (void)context; return 0;
}
struct Probe { const char* name; uint16_t pc; uint8_t op, lo, hi, a, x, p; uint16_t dataAddress; uint8_t data; };
int main(void) {
	static const struct Probe probes[] = {
		{"decimal_adc", 0x2000, 0x69, 0x50, 0, 0x50, 0, 0x28, 0, 0},
		{"decimal_sbc", 0x2000, 0xE9, 0x01, 0, 0x00, 0, 0x29, 0, 0},
		{"indexed_page_cross", 0x2000, 0xBD, 0xFF, 0x30, 0, 1, 0x20, 0x3100, 0x42},
		{"rmw_zero_page", 0x2000, 0xE6, 0x40, 0, 0, 0, 0x20, 0x0040, 0x7F},
		{"branch_page_cross", 0x20FD, 0xD0, 0x01, 0, 0, 0, 0x20, 0, 0},
		{"indirect_jmp_wrap", 0x2000, 0x6C, 0xFF, 0x30, 0, 0, 0x20, 0x30FF, 0x34},
		{"brk_decimal", 0x2000, 0x00, 0xEA, 0, 0, 0, 0x28, 0xFFFE, 0x34},
	};
	for (size_t i = 0; i < sizeof(probes) / sizeof(probes[0]); i++) {
		const struct Probe* p = &probes[i];
		struct Gamate g;
		memset(&g, 0, sizeof(g)); memset(memory, 0, sizeof(memory));
		memory[p->pc] = p->op; memory[(uint16_t)(p->pc + 1)] = p->lo;
		memory[(uint16_t)(p->pc + 2)] = p->hi;
		if (p->dataAddress) memory[p->dataAddress] = p->data;
		if (strcmp(p->name, "indirect_jmp_wrap") == 0) { memory[0x3000] = 0x12; memory[0x3100] = 0x56; }
		if (strcmp(p->name, "brk_decimal") == 0) memory[0xFFFF] = 0x12;
		g.cpu.pc = p->pc; g.cpu.a = p->a; g.cpu.x = p->x; g.cpu.s = 0xFD; g.cpu.p = p->p;
		accesses = 0;
		printf("case %s pc=%04X a=%02X x=%02X y=00 s=FD p=%02X\n", p->name, p->pc, p->a, p->x, p->p);
		unsigned cycles = gamateCpuStep(&g);
		printf("  result pc=%04X a=%02X x=%02X y=%02X s=%02X p=%02X cycles=%u accesses=%u\n",
			g.cpu.pc, g.cpu.a, g.cpu.x, g.cpu.y, g.cpu.s, g.cpu.p, cycles, accesses);
	}
	for (unsigned kind = 0; kind < 3; kind++) {
		struct Gamate g;
		memset(&g, 0, sizeof(g));
		memset(memory, 0, sizeof(memory));
		accesses = 0;
		if (kind == 0) {
			memory[0xFFFC] = 0x34; memory[0xFFFD] = 0x12;
			printf("case reset zeroed_cpu vector=1234\n");
			gamateCpuReset(&g);
		} else {
			uint16_t vector = kind == 1 ? 0xFFFE : 0xFFFA;
			memory[vector] = 0x34; memory[vector + 1] = 0x12;
			memory[0x2000] = 0xEA;
			g.cpu.pc = 0x2000; g.cpu.s = 0xFD; g.cpu.p = 0x28;
			g.irq = kind == 1; g.nmi = kind == 2;
			printf("case %s pc=2000 a=00 x=00 y=00 s=FD p=28 irqMask=0 vector=1234\n",
				kind == 1 ? "irq_decimal" : "nmi_decimal");
			gamateCpuStep(&g);
		}
		printf("  result pc=%04X a=%02X x=%02X y=%02X s=%02X p=%02X cycles=%llu accesses=%u\n",
			g.cpu.pc, g.cpu.a, g.cpu.x, g.cpu.y, g.cpu.s, g.cpu.p,
			(unsigned long long)g.cpu.cycles, accesses);
	}
	return 0;
}
