/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "common.h"
#include "ff.h"
#include "hardware/clocks.h"
#include "hardware/pwm.h"
#include "tusb.h"
#include "system/swk_probe.h"

#define PICO_NEO6502
#define CHIPS_IMPL

#include "system/wdc65C02cpu.h"
#include "sm0_memory_emulation_with_clock.pio.h"

#ifdef USBKEY_STORAGE
extern bool msc_inquiry_complete;
#endif

namespace {
constexpr size_t traceCapacity = SWK_PROBE_CAPACITY;
constexpr uint32_t targetCpuClock = 2216500;
constexpr uint32_t pioCyclesPerCpuCycle = 24;
constexpr unsigned traceTxBaud = 115200;
constexpr unsigned usbMountWaitMs = 30000;
constexpr uint speakerPin = 20;
constexpr char traceFilename[] = "0:/SWK-NEO6502-TRACE.TXT";

struct TraceEntry {
	uint16_t address;
	uint8_t value;
	uint8_t flags;
};

TraceEntry trace[traceCapacity];
size_t traceCount;
bool traceOverflow;
bool captureComplete;

void initialisePio() {
	const uint offset = pio_add_program(pio1, &memory_emulation_with_clock_program);
	memory_emulation_with_clock_program_init(pio1, 0, offset);
	const float pioClockDivisor = static_cast<float>(clock_get_hz(clk_sys))
		/ static_cast<float>(pioCyclesPerCpuCycle * targetCpuClock);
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

#ifdef USBKEY_STORAGE
bool checkFileResult(const char *operation, FRESULT result) {
	if (result == FR_OK)
		return true;
	CONWriteString("\r\nUSB %s failed: FatFs=%u\r", operation,
		static_cast<unsigned>(result));
	return false;
}

bool writeLine(FIL *file, const char *line) {
	const UINT length = strlen(line);
	UINT written = 0;
	if (!checkFileResult("write", f_write(file, line, length, &written)))
		return false;
	if (written != length) {
		CONWriteString("\r\nUSB short write: %u/%u\r\nDRIVE MAY BE FULL\r",
			static_cast<unsigned>(written), static_cast<unsigned>(length));
		return false;
	}
	return true;
}
#endif

bool writeTrace() {
	char line[128];
	uart_set_baudrate(uart0, traceTxBaud);
	snprintf(line, sizeof(line), "TRACE entries=%u overflow=%u\r\n",
		static_cast<unsigned>(traceCount), traceOverflow ? 1U : 0U);
	uart_puts(uart0, line);
	snprintf(line, sizeof(line), "probe=2 complete=%u\r\n", captureComplete ? 1U : 0U);
	uart_puts(uart0, line);
	for (size_t i = 0; i < traceCount; i++) {
		snprintf(line, sizeof(line), "%04X %c %02X\r\n",
			static_cast<unsigned>(trace[i].address),
			trace[i].flags ? 'W' : 'R',
			static_cast<unsigned>(trace[i].value));
		uart_puts(uart0, line);
	}
	for (size_t i = 0; i < sizeof(swkProbeResults) / sizeof(swkProbeResults[0]); i++) {
		swkProbeFormatResult(line, sizeof(line), cpuMemory, i);
		uart_puts(uart0, line);
	}
	uart_puts(uart0, captureComplete ? "TRACE complete\r\n" : "TRACE incomplete\r\n");

#ifndef USBKEY_STORAGE
	CONWriteString("\r\nSD BUILD: USB TRACE SAVE DISABLED\r\nFLASH THE PROBE USB IMAGE\r");
	return false;
#else
	if (!tuh_inited()) {
		CONWriteString("\r\nUSB HOST NOT INITIALIZED\r");
		return false;
	}
	CONWriteString("\r\nWaiting for USB flash drive...\r");
	for (unsigned elapsed = 0; !msc_inquiry_complete && elapsed < usbMountWaitMs; elapsed++) {
		KBDSync();
		sleep_ms(1);
	}
	if (!msc_inquiry_complete) {
		bool deviceMounted = false;
		for (uint8_t address = 1; address <= CFG_TUH_DEVICE_MAX; address++)
			deviceMounted |= tuh_msc_mounted(address);
		CONWriteString(deviceMounted
			? "\r\nUSB MSC DETECTED\r\nFAT MOUNT NOT COMPLETE AFTER 30s\r"
			: "\r\nNO USB MSC DRIVE DETECTED AFTER 30s\r");
		return false;
	}
	CONWriteString("\r\nUSB FAT MOUNT READY\r");

	FIL file;
	FRESULT result = f_open(&file, traceFilename, FA_WRITE | FA_CREATE_ALWAYS);
	if (!checkFileResult("open", result))
		return false;

	snprintf(line, sizeof(line), "entries=%u overflow=%u\r\n",
		static_cast<unsigned>(traceCount), traceOverflow ? 1U : 0U);
	bool saved = writeLine(&file, line);
	snprintf(line, sizeof(line), "probe=2 complete=%u\r\n", captureComplete ? 1U : 0U);
	if (saved)
		saved = writeLine(&file, line);

	for (size_t i = 0; saved && i < traceCount; i++) {
		snprintf(line, sizeof(line), "%04X %c %02X\r\n",
			static_cast<unsigned>(trace[i].address),
			trace[i].flags ? 'W' : 'R',
			static_cast<unsigned>(trace[i].value));
		saved = writeLine(&file, line);
	}
	for (size_t i = 0; saved && i < sizeof(swkProbeResults) / sizeof(swkProbeResults[0]); i++) {
		swkProbeFormatResult(line, sizeof(line), cpuMemory, i);
		saved = writeLine(&file, line);
	}

	if (!checkFileResult("sync", f_sync(&file)))
		saved = false;
	if (!checkFileResult("close", f_close(&file)))
		saved = false;
	return saved;
#endif
}

void setSpeaker(bool on) {
	gpio_put(speakerPin, on);
}

void beep(unsigned durationMs, unsigned count, unsigned gapMs) {
	for (unsigned i = 0; i < count; i++) {
		for (unsigned t = 0; t < durationMs; t++) {
			setSpeaker(true);
			sleep_us(500);
			setSpeaker(false);
			sleep_us(500);
		}
		sleep_ms(gapMs);
	}
}

void signalCompletion(bool saved) {
	const uint slice = pwm_gpio_to_slice_num(speakerPin);
	pwm_set_irq_enabled(slice, false);
	pwm_set_enabled(slice, false);
	gpio_set_function(speakerPin, GPIO_FUNC_SIO);
	gpio_set_dir(speakerPin, GPIO_OUT);
	setSpeaker(false);

	if (saved) {
		if (!captureComplete)
			CONWriteString("\r\nPROBE INCOMPLETE: CHECK SWITCHES 2-4\r\nPARTIAL TRACE SAVED\r");
		CONWriteString("\r\nTRACE SAVED TO USB\r\n%s\r\nSAFE TO POWER OFF\r\n", traceFilename);
		while (true) {
			beep(350, 3, 250);
			sleep_ms(4000);
		}
	}

	CONWriteString("\r\nTRACE SAVE FAILED\r\nDO NOT POWER OFF: CHECK USB DRIVE\r\n");
	while (true) {
		beep(100, 5, 100);
		sleep_ms(1000);
	}
}
}

void __time_critical_func(CPUExecute)(void) {
	swkProbeInitialise(cpuMemory);
	wdc65C02cpu_init();
	initialisePio();
	wdc65C02cpu_reset();

	while (!captureComplete && traceCount < traceCapacity) {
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
			switch (transaction.data.address) {
			case SWK_PROBE_IRQ_TRIGGER:
				if (value) gpio_put(_IRQ_PIN, false);
				break;
			case SWK_PROBE_IRQ_ACK:
				gpio_put(_IRQ_PIN, true);
				break;
			case SWK_PROBE_NMI_TRIGGER:
				if (value) gpio_put(_NMI_PIN, false);
				break;
			case SWK_PROBE_NMI_ACK:
				gpio_put(_NMI_PIN, true);
				break;
			}
			captureComplete = transaction.data.address == SWK_PROBE_COMPLETE_ADDRESS
				&& value == SWK_PROBE_COMPLETE_VALUE;
		}
	}

	pio_sm_set_enabled(pio1, 0, false);
	gpio_put(_IRQ_PIN, true);
	gpio_put(_NMI_PIN, true);
	traceOverflow = !captureComplete && traceCount == traceCapacity;
	const bool saved = writeTrace();
	signalCompletion(saved);
}
