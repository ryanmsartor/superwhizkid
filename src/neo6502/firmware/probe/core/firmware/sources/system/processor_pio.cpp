/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "common.h"

#define PICO_NEO6502
#define CHIPS_IMPL

#include "system/wdc65C02cpu.h"
#include "sm0_memory_emulation_with_clock.pio.h"

namespace {
constexpr uint16_t resetAddress = 0x2000;
constexpr uint16_t traceCompleteAddress = 0x02FF;
constexpr uint8_t traceCompleteValue = 0xA5;
constexpr size_t traceCapacity = 512;
constexpr float pioClockDivisor = 2.25F;
constexpr unsigned traceTxBaud = 115200;
constexpr uint8_t completionProgram[] = {
	0xA9, traceCompleteValue,
	0x8D, traceCompleteAddress & 0xFF, traceCompleteAddress >> 8,
	0x4C, 0x30, 0x40
};

struct TraceEntry {
	uint16_t address;
	uint8_t value;
	uint8_t flags;
};

TraceEntry trace[traceCapacity];
size_t traceCount;
bool traceOverflow;

static const uint8_t probeProgram[] = {
	0xF8,                         /* SED */
	0x18, 0xA9, 0x50, 0x69, 0x50, /* decimal ADC */
	0x38, 0xA9, 0x00, 0xE9, 0x01, /* decimal SBC */
	0xD8,                         /* CLD */
	0xA2, 0x01, 0xBD, 0xFF, 0x30, /* indexed page crossing */
	0xE6, 0x40,                   /* zero-page RMW */
	0x4C, 0xFD, 0x20
};

void initialiseMemory() {
	memset(cpuMemory, 0, MEMORY_SIZE);
	memcpy(cpuMemory + resetAddress, probeProgram, sizeof(probeProgram));
	cpuMemory[0x0040] = 0x7F;

	cpuMemory[0x20FD] = 0xD0;
	cpuMemory[0x20FE] = 0x01;
	cpuMemory[0x2100] = 0x6C;
	cpuMemory[0x2101] = 0xFF;
	cpuMemory[0x2102] = 0x30;
	cpuMemory[0x30FF] = 0x30;
	cpuMemory[0x3000] = 0x34;
	cpuMemory[0x3100] = 0x40;
	memcpy(cpuMemory + 0x3430, completionProgram, sizeof(completionProgram));
	memcpy(cpuMemory + 0x4030, completionProgram, sizeof(completionProgram));
	cpuMemory[0xFFFC] = resetAddress & 0xFF;
	cpuMemory[0xFFFD] = resetAddress >> 8;
}

void initialisePio() {
	const uint offset = pio_add_program(pio1, &memory_emulation_with_clock_program);
	memory_emulation_with_clock_program_init(pio1, 0, offset);
	pio_sm_set_clkdiv(pio1, 0, pioClockDivisor);
	pio_sm_set_enabled(pio1, 0, true);
}

void recordAccess(uint16_t address, uint8_t value, bool isWrite) {
	if (traceCount == traceCapacity) {
		traceOverflow = true;
		return;
	}
	trace[traceCount++] = {address, value, static_cast<uint8_t>(isWrite ? 1 : 0)};
}

void writeTrace() {
	char line[32];
	uart_set_baudrate(uart0, traceTxBaud);
	snprintf(line, sizeof(line), "TRACE entries=%u overflow=%u\r\n",
		static_cast<unsigned>(traceCount), traceOverflow ? 1U : 0U);
	uart_puts(uart0, line);
	for (size_t i = 0; i < traceCount; i++) {
		snprintf(line, sizeof(line), "%04X %c %02X\r\n",
			static_cast<unsigned>(trace[i].address),
			trace[i].flags ? 'W' : 'R',
			static_cast<unsigned>(trace[i].value));
		uart_puts(uart0, line);
	}
	uart_puts(uart0, "TRACE complete\r\n");
}
}

void __time_critical_func(CPUExecute)(void) {
	initialiseMemory();
	wdc65C02cpu_init();
	initialisePio();
	wdc65C02cpu_reset();

	bool complete = false;
	while (!complete) {
		union {
			uint32_t value;
			struct {
				uint16_t address;
				uint8_t flags;
			} data;
		} transaction;

		transaction.value = pio_sm_get_blocking(pio1, 0);
		if (transaction.data.flags & 0x08) {
			const uint8_t value = cpuMemory[transaction.data.address];
			recordAccess(transaction.data.address, value, false);
			pio_sm_put_blocking(pio1, 0, value);
		} else {
			const uint8_t value = pio_sm_get_blocking(pio1, 0);
			recordAccess(transaction.data.address, value, true);
			cpuMemory[transaction.data.address] = value;
			complete = transaction.data.address == traceCompleteAddress
				&& value == traceCompleteValue;
		}
	}

	pio_sm_set_enabled(pio1, 0, false);
	writeTrace();
}
