/* Copyright (c) 2026 Ry
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "common.h"
#include "system/processor.h"
#include "system/tick.h"
#include "hardware/watchdog.h"

namespace {
constexpr unsigned baudRate = 115200;
constexpr unsigned uartTxPin = 28;
constexpr unsigned uartRxPin = 29;
}

void ResetSystem(void) {
	watchdog_enable(1, true);
	while (true) tight_loop_contents();
}

void FDBWrite(uint8_t c) {
	uart_putc_raw(uart0, c);
}

int main() {
	stdio_init_all();
	uart_init(uart0, baudRate);
	gpio_set_function(uartTxPin, GPIO_FUNC_UART);
	gpio_set_function(uartRxPin, GPIO_FUNC_UART);
	uart_puts(uart0, "\r\nSWK Neo6502 revision-B probe\r\n");

	DSPReset();
	THWStart();
#ifdef USBKEY_STORAGE
	CONWriteString("\r\nSWK PROBE 5: USB / BUS LOOP TESTS\r");
#else
	CONWriteString("\r\nSWK PROBE 5: SD COMPATIBILITY BUILD\r");
#endif
	CONWriteString("\r\nRunning revision-B bus probe...\r");
	CPUExecute();
	while (true) tight_loop_contents();
}
