/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "common.h"
#include "ff.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/pwm.h"
#include "hardware/sync.h"
#include "dvi.h"
#include "tusb.h"
#include "system/swk_probe.h"
#include <atomic>
#include <cstdarg>

#define PICO_NEO6502
#define CHIPS_IMPL

#include "system/wdc65C02cpu.h"
#include "sm0_memory_emulation_with_clock.pio.h"

#ifdef USBKEY_STORAGE
extern bool msc_inquiry_complete;
#endif
extern struct dvi_inst dvi0;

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
SwkProbeStressPhase stressPhases[SWK_PROBE_STRESS_PHASES];
uint pioProgramOffset;
std::atomic<bool> dviStopRequested{false}, dviStopped{false}, dviHookReady{false};
dvi_callback_t originalScanlineCallback;

void reportStatus(const char *format, ...) __attribute__((format(printf, 1, 2)));

void reportStatus(const char *format, ...) {
	char line[256];
	va_list arguments;
	va_start(arguments, format);
	vsnprintf(line, sizeof(line), format, arguments);
	va_end(arguments);
	uart_puts(uart0, line);
	CONWriteString("%s", line);
}

void configurePio() {
	memory_emulation_with_clock_program_init(pio1, 0, pioProgramOffset);
	const float pioClockDivisor = static_cast<float>(clock_get_hz(clk_sys))
		/ static_cast<float>(pioCyclesPerCpuCycle * targetCpuClock);
	pio_sm_set_clkdiv(pio1, 0, pioClockDivisor);
}

void initialisePio() {
	pioProgramOffset = pio_add_program(pio1, &memory_emulation_with_clock_program);
	configurePio();
	pio_sm_set_enabled(pio1, 0, true);
}

void __time_critical_func(probeScanlineCallback)() {
	if (!dviStopRequested.load(std::memory_order_acquire)) {
		originalScanlineCallback();
		return;
	}
	save_and_disable_interrupts();
	for (unsigned lane = 0; lane < N_TMDS_LANES; lane++)
		hw_clear_bits(&dma_hw->ch[dvi0.dma_cfg[lane].chan_ctrl].ctrl_trig,
			DMA_CH0_CTRL_TRIG_EN_BITS);
	for (unsigned lane = 0; lane < N_TMDS_LANES; lane++)
		dma_channel_abort(dvi0.dma_cfg[lane].chan_ctrl);
	for (unsigned lane = 0; lane < N_TMDS_LANES; lane++) {
		hw_clear_bits(&dma_hw->ch[dvi0.dma_cfg[lane].chan_data].ctrl_trig,
			DMA_CH0_CTRL_TRIG_EN_BITS);
		dma_channel_abort(dvi0.dma_cfg[lane].chan_data);
	}
	dvi_serialiser_enable(&dvi0.ser_cfg, false);
	bool idle = true;
	for (unsigned lane = 0; lane < N_TMDS_LANES; lane++) {
		idle &= !dma_channel_is_busy(dvi0.dma_cfg[lane].chan_ctrl)
			&& !dma_channel_is_busy(dvi0.dma_cfg[lane].chan_data);
		idle &= !(dma_hw->ch[dvi0.dma_cfg[lane].chan_ctrl].ctrl_trig
			& DMA_CH0_CTRL_TRIG_EN_BITS)
			&& !(dma_hw->ch[dvi0.dma_cfg[lane].chan_data].ctrl_trig
			& DMA_CH0_CTRL_TRIG_EN_BITS);
		idle &= !(dvi0.ser_cfg.pio->ctrl & (1u << dvi0.ser_cfg.sm_tmds[lane]));
	}
	idle &= !(pwm_hw->en & (1u << pwm_gpio_to_slice_num(dvi0.ser_cfg.pins_clk)));
	dviStopped.store(idle, std::memory_order_release);
	while (true) __wfe();
}

bool stopDvi() {
	if (!dviHookReady.load(std::memory_order_acquire)) {
		reportStatus("\r\nDVI STOP HOOK NOT READY: OFF PHASES SKIPPED\r");
		return false;
	}
	dviStopRequested.store(true, std::memory_order_release);
	const uint32_t startUs = time_us_32();
	while (!dviStopped.load(std::memory_order_acquire)) {
		if (time_us_32() - startUs >= 500000) {
			reportStatus("\r\nDVI STOP FAILED: OFF PHASES SKIPPED\r");
			return false;
		}
		tight_loop_contents();
	}
	return true;
}

void recordAccess(uint16_t address, uint8_t value, bool isWrite) {
	if (traceCount == traceCapacity) {
		traceOverflow = true;
		return;
	}
	trace[traceCount++] = {address, value, static_cast<uint8_t>(isWrite ? 1 : 0)};
}

inline bool receiveStressWord(uint32_t *word, uint32_t startUs, uint32_t limitUs) {
	unsigned waits = 0;
	while (pio_sm_is_rx_fifo_empty(pio1, 0)) {
		if (!(++waits & 255) && time_us_32() - startUs >= limitUs)
			return false;
		tight_loop_contents();
	}
	*word = pio_sm_get(pio1, 0);
	return true;
}

bool prepareStress() {
	gpio_put(_RESET_PIN, false);
	configurePio();
	memset(cpuMemory + 0x3000, 0, 0x400);
	cpuMemory[0xFFFC] = SWK_PROBE_STRESS_ADDRESS & 0xFF;
	cpuMemory[0xFFFD] = SWK_PROBE_STRESS_ADDRESS >> 8;
	sleep_us(1000);
	const uint32_t startUs = time_us_32();
	pio_sm_set_enabled(pio1, 0, true);
	for (unsigned i = 0; i < 320; i++) {
		if (i == 64) gpio_put(_RESET_PIN, true);
		uint32_t transaction;
		if (!receiveStressWord(&transaction, startUs, 100000))
			return false;
		const uint16_t address = transaction;
		if (transaction & (0x08u << 16)) {
			if (i >= 64 && address == SWK_PROBE_STRESS_ADDRESS) {
				pio_sm_set_enabled(pio1, 0, false);
				return true;
			}
			pio_sm_put_blocking(pio1, 0, cpuMemory[address]);
		} else {
			uint32_t data;
			if (!receiveStressWord(&data, startUs, 100000))
				return false;
			cpuMemory[address] = static_cast<uint8_t>(data);
		}
	}
	return false;
}

template<bool checked, bool fast>
void __attribute__((noinline)) __time_critical_func(runStress)(SwkProbeStressPhase &phase) {
	SwkProbeStress &stress = phase.stress;
	const uint32_t txStall = 1u << PIO_FDEBUG_TXSTALL_LSB;
	const uint32_t rxStall = 1u << PIO_FDEBUG_RXSTALL_LSB;
	const uint32_t txOverflow = 1u << PIO_FDEBUG_TXOVER_LSB;
	phase.systemHz = clock_get_hz(clk_sys);
	phase.divisor256 = pio1->sm[0].clkdiv >> 8;
	const uint16_t startFrame = RNDGetFrameCount();
	pio1->fdebug = txStall | rxStall | txOverflow;
	phase.ran = true;
	const uint32_t startUs = time_us_32();
	pio_sm_put(pio1, 0, cpuMemory[SWK_PROBE_STRESS_ADDRESS]);
	stress.reads++;
	pio_sm_set_enabled(pio1, 0, true);
	do {
		unsigned completed = 0, blockWrites = 0;
		for (; completed < stressBlockSize; completed++) {
			uint32_t transaction;
			if (!receiveStressWord(&transaction, startUs, stressDurationUs + 100000)) {
				phase.ioTimeout = true;
				break;
			}
			const uint16_t address = transaction;
			if (transaction & (0x08u << 16)) {
				if constexpr (fast) {
					// A new read cannot arrive before the CPU consumes its previous reply.
					pio_sm_put(pio1, 0, cpuMemory[address]);
				} else {
					pio_sm_put_blocking(pio1, 0, cpuMemory[address]);
					stress.reads++;
				}
			} else {
				uint32_t data;
				if (!receiveStressWord(&data, startUs, stressDurationUs + 100000)) {
					phase.ioTimeout = true;
					break;
				}
				const uint8_t value = data;
				cpuMemory[address] = value;
				if constexpr (fast) {
					blockWrites++;
					if constexpr (checked) swkProbeStressCheckWrite(&stress, address, value);
				} else {
					if constexpr (checked) swkProbeStressWrite(&stress, address, value);
					else stress.writes++;
				}
			}
		}
		if constexpr (fast) swkProbeStressCommitBlock(&stress, completed, blockWrites);
		const uint32_t debug = pio1->fdebug;
		phase.txStallBlocks += (debug & txStall) != 0;
		phase.rxStallBlocks += (debug & rxStall) != 0;
		phase.txOverflowBlocks += (debug & txOverflow) != 0;
		pio1->fdebug = txStall | rxStall | txOverflow;
		phase.elapsedUs = time_us_32() - startUs;
	} while (!phase.ioTimeout && phase.elapsedUs < stressDurationUs);
	pio_sm_set_enabled(pio1, 0, false);
	phase.dviFrames = static_cast<uint16_t>(RNDGetFrameCount() - startFrame);
	phase.memory = swkProbeStressCheckMemory(cpuMemory);
}

#ifdef USBKEY_STORAGE
bool checkFileResult(const char *operation, FRESULT result) {
	if (result == FR_OK)
		return true;
	reportStatus("\r\nUSB %s failed: FatFs=%u\r", operation,
		static_cast<unsigned>(result));
	return false;
}

bool writeLine(FIL *file, const char *line) {
	const UINT length = strlen(line);
	UINT written = 0;
	if (!checkFileResult("write", f_write(file, line, length, &written)))
		return false;
	if (written != length) {
		reportStatus("\r\nUSB short write: %u/%u\r\nDRIVE MAY BE FULL\r",
			static_cast<unsigned>(written), static_cast<unsigned>(length));
		return false;
	}
	return true;
}
#endif

bool writeTrace() {
	char line[256];
	uart_set_baudrate(uart0, traceTxBaud);
	snprintf(line, sizeof(line), "TRACE entries=%u overflow=%u\r\n",
		static_cast<unsigned>(traceCount), traceOverflow ? 1U : 0U);
	uart_puts(uart0, line);
	snprintf(line, sizeof(line), "probe=7 complete=%u phases=4 dvi_stopped=%u\r\n",
		captureComplete ? 1U : 0U,
		dviStopped.load(std::memory_order_acquire) ? 1U : 0U);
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
	for (unsigned phase = 0; phase < SWK_PROBE_STRESS_PHASES; phase++)
		for (unsigned i = 0; i < SWK_PROBE_STRESS_LINES; i++) {
			swkProbeFormatStressPhase(line, sizeof(line), &stressPhases[phase], phase, i);
			uart_puts(uart0, line);
		}
	uart_puts(uart0, captureComplete ? "TRACE complete\r\n" : "TRACE incomplete\r\n");

#ifndef USBKEY_STORAGE
	reportStatus("\r\nSD BUILD: USB TRACE SAVE DISABLED\r\nFLASH THE PROBE USB IMAGE\r");
	return false;
#else
	if (!tuh_inited()) {
		reportStatus("\r\nUSB HOST NOT INITIALIZED\r");
		return false;
	}
	reportStatus("\r\nWaiting for USB flash drive...\r");
	for (unsigned elapsed = 0; !msc_inquiry_complete && elapsed < usbMountWaitMs; elapsed++) {
		KBDSync();
		sleep_ms(1);
	}
	if (!msc_inquiry_complete) {
		bool deviceMounted = false;
		for (uint8_t address = 1; address <= CFG_TUH_DEVICE_MAX; address++)
			deviceMounted |= tuh_msc_mounted(address);
		reportStatus(deviceMounted
			? "\r\nUSB MSC DETECTED\r\nFAT MOUNT NOT COMPLETE AFTER 30s\r"
			: "\r\nNO USB MSC DRIVE DETECTED AFTER 30s\r");
		return false;
	}
	reportStatus("\r\nUSB FAT MOUNT READY\r");

	FIL file;
	FRESULT result = f_open(&file, traceFilename, FA_WRITE | FA_CREATE_ALWAYS);
	if (!checkFileResult("open", result))
		return false;

	snprintf(line, sizeof(line), "entries=%u overflow=%u\r\n",
		static_cast<unsigned>(traceCount), traceOverflow ? 1U : 0U);
	bool saved = writeLine(&file, line);
	snprintf(line, sizeof(line), "probe=7 complete=%u phases=4 dvi_stopped=%u\r\n",
		captureComplete ? 1U : 0U,
		dviStopped.load(std::memory_order_acquire) ? 1U : 0U);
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
	for (unsigned phase = 0; saved && phase < SWK_PROBE_STRESS_PHASES; phase++)
		for (unsigned i = 0; saved && i < SWK_PROBE_STRESS_LINES; i++) {
			swkProbeFormatStressPhase(line, sizeof(line), &stressPhases[phase], phase, i);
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
			reportStatus("\r\nPROBE INCOMPLETE: CHECK SWITCHES 2-4\r\nPARTIAL TRACE SAVED\r");
		reportStatus("\r\nTRACE SAVED TO USB\r\n%s\r\nSAFE TO POWER OFF\r\n", traceFilename);
		while (true) {
			beep(350, 3, 250);
			sleep_ms(4000);
		}
	}

	reportStatus("\r\nTRACE SAVE FAILED\r\nDO NOT POWER OFF: CHECK USB DRIVE\r\n");
	while (true) {
		beep(100, 5, 100);
		sleep_ms(1000);
	}
}
}

void __time_critical_func(CPUExecute)(void) {
	for (unsigned i = 0; i < SWK_PROBE_STRESS_PHASES; i++) {
		stressPhases[i].checked = i == 0 || i == 3;
		stressPhases[i].dviEnabled = i < 2;
		stressPhases[i].fast = true;
		stressPhases[i].core0IrqsEnabled = true;
	}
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
		reportStatus("\r\nFOUR 30s DVI ISOLATION TESTS: ABOUT 2 MINUTES\r\nHDMI OFF FOR LAST TWO TESTS\r\nWAIT FOR THREE LONG BEEPS\r");
		for (unsigned i = 0; i < SWK_PROBE_STRESS_PHASES; i++) {
			SwkProbeStressPhase &phase = stressPhases[i];
			if (i == 2 && !stopDvi())
				break;
			reportStatus("\r\nPHASE %u: checked=%u fast=%u dvi=%u core0_irqs=%u\r", i,
				phase.checked ? 1U : 0U, phase.fast ? 1U : 0U,
				phase.dviEnabled ? 1U : 0U,
				phase.core0IrqsEnabled ? 1U : 0U);
			if (!prepareStress()) {
				pio_sm_set_enabled(pio1, 0, false);
				gpio_put(_RESET_PIN, true);
				phase.warmupFailed = true;
				reportStatus("\r\nPHASE %u RESET/WARMUP FAILED: SKIPPED\r", i);
				continue;
			}
			const uint32_t interrupts = save_and_disable_interrupts();
			if (interrupts) {
				restore_interrupts(interrupts);
				phase.irqSetupFailed = true;
				reportStatus("\r\nPHASE %u CORE-0 IRQS ALREADY MASKED: SKIPPED\r", i);
				continue;
			}
			if (phase.core0IrqsEnabled) restore_interrupts(interrupts);
			if (phase.checked) runStress<true, true>(phase);
			else runStress<false, true>(phase);
			restore_interrupts(interrupts);
		}
	}
	const bool saved = writeTrace();
	signalCompletion(saved);
}

extern "C" void __real_dvi_scanbuf_main_16bpp(struct dvi_inst *inst);

extern "C" void __wrap_dvi_scanbuf_main_16bpp(struct dvi_inst *inst) {
	const uint32_t interrupts = save_and_disable_interrupts();
	originalScanlineCallback = inst->scanline_callback;
	inst->scanline_callback = probeScanlineCallback;
	dviHookReady.store(true, std::memory_order_release);
	restore_interrupts(interrupts);
	__real_dvi_scanbuf_main_16bpp(inst);
}
