/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
/* Synthetic, flat-bus instruction probes for future Neo6502 comparison. */
#include "core/gamate.h"
#include "system/swk_probe.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t memory[65536];
static unsigned accesses;
static bool firmwareMode, irqAsserted, nmiAsserted;
static bool handlersRestored[3];
static unsigned disconnectedInterrupts;
static bool stressMode, stressChecked, stressFast;
static unsigned stressTotalWrites, stressBlockAccesses, stressBlockWrites;
static struct SwkProbeStress stress;
static struct {
	uint16_t address;
	uint8_t value;
	bool write;
} firmwareTrace[SWK_PROBE_CAPACITY];

static void recordAccess(uint16_t address, uint8_t value, bool write) {
	if (stressMode) {
		if (write) stressTotalWrites++;
		if (stressFast) {
			if (write) {
				stressBlockWrites++;
				if (stressChecked) swkProbeStressCheckWrite(&stress, address, value);
			}
			if (++stressBlockAccesses == 4096) {
				swkProbeStressCommitBlock(&stress, stressBlockAccesses, stressBlockWrites);
				stressBlockAccesses = stressBlockWrites = 0;
			}
		} else if (write) {
			if (stressChecked) swkProbeStressWrite(&stress, address, value);
			else stress.writes++;
		}
		else stress.reads++;
	} else if (firmwareMode) {
		if (accesses < SWK_PROBE_CAPACITY) {
			firmwareTrace[accesses].address = address;
			firmwareTrace[accesses].value = value;
			firmwareTrace[accesses].write = write;
		}
	} else {
		printf("  %u %c %04X %02X\n", accesses, write ? 'W' : 'R', address, value);
	}
	accesses++;
}

uint8_t gamateRead(struct Gamate* g, uint16_t address) {
	(void)g;
	uint8_t value = memory[address];
	recordAccess(address, value, false);
	return value;
}
void gamateWrite(struct Gamate* g, uint16_t address, uint8_t value) {
	recordAccess(address, value, true);
	memory[address] = value;
	if (firmwareMode) {
		switch (address) {
		case SWK_PROBE_IRQ_TRIGGER:
			if (value && !(disconnectedInterrupts & 1)) irqAsserted = true;
			break;
		case SWK_PROBE_IRQ_ACK:
			irqAsserted = false;
			break;
		case SWK_PROBE_NMI_TRIGGER:
			if (value && !(disconnectedInterrupts & 2)) {
				if (!nmiAsserted) g->nmi = true;
				nmiAsserted = true;
			}
			break;
		case SWK_PROBE_NMI_ACK:
			nmiAsserted = false;
			break;
		}
	}
}
uint8_t gamatePeek(const struct Gamate* g, uint16_t address) { (void)g; return memory[address]; }
void gamateTraceRecord(struct Gamate* g, const struct GamateTraceEntry* e) { (void)g; (void)e; }
uint8_t gamateDisassemble(const struct Gamate* g, uint16_t address, char* out, size_t size,
		GamateDisassemblyLabelCallback callback, void* context) {
	(void)g; (void)address; (void)out; (void)size; (void)callback; (void)context; return 0;
}
struct Probe { const char* name; uint16_t pc; uint8_t op, lo, hi, a, x, p; uint16_t dataAddress; uint8_t data; };

static bool runFirmware(unsigned disconnected, bool print) {
	struct Gamate g;
	memset(&g, 0, sizeof(g));
	swkProbeInitialise(memory);
	firmwareMode = true;
	disconnectedInterrupts = disconnected;
	irqAsserted = nmiAsserted = false;
	memset(handlersRestored, 0, sizeof(handlersRestored));
	accesses = 0;
	gamateCpuReset(&g);
	while (memory[SWK_PROBE_COMPLETE_ADDRESS] != SWK_PROBE_COMPLETE_VALUE
			&& accesses < SWK_PROBE_CAPACITY) {
		g.irq = irqAsserted;
		const uint16_t instructionAddress = g.cpu.pc;
		gamateCpuStep(&g);
		if (instructionAddress >= 0x6000 && instructionAddress < 0x6300
				&& memory[instructionAddress] == 0x40) {
			const unsigned index = (instructionAddress - 0x6000) >> 8;
			const uint8_t *result = memory + swkProbeResults[index + 2].address;
			handlersRestored[index] = g.cpu.a == result[0] && g.cpu.x == result[1]
				&& g.cpu.y == result[2] && g.cpu.p == (result[3] & ~0x10)
				&& g.cpu.pc == ((result[6] << 8) | result[5]) && g.cpu.s == 0xFD;
		}
	}
	const bool complete = memory[SWK_PROBE_COMPLETE_ADDRESS] == SWK_PROBE_COMPLETE_VALUE;
	if (print) {
		const unsigned count = accesses < SWK_PROBE_CAPACITY ? accesses : SWK_PROBE_CAPACITY;
		printf("entries=%u overflow=%u\nprobe=2 complete=%u\n", count,
			accesses > SWK_PROBE_CAPACITY || !complete ? 1U : 0U, complete ? 1U : 0U);
		for (unsigned i = 0; i < count; i++)
			printf("%04X %c %02X\n", firmwareTrace[i].address,
				firmwareTrace[i].write ? 'W' : 'R', firmwareTrace[i].value);
		char line[128];
		for (size_t i = 0; i < sizeof(swkProbeResults) / sizeof(swkProbeResults[0]); i++) {
			swkProbeFormatResult(line, sizeof(line), memory, i);
			fputs(line, stdout);
		}
	}
	return complete;
}

static void testFirmware(void) {
	assert(runFirmware(0, false));
	assert(accesses < SWK_PROBE_CAPACITY);
	static const uint8_t expected[][8] = {
		{0x00, 0x12, 0x34, 0xFD, 0x00, 0x00, 0x00, 0xA5},
		{0x99, 0x12, 0x34, 0xBC, 0x00, 0x00, 0x00, 0xA5},
		{0x9A, 0x56, 0x78, 0xBD, 0xBD, 0x0B, 0x52, 0xA5},
		{0x5A, 0x12, 0x34, 0x29, 0x3D, 0x18, 0x53, 0xA5},
		{0x9A, 0x56, 0x78, 0xAD, 0xBD, 0x0C, 0x54, 0xA5}
	};
	for (size_t i = 0; i < sizeof(expected) / sizeof(expected[0]); i++)
		assert(memcmp(memory + swkProbeResults[i].address, expected[i], sizeof(expected[i])) == 0);
	assert(!irqAsserted && !nmiAsserted);
	assert(handlersRestored[0] && handlersRestored[1] && handlersRestored[2]);
	char line[128];
	swkProbeFormatResult(line, sizeof(line), memory, 3);
	assert(strcmp(line, "RESULT irq_decimal a=5A x=12 y=34 p=29 handler_p=3D return_pc=5318 done=A5\r\n") == 0);
	assert(!runFirmware(1, false));
	assert(accesses >= SWK_PROBE_CAPACITY && memory[0x0217] == 0xA5 && memory[0x021F] == 0);
	assert(!runFirmware(2, false));
	assert(accesses >= SWK_PROBE_CAPACITY && memory[0x021F] == 0xA5 && memory[0x0227] == 0);
	puts("Shared probe payload: CPU results, interrupt handlers, and disconnected-line bounds pass");
}

static void runStress(bool print, bool checked, bool fast) {
	struct Gamate g;
	memset(&g, 0, sizeof(g));
	memset(&stress, 0, sizeof(stress));
	swkProbeInitialise(memory);
	stressMode = true;
	stressChecked = checked;
	stressFast = fast;
	stressTotalWrites = stressBlockAccesses = stressBlockWrites = 0;
	firmwareMode = false;
	accesses = 0;
	g.cpu.pc = SWK_PROBE_STRESS_ADDRESS;
	g.cpu.s = 0xFD;
	g.cpu.p = 0x24;
	g.cpu.irqMask = true;
	while (stressTotalWrites < 4096 && accesses < 100000)
		gamateCpuStep(&g);
	if (fast) swkProbeStressCommitBlock(&stress, stressBlockAccesses, stressBlockWrites);
	stressMode = false;
	assert(stress.writes == 4096 && stress.checkedWrites == (checked ? stress.writes : 0)
		&& !stress.errors);
	assert(stress.reads > stress.writes);
	static const uint8_t masks[] = {0x00, 0x5A, 0xA5, 0x66};
	for (unsigned page = 0; page < 4; page++)
		for (unsigned i = 0; i < 256; i++)
			assert(memory[0x3000 + page * 256 + i] == (i ^ masks[page]));
	if (print)
		printf("STRESS software accesses=%u reads=%u writes=%u checked_writes=%u errors=%u\n",
			accesses, stress.reads, stress.writes, stress.checkedWrites, stress.errors);
}

static void testStress(void) {
	runStress(false, true, false);
	const unsigned baselineAccesses = accesses, baselineReads = stress.reads;
	runStress(false, true, true);
	assert(accesses == baselineAccesses && stress.reads == baselineReads);
	assert(stressBlockAccesses > 0 && stressBlockAccesses < 4096);
	struct SwkProbeMemoryCheck check = swkProbeStressCheckMemory(memory);
	assert(check.checkedBytes == 1024 && !check.errors);
	memory[0x3100] = 0;
	check = swkProbeStressCheckMemory(memory);
	assert(check.checkedBytes == 1024 && check.errors == 1);
	assert(check.firstErrorAddress == 0x3100 && check.firstErrorValue == 0
		&& check.firstErrorExpected == 0x5A);
	runStress(false, false, true);
	assert(accesses == baselineAccesses && stress.reads == baselineReads);
	struct SwkProbeStressPhase phase = {
		.stress = stress, .memory = swkProbeStressCheckMemory(memory),
		.elapsedUs = 1000000, .systemHz = 252000000, .divisor256 = 1213,
		.dviEnabled = true, .core0IrqsEnabled = true, .ran = true
	};
	assert(swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	char line[256];
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 1, 0);
	assert(strstr(line, "STRESS phase=1 checked=0 dvi=1 fast=0 core0_irqs=1 ran=1 warmup_failed=0 "));
	phase.fast = true;
	phase.core0IrqsEnabled = false;
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 2, 0);
	assert(strstr(line, "STRESS phase=2 checked=0 dvi=1 fast=1 core0_irqs=0 ran=1 warmup_failed=0 "));
	assert(swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	phase.dviEnabled = false;
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 2, 0);
	assert(strstr(line, "STRESS phase=2 checked=0 dvi=0 fast=1 core0_irqs=0 ran=1 warmup_failed=0 "));
	phase.dviEnabled = true;
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 1, 3);
	assert(strstr(line, "checked_writes=0 verified=0 "));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 1, 4);
	assert(strstr(line, "checked_bytes=1024 memory_errors=0 memory_verified=1 "));
	phase.checked = true;
	assert(!swkProbeStressVerified(&phase));
	phase.stress.checkedWrites = phase.stress.writes;
	assert(swkProbeStressVerified(&phase));
	phase.memory.errors = 1;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	phase.memory.errors = 0;
	phase.warmupFailed = true;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	phase.warmupFailed = false;
	phase.stress.reads = 2216500 - phase.stress.writes;
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 1);
	assert(strstr(line, "target_met=1 "));
	phase.irqSetupFailed = true;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 1);
	assert(strstr(line, "target_met=0 "));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 2);
	assert(strstr(line, "irq_setup_failed=1\r\n"));
	phase.irqSetupFailed = false;
	assert(swkProbeStressMemoryVerified(&phase) && swkProbeStressVerified(&phase));
	phase.txOverflowBlocks = 1;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 1);
	assert(strstr(line, "target_met=0 "));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 2);
	assert(strstr(line, "tx_overflow_blocks=1 irq_setup_failed=0\r\n"));
	phase.txOverflowBlocks = 0;
	phase.ioTimeout = true;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 1);
	assert(strstr(line, "target_met=0 "));
	phase.ioTimeout = false;
	phase.elapsedUs = 0;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	swkProbeFormatStressPhase(line, sizeof(line), &phase, 0, 1);
	assert(strstr(line, "rate_hz=0 ") && strstr(line, "target_met=0 "));
	phase.elapsedUs = 1000000;
	phase.ran = false;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	phase.ran = true;
	phase.stress.writes = 0;
	assert(!swkProbeStressMemoryVerified(&phase) && !swkProbeStressVerified(&phase));
	struct SwkProbeStress faulty = {0};
	swkProbeStressWrite(&faulty, 0x30FF, 0xFF);
	swkProbeStressWrite(&faulty, 0x3100, 0x00);
	swkProbeStressWrite(&faulty, 0x3200, 0x00);
	assert(faulty.checkedWrites == 3 && faulty.errors == 2);
	assert(faulty.firstErrorAddress == 0x3100 && faulty.firstErrorValue == 0
		&& faulty.firstErrorExpected == 0x5A);
	assert(swkProbeStressTargetMet(2216500, 1000000, 2216500));
	assert(!swkProbeStressTargetMet(2216499, 1000000, 2216500));
	assert(!swkProbeStressTargetMet(2216500, 1000001, 2216500));
	struct SwkProbeStress sample = {.reads = 1, .writes = 1};
	assert(swkProbeStressNominalUs(&sample, 24500000, 256) == 2);
	puts("Stress payload: baseline/fast counts, checked/lean patterns, memory checks, overflow rejection, and rate threshold pass");
}

int main(int argc, char **argv) {
	if (argc == 2 && strcmp(argv[1], "--firmware") == 0) {
		if (runFirmware(0, true)) return 0;
		fprintf(stderr, "probe did not complete within the capture limit\n");
		return 1;
	}
	if (argc == 2 && strcmp(argv[1], "--firmware-test") == 0) {
		testFirmware();
		return 0;
	}
	if (argc == 2 && strcmp(argv[1], "--stress") == 0) {
		runStress(true, true, false);
		return 0;
	}
	if (argc == 2 && strcmp(argv[1], "--stress-test") == 0) {
		testStress();
		return 0;
	}
	if (argc != 1) {
		fprintf(stderr, "usage: neo6502-cpu-reference [--firmware | --firmware-test | --stress | --stress-test]\n");
		return 1;
	}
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
