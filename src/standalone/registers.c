/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "registers.h"
#include "terminus-font.h"

#include <stdio.h>

static void setColor(SDL_Renderer* renderer, Uint8 red, Uint8 green, Uint8 blue) {
	SDL_SetRenderDrawColor(renderer, red, green, blue, 255);
}

static const char* mapperName(enum GamateMapper mapper) {
	switch (mapper) {
	case GAMATE_MAPPER_BANKED: return "BANKED";
	case GAMATE_MAPPER_4IN1: return "4-IN-1";
	default: return "PLAIN";
	}
}

static void drawPanel(SDL_Renderer* renderer, SDL_Rect panel, const char* title) {
	setColor(renderer, 27, 32, 41);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 87, 99, 116);
	SDL_RenderDrawRect(renderer, &panel);
	SDL_Rect heading = { panel.x + 1, panel.y + 1, panel.w - 2, 21 };
	setColor(renderer, 31, 37, 48);
	SDL_RenderFillRect(renderer, &heading);
	standaloneTerminusFontDrawText(renderer, title, panel.x + 8, panel.y + 3,
		true, 241, 244, 249);
	SDL_Rect divider = { panel.x + 1, panel.y + 22, panel.w - 2, 1 };
	setColor(renderer, 87, 99, 116);
	SDL_RenderFillRect(renderer, &divider);
}

static void drawLines(SDL_Renderer* renderer, SDL_Rect panel, const char lines[][112],
	unsigned count) {
	int y = panel.y + 25;
	for (unsigned i = 0; i < count; ++i)
		standaloneTerminusFontDrawText(renderer, lines[i], panel.x + 8,
			y + (int) i * 17, false, 224, 230, 238);
}

void standaloneRegistersDrawSystem(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel) {
	if (panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	struct GamatePeripheralState state;
	gamateGetPeripheralState(gamate, &state);
	char lines[8][112];
	snprintf(lines[0], sizeof(lines[0]), "CPU PC:%04X A:%02X X:%02X Y:%02X S:%02X P:%02X",
		gamate->cpu.pc, gamate->cpu.a, gamate->cpu.x, gamate->cpu.y, gamate->cpu.s,
		gamate->cpu.p);
	snprintf(lines[1], sizeof(lines[1]), "CPU CYC:%016llX STOP:%s",
		(unsigned long long) gamate->cpu.cycles, gamate->cpu.stopped ? "YES" : "NO");
	snprintf(lines[2], sizeof(lines[2]), "IRQ:%s NMI:%s IRQ CLOCKS:%08X",
		state.interrupt.irq ? "ON" : "OFF", state.interrupt.nmi ? "ON" : "OFF",
		state.interrupt.irqClocks);
	snprintf(lines[3], sizeof(lines[3]), "CLK:%016llX FRAME:%08X DONE:%s",
		(unsigned long long) state.clocks.masterClocks, state.clocks.frameClocks,
		state.clocks.frameDone ? "YES" : "NO");
	snprintf(lines[4], sizeof(lines[4]), "CART %s BANK:%02X FIXED:%02X ROM:%u",
		mapperName(state.cartridge.mapper), state.cartridge.bank, state.cartridge.firstBank,
		(unsigned) gamate->romSize);
	snprintf(lines[5], sizeof(lines[5]), "INPUT BUTTONS:%02X OPEN BUS:%02X",
		gamate->buttons, gamate->openBus);
	snprintf(lines[6], sizeof(lines[6]), "PROTECT PASS:%s FAIL:%s REPLY:%s",
		state.protection.passed ? "YES" : "NO", state.protection.failed ? "YES" : "NO",
		state.protection.reply ? "YES" : "NO");
	snprintf(lines[7], sizeof(lines[7]), "PROTECT POS:%02X BYTE:%02X SEQ:%02X",
		state.protection.position, state.protection.byte, state.protection.sequence);
	drawPanel(renderer, panel, "SYSTEM REGISTERS");
	drawLines(renderer, panel, lines, 8);
}

void standaloneRegistersDrawPeripherals(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel) {
	if (panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	struct GamatePeripheralState state;
	gamateGetPeripheralState(gamate, &state);
	char lines[8][112];
	snprintf(lines[0], sizeof(lines[0]), "LCD VRAM:%04X SCROLL:%02X,%02X PLANE:%u",
		state.lcd.vramAddress, state.lcd.scrollX, state.lcd.scrollY,
		state.lcd.vramPlane ? 1 : 0);
	snprintf(lines[1], sizeof(lines[1]), "LCD INC:%s WINDOW:%s SWAP:%s",
		state.lcd.incrementRow ? "ROW" : "BYTE", state.lcd.window ? "ON" : "OFF",
		state.lcd.swapPlanes ? "ON" : "OFF");
	snprintf(lines[2], sizeof(lines[2]), "LCD BLANK:%s STOP:%s CLK:%04X ROW:%04X",
		state.lcd.displayBlank ? "YES" : "NO", state.lcd.displayStopped ? "YES" : "NO",
		state.lcd.lcdClock, state.lcd.lcdRowEvent);
	snprintf(lines[3], sizeof(lines[3]), "UART TX:%02X RX:%02X BITS:%u/%u LINE:%u",
		state.uart.tx, state.uart.rx, state.uart.txBits, state.uart.rxBits,
		state.uart.txLine ? 1 : 0);
	snprintf(lines[4], sizeof(lines[4]), "AY ADDR:%02X TONE:%03X/%03X/%03X",
		state.ay.address, state.ay.tonePeriod[0], state.ay.tonePeriod[1],
		state.ay.tonePeriod[2]);
	snprintf(lines[5], sizeof(lines[5]), "AY NOISE:%03X ENVELOPE:%04X",
		state.ay.noisePeriod, state.ay.envelopePeriod);
	for (unsigned row = 0; row < 2; ++row) {
		char* output = lines[6 + row];
		int used = snprintf(output, sizeof(lines[0]), "AY R%X-R%X:", row * 8, row * 8 + 7);
		for (unsigned i = 0; i < 8 && used > 0 && (size_t) used < sizeof(lines[0]); ++i) {
			int index = (int) (row * 8 + i);
			used += snprintf(output + used, sizeof(lines[0]) - (size_t) used, " %02X",
				state.ay.registers[index]);
		}
	}
	drawPanel(renderer, panel, "PERIPHERAL REGISTERS");
	drawLines(renderer, panel, lines, 8);
}
