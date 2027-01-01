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
constexpr uint32_t stressDurationUs = 30000000;
constexpr unsigned stressBlockSize = 4096;
SwkProbeStress stress;
bool stressRan;
bool stressIoTimeout;
uint32_t stressElapsedUs, stressSystemHz, stressDivisor256;
uint32_t stressTxStallBlocks, stressRxStallBlocks;
uint16_t stressDviFrames;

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

inline bool receiveStressWord(uint32_t *word, uint32_t startUs) {
	unsigned waits = 0;
	while (pio_sm_is_rx_fifo_empty(pio1, 0)) {
		if (!(++waits & 255) && time_us_32() - startUs >= stressDurationUs + 100000)
			return false;
		tight_loop_contents();
	}
	*word = pio_sm_get(pio1, 0);
	return true;
}

void __time_critical_func(runStress)() {
	const uint32_t txStall = 1u << PIO_FDEBUG_TXSTALL_LSB;
	const uint32_t rxStall = 1u << PIO_FDEBUG_RXSTALL_LSB;
	stressSystemHz = clock_get_hz(clk_sys);
	stressDivisor256 = pio1->sm[0].clkdiv >> 8;
	const uint16_t startFrame = RNDGetFrameCount();
	pio1->fdebug = txStall | rxStall;
	stressRan = true;
	const uint32_t startUs = time_us_32();
	pio_sm_set_enabled(pio1, 0, true);
	do {
		for (unsigned i = 0; i < stressBlockSize; i++) {
			uint32_t transaction;
			if (!receiveStressWord(&transaction, startUs)) {
				stressIoTimeout = true;
				break;
			}
			const uint16_t address = transaction;
			if (transaction & (0x08u << 16)) {
				pio_sm_put_blocking(pio1, 0, cpuMemory[address]);
				stress.reads++;
			} else {
				uint32_t data;
				if (!receiveStressWord(&data, startUs)) {
					stressIoTimeout = true;
					break;
				}
				const uint8_t value = data;
				cpuMemory[address] = value;
				swkProbeStressWrite(&stress, address, value);
			}
		}
		const uint32_t debug = pio1->fdebug;
		stressTxStallBlocks += (debug & txStall) != 0;
		stressRxStallBlocks += (debug & rxStall) != 0;
		pio1->fdebug = txStall | rxStall;
		stressElapsedUs = time_us_32() - startUs;
	} while (!stressIoTimeout && stressElapsedUs < stressDurationUs);
	pio_sm_set_enabled(pio1, 0, false);
	stressDviFrames = static_cast<uint16_t>(RNDGetFrameCount() - startFrame);
}

void formatStressLine(char *line, size_t size, unsigned index) {
	const uint32_t accesses = stress.reads + stress.writes;
	switch (index) {
	case 0:
		snprintf(line, size, "STRESS ran=%u elapsed_us=%u accesses=%u reads=%u writes=%u errors=%u io_timeout=%u\r\n",
			stressRan ? 1U : 0U, static_cast<unsigned>(stressElapsedUs),
			static_cast<unsigned>(accesses), static_cast<unsigned>(stress.reads),
			static_cast<unsigned>(stress.writes), static_cast<unsigned>(stress.errors),
			stressIoTimeout ? 1U : 0U);
		break;
	case 1:
		snprintf(line, size, "STRESS rate_hz=%u target_hz=%u target_met=%u nominal_us=%llu dvi_frames=%u\r\n",
			stressElapsedUs ? static_cast<unsigned>((uint64_t)accesses * 1000000 / stressElapsedUs) : 0U,
			static_cast<unsigned>(targetCpuClock),
			stressRan && swkProbeStressTargetMet(accesses, stressElapsedUs, targetCpuClock) ? 1U : 0U,
			static_cast<unsigned long long>(stressRan
				? swkProbeStressNominalUs(&stress, stressSystemHz, stressDivisor256) : 0),
			static_cast<unsigned>(stressDviFrames));
		break;
	case 2:
		snprintf(line, size, "STRESS clk_sys=%u divider256=%u tx_stall_blocks=%u rx_stall_blocks=%u\r\n",
			static_cast<unsigned>(stressSystemHz), static_cast<unsigned>(stressDivisor256),
			static_cast<unsigned>(stressTxStallBlocks), static_cast<unsigned>(stressRxStallBlocks));
		break;
	case 3:
		snprintf(line, size, "STRESS checked_writes=%u verified=%u first_error=%04X actual=%02X expected=%02X\r\n",
			static_cast<unsigned>(stress.checkedWrites),
			stressRan && !stressIoTimeout && stress.writes
				&& stress.checkedWrites == stress.writes && !stress.errors ? 1U : 0U,
			static_cast<unsigned>(stress.firstErrorAddress), static_cast<unsigned>(stress.firstErrorValue),
			static_cast<unsigned>(stress.firstErrorExpected));
		break;
	}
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
	snprintf(line, sizeof(line), "probe=3 complete=%u\r\n", captureComplete ? 1U : 0U);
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
	for (unsigned i = 0; i < 4; i++) {
		formatStressLine(line, sizeof(line), i);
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
	snprintf(line, sizeof(line), "probe=3 complete=%u\r\n", captureComplete ? 1U : 0U);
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
	for (unsigned i = 0; saved && i < 4; i++) {
		formatStressLine(line, sizeof(line), i);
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
	if (captureComplete) {
		CONWriteString("\r\nRunning 30s checked bus/DVI test...\r");
		runStress();
		CONWriteString("\r\nBUS/DVI TEST FINISHED\r\nrate=%u Hz errors=%u frames=%u\r",
			static_cast<unsigned>((uint64_t)(stress.reads + stress.writes) * 1000000 / stressElapsedUs),
			static_cast<unsigned>(stress.errors), static_cast<unsigned>(stressDviFrames));
	}
	const bool saved = writeTrace();
	signalCompletion(saved);
}
