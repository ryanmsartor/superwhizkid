/* Copyright (c) 2027 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SWK_NEO6502_PROBE_H
#define SWK_NEO6502_PROBE_H

#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

enum {
	SWK_PROBE_RESET = 0x2000,
	SWK_PROBE_COMPLETE_ADDRESS = 0x02FF,
	SWK_PROBE_COMPLETE_VALUE = 0xA5,
	SWK_PROBE_CAPACITY = 1024,
	SWK_PROBE_IRQ_TRIGGER = 0x02F0,
	SWK_PROBE_IRQ_ACK = 0x02F1,
	SWK_PROBE_NMI_TRIGGER = 0x02F2,
	SWK_PROBE_NMI_ACK = 0x02F3,
	SWK_PROBE_STRESS_ADDRESS = 0x7000
};

struct SwkProbeStress {
	uint32_t reads, writes, checkedWrites, errors;
	uint16_t firstErrorAddress;
	uint8_t firstErrorValue, firstErrorExpected;
};

static inline void swkProbeStressCheckWrite(struct SwkProbeStress *stress,
		uint16_t address, uint8_t value) {
	if (address < 0x3000 || address >= 0x3400)
		return;
	static const uint8_t masks[] = {0x00, 0x5A, 0xA5, 0x66};
	const uint8_t expected = (uint8_t)address ^ masks[(address >> 8) - 0x30];
	stress->checkedWrites++;
	if (value != expected) {
		if (!stress->errors) {
			stress->firstErrorAddress = address;
			stress->firstErrorValue = value;
			stress->firstErrorExpected = expected;
		}
		stress->errors++;
	}
}

static inline void swkProbeStressWrite(struct SwkProbeStress *stress,
		uint16_t address, uint8_t value) {
	stress->writes++;
	swkProbeStressCheckWrite(stress, address, value);
}

static inline void swkProbeStressCommitBlock(struct SwkProbeStress *stress,
		unsigned completed, unsigned writes) {
	stress->writes += writes;
	stress->reads += completed - writes;
}

static inline bool swkProbeStressTargetMet(uint32_t accesses, uint32_t elapsedUs,
		uint32_t targetHz) {
	return (uint64_t)accesses * 1000000 >= (uint64_t)targetHz * elapsedUs;
}

static inline uint64_t swkProbeStressNominalUs(const struct SwkProbeStress *stress,
		uint32_t systemHz, uint32_t divisor256) {
	/* The existing PIO program has 24 clocks per read and 25 per write, without stalls. */
	return ((uint64_t)stress->reads * 24 + (uint64_t)stress->writes * 25)
		* divisor256 * 1000000 / ((uint64_t)systemHz * 256);
}

struct SwkProbeMemoryCheck {
	uint32_t checkedBytes, errors;
	uint16_t firstErrorAddress;
	uint8_t firstErrorValue, firstErrorExpected;
};

static inline struct SwkProbeMemoryCheck swkProbeStressCheckMemory(const uint8_t *memory) {
	struct SwkProbeMemoryCheck check = {0};
	static const uint8_t masks[] = {0x00, 0x5A, 0xA5, 0x66};
	for (unsigned address = 0x3000; address < 0x3400; address++) {
		const uint8_t expected = (uint8_t)address ^ masks[(address >> 8) - 0x30];
		check.checkedBytes++;
		if (memory[address] != expected) {
			if (!check.errors) {
				check.firstErrorAddress = (uint16_t)address;
				check.firstErrorValue = memory[address];
				check.firstErrorExpected = expected;
			}
			check.errors++;
		}
	}
	return check;
}

struct SwkProbeStressPhase {
	struct SwkProbeStress stress;
	struct SwkProbeMemoryCheck memory;
	uint32_t elapsedUs, systemHz, divisor256, txStallBlocks, rxStallBlocks, txOverflowBlocks;
	uint16_t dviFrames;
	bool checked, dviEnabled, fast, core0IrqsEnabled, irqSetupFailed, ran, ioTimeout, warmupFailed;
};

static inline bool swkProbeStressMemoryVerified(const struct SwkProbeStressPhase *phase) {
	return phase->ran && phase->elapsedUs && !phase->ioTimeout && !phase->warmupFailed
		&& !phase->irqSetupFailed
		&& !phase->txOverflowBlocks
		&& phase->stress.writes >= 1024 && phase->memory.checkedBytes == 1024
		&& !phase->memory.errors;
}

static inline bool swkProbeStressVerified(const struct SwkProbeStressPhase *phase) {
	return phase->checked && swkProbeStressMemoryVerified(phase)
		&& phase->stress.checkedWrites == phase->stress.writes && !phase->stress.errors;
}

enum { SWK_PROBE_STRESS_PHASES = 4, SWK_PROBE_STRESS_LINES = 5 };

static inline void swkProbeFormatStressPhase(char *line, size_t size,
		const struct SwkProbeStressPhase *phase, unsigned phaseIndex, unsigned lineIndex) {
	const struct SwkProbeStress *stress = &phase->stress;
	const unsigned accesses = stress->reads + stress->writes;
	switch (lineIndex) {
	case 0:
		snprintf(line, size,
			"STRESS phase=%u checked=%u dvi=%u fast=%u core0_irqs=%u ran=%u warmup_failed=%u elapsed_us=%u accesses=%u reads=%u writes=%u errors=%u io_timeout=%u\r\n",
			phaseIndex, phase->checked ? 1U : 0U, phase->dviEnabled ? 1U : 0U,
			phase->fast ? 1U : 0U, phase->core0IrqsEnabled ? 1U : 0U,
			phase->ran ? 1U : 0U, phase->warmupFailed ? 1U : 0U,
			(unsigned)phase->elapsedUs, accesses, (unsigned)stress->reads,
			(unsigned)stress->writes, (unsigned)stress->errors, phase->ioTimeout ? 1U : 0U);
		break;
	case 1:
		snprintf(line, size,
			"STRESS phase=%u rate_hz=%u target_hz=2216500 target_met=%u nominal_us=%llu dvi_frames=%u\r\n",
			phaseIndex, phase->elapsedUs
				? (unsigned)((uint64_t)accesses * 1000000 / phase->elapsedUs) : 0U,
			phase->ran && phase->elapsedUs && !phase->ioTimeout && !phase->warmupFailed
				&& !phase->irqSetupFailed && !phase->txOverflowBlocks
				&& swkProbeStressTargetMet(accesses, phase->elapsedUs, 2216500) ? 1U : 0U,
			(unsigned long long)(phase->ran
				? swkProbeStressNominalUs(stress, phase->systemHz, phase->divisor256) : 0),
			(unsigned)phase->dviFrames);
		break;
	case 2:
		snprintf(line, size,
			"STRESS phase=%u clk_sys=%u divider256=%u tx_stall_blocks=%u rx_stall_blocks=%u tx_overflow_blocks=%u irq_setup_failed=%u\r\n",
			phaseIndex, (unsigned)phase->systemHz, (unsigned)phase->divisor256,
			(unsigned)phase->txStallBlocks, (unsigned)phase->rxStallBlocks,
			(unsigned)phase->txOverflowBlocks, phase->irqSetupFailed ? 1U : 0U);
		break;
	case 3:
		snprintf(line, size,
			"STRESS phase=%u checked_writes=%u verified=%u first_error=%04X actual=%02X expected=%02X\r\n",
			phaseIndex, (unsigned)stress->checkedWrites, swkProbeStressVerified(phase) ? 1U : 0U,
			(unsigned)stress->firstErrorAddress, (unsigned)stress->firstErrorValue,
			(unsigned)stress->firstErrorExpected);
		break;
	case 4:
		snprintf(line, size,
			"STRESS phase=%u checked_bytes=%u memory_errors=%u memory_verified=%u first_memory_error=%04X actual=%02X expected=%02X\r\n",
			phaseIndex, (unsigned)phase->memory.checkedBytes, (unsigned)phase->memory.errors,
			swkProbeStressMemoryVerified(phase) ? 1U : 0U,
			(unsigned)phase->memory.firstErrorAddress, (unsigned)phase->memory.firstErrorValue,
			(unsigned)phase->memory.firstErrorExpected);
		break;
	}
}

struct SwkProbeResult {
	const char *name;
	uint16_t address;
};

static const struct SwkProbeResult swkProbeResults[] = {
	{"decimal_adc", 0x0200},
	{"decimal_sbc", 0x0208},
	{"brk_decimal", 0x0210},
	{"irq_decimal", 0x0218},
	{"nmi_decimal", 0x0220}
};

/* The same purpose-written payload runs on the board and the software CPU.
 * Result bytes are A, X, Y, stacked/PHP P, handler PHP P, return PC low/high, done. */
#define SWK_PROBE_ABS(op, address) op, (address) & 0xFF, (address) >> 8
#define SWK_PROBE_SAVE(address) \
	SWK_PROBE_ABS(0x8D, address), SWK_PROBE_ABS(0x8E, (address) + 1), \
	SWK_PROBE_ABS(0x8C, (address) + 2), 0x08, 0x68, \
	SWK_PROBE_ABS(0x8D, (address) + 3), 0xA9, SWK_PROBE_COMPLETE_VALUE, \
	SWK_PROBE_ABS(0x8D, (address) + 7)
#define SWK_PROBE_HANDLER(address, ack) \
	SWK_PROBE_ABS(0x8D, address), SWK_PROBE_ABS(0x8E, (address) + 1), \
	SWK_PROBE_ABS(0x8C, (address) + 2), 0x08, 0x68, \
	SWK_PROBE_ABS(0x8D, (address) + 4), 0xBA, \
	SWK_PROBE_ABS(0xBD, 0x0101), SWK_PROBE_ABS(0x8D, (address) + 3), \
	SWK_PROBE_ABS(0xBD, 0x0102), SWK_PROBE_ABS(0x8D, (address) + 5), \
	SWK_PROBE_ABS(0xBD, 0x0103), SWK_PROBE_ABS(0x8D, (address) + 6), \
	0xA9, SWK_PROBE_COMPLETE_VALUE, SWK_PROBE_ABS(0x8D, (address) + 7), \
	0xA9, 0x00, SWK_PROBE_ABS(0x8D, ack), \
	SWK_PROBE_ABS(0xAE, (address) + 1), SWK_PROBE_ABS(0xAC, (address) + 2), \
	SWK_PROBE_ABS(0xAD, address), 0x40

static inline void swkProbeInitialise(uint8_t *memory) {
	static const uint8_t busProgram[] = {
		0xF8, 0x18, 0xA9, 0x50, 0x69, 0x50,
		0x38, 0xA9, 0x00, 0xE9, 0x01, 0xD8,
		0xA2, 0x01, 0xBD, 0xFF, 0x30,
		0xE6, 0x40, 0x4C, 0xFD, 0x20
	};
	static const uint8_t continueProgram[] = {0x4C, 0x00, 0x50};
	static const uint8_t adcProgram[] = {
		0x78, 0xD8, 0xA2, 0x12, 0xA0, 0x34, /* SEI, CLD, LDX, LDY */
		0xF8, 0x18, 0xA9, 0x50, 0x69, 0x50,
		SWK_PROBE_SAVE(0x0200), 0xD8, 0x4C, 0x00, 0x51
	};
	static const uint8_t sbcProgram[] = {
		0x78, 0xD8, 0xA2, 0x12, 0xA0, 0x34,
		0xF8, 0x38, 0xA9, 0x00, 0xE9, 0x01,
		SWK_PROBE_SAVE(0x0208), 0xD8, 0x4C, 0x00, 0x52
	};
	static const uint8_t brkProgram[] = {
		0x78, 0xA2, 0x56, 0xA0, 0x78, 0xF8, 0x38, 0xA9, 0x9A,
		0x00, 0xEA, /* BRK and its padding byte; returns to $520B. */
		0x4C, 0x00, 0x53
	};
	static const uint8_t irqProgram[] = {
		0x78, 0xA9, 0x00, 0x8D, 0xFE, 0xFF, 0xA9, 0x61, 0x8D, 0xFF, 0xFF,
		0xA2, 0x12, 0xA0, 0x34, 0xF8, 0x38, 0xA9, 0x5A, 0x58, 0xEA,
		SWK_PROBE_ABS(0x8D, SWK_PROBE_IRQ_TRIGGER),
		0xAD, 0x1F, 0x02, 0xC9, SWK_PROBE_COMPLETE_VALUE, 0xD0, 0xF9,
		0x78, 0xD8, 0x4C, 0x00, 0x54
	};
	static const uint8_t nmiProgram[] = {
		0x78, 0xA2, 0x56, 0xA0, 0x78, 0xF8, 0x38, 0xA9, 0x9A,
		SWK_PROBE_ABS(0x8D, SWK_PROBE_NMI_TRIGGER),
		0xAD, 0x27, 0x02, 0xC9, SWK_PROBE_COMPLETE_VALUE, 0xD0, 0xF9,
		0xD8, 0x4C, 0x00, 0x55
	};
	static const uint8_t brkHandler[] = {SWK_PROBE_HANDLER(0x0210, SWK_PROBE_IRQ_ACK)};
	static const uint8_t irqHandler[] = {SWK_PROBE_HANDLER(0x0218, SWK_PROBE_IRQ_ACK)};
	static const uint8_t nmiHandler[] = {SWK_PROBE_HANDLER(0x0220, SWK_PROBE_NMI_ACK)};
	static const uint8_t completeProgram[] = {
		0xA9, SWK_PROBE_COMPLETE_VALUE,
		SWK_PROBE_ABS(0x8D, SWK_PROBE_COMPLETE_ADDRESS), 0x4C, 0x00, 0x70
	};
	static const uint8_t stressProgram[] = {
		0x78, 0xD8, 0xA2, 0x00,
		0x8A, 0x9D, 0x00, 0x30, 0x49, 0x5A, 0x9D, 0x00, 0x31,
		0xBD, 0x00, 0x30, 0x49, 0xA5, 0x9D, 0x00, 0x32,
		0xBD, 0x00, 0x31, 0x49, 0x3C, 0x9D, 0x00, 0x33,
		0xE8, 0xD0, 0xE4, 0x4C, 0x04, 0x70
	};

	memset(memory, 0, 65536);
	memcpy(memory + SWK_PROBE_RESET, busProgram, sizeof(busProgram));
	memory[0x0040] = 0x7F;
	memory[0x20FD] = 0xD0;
	memory[0x20FE] = 0x01;
	memory[0x2100] = 0x6C;
	memory[0x2101] = 0xFF;
	memory[0x2102] = 0x30;
	memory[0x30FF] = 0x30;
	memory[0x3000] = 0x34;
	memory[0x3100] = 0x40;
	memcpy(memory + 0x3430, continueProgram, sizeof(continueProgram));
	memcpy(memory + 0x4030, continueProgram, sizeof(continueProgram));
	memcpy(memory + 0x5000, adcProgram, sizeof(adcProgram));
	memcpy(memory + 0x5100, sbcProgram, sizeof(sbcProgram));
	memcpy(memory + 0x5200, brkProgram, sizeof(brkProgram));
	memcpy(memory + 0x5300, irqProgram, sizeof(irqProgram));
	memcpy(memory + 0x5400, nmiProgram, sizeof(nmiProgram));
	memcpy(memory + 0x5500, completeProgram, sizeof(completeProgram));
	memcpy(memory + 0x6000, brkHandler, sizeof(brkHandler));
	memcpy(memory + 0x6100, irqHandler, sizeof(irqHandler));
	memcpy(memory + 0x6200, nmiHandler, sizeof(nmiHandler));
	memcpy(memory + SWK_PROBE_STRESS_ADDRESS, stressProgram, sizeof(stressProgram));
	memory[0xFFFA] = 0x00;
	memory[0xFFFB] = 0x62;
	memory[0xFFFC] = SWK_PROBE_RESET & 0xFF;
	memory[0xFFFD] = SWK_PROBE_RESET >> 8;
	memory[0xFFFE] = 0x00;
	memory[0xFFFF] = 0x60;
}

static inline void swkProbeFormatResult(char *line, size_t size, const uint8_t *memory,
		size_t index) {
	const struct SwkProbeResult *result = &swkProbeResults[index];
	const uint8_t *values = memory + result->address;
	if (index < 2) {
		snprintf(line, size, "RESULT %s a=%02X x=%02X y=%02X p=%02X done=%02X\r\n",
			result->name, values[0], values[1], values[2], values[3], values[7]);
	} else {
		snprintf(line, size,
			"RESULT %s a=%02X x=%02X y=%02X p=%02X handler_p=%02X return_pc=%04X done=%02X\r\n",
			result->name, values[0], values[1], values[2], values[3], values[4],
			(unsigned)((values[6] << 8) | values[5]), values[7]);
	}
}

#undef SWK_PROBE_ABS
#undef SWK_PROBE_SAVE
#undef SWK_PROBE_HANDLER
#endif
