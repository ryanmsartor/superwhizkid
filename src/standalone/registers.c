/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "registers.h"
#include "terminus-font.h"

#include <stdarg.h>
#include <stdio.h>

enum { REGISTER_ROWS = 8, REGISTER_FIELDS_PER_ROW = 4, REGISTER_VALUE_SIZE = 48 };

static int registerHeaderHeight(void) {
	return standaloneTerminusFontHeight() + 6;
}

int standaloneRegistersPanelHeight(void) {
	int fontHeight = standaloneTerminusFontHeight();
	return fontHeight + 9 + (REGISTER_ROWS - 1) * (fontHeight + 1) + fontHeight + 6;
}

int standaloneRegistersMinimumWidth(void) {
	int width = 40 * standaloneTerminusFontWidth() + 32;
	return width < 360 ? 360 : width;
}

struct RegisterField {
	const char* label;
	char value[REGISTER_VALUE_SIZE];
};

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
	SDL_Rect heading = { panel.x + 1, panel.y + 1, panel.w - 2, registerHeaderHeight() - 1 };
	setColor(renderer, 31, 37, 48);
	SDL_RenderFillRect(renderer, &heading);
	standaloneTerminusFontDrawText(renderer, title, panel.x + 8, panel.y + 3,
		true, 241, 244, 249);
	SDL_Rect divider = { panel.x + 1, panel.y + registerHeaderHeight(), panel.w - 2, 1 };
	setColor(renderer, 87, 99, 116);
	SDL_RenderFillRect(renderer, &divider);
}

static void setField(struct RegisterField* field, const char* label,
	const char* format, ...) {
	field->label = label;
	va_list args;
	va_start(args, format);
	vsnprintf(field->value, sizeof(field->value), format, args);
	va_end(args);
}

static void drawFields(SDL_Renderer* renderer, SDL_Rect panel,
	const struct RegisterField rows[REGISTER_ROWS][REGISTER_FIELDS_PER_ROW],
	const unsigned fieldCounts[REGISTER_ROWS]) {
	int y = panel.y + registerHeaderHeight() + 3;
	for (unsigned row = 0; row < REGISTER_ROWS; ++row) {
		int x = panel.x + 8;
		for (unsigned column = 0; column < fieldCounts[row]; ++column) {
			const struct RegisterField* field = &rows[row][column];
			standaloneTerminusFontDrawText(renderer, field->label,
				x, y + (int) row * (standaloneTerminusFontHeight() + 1),
				true, 224, 230, 238);
			x += standaloneTerminusFontTextWidth(field->label);
			standaloneTerminusFontDrawText(renderer, field->value,
				x, y + (int) row * (standaloneTerminusFontHeight() + 1),
				false, 224, 230, 238);
			x += standaloneTerminusFontTextWidth(field->value) + 4;
		}
	}
}

static void drawRegisterChip(SDL_Renderer* renderer, const char* label, unsigned value,
	unsigned digits, int* x, int y, Uint8 red, Uint8 green, Uint8 blue) {
	char labelText[8], valueText[8];
	snprintf(labelText, sizeof(labelText), "%s:", label);
	snprintf(valueText, sizeof(valueText), "%0*X", (int) digits, value);
	int labelWidth = standaloneTerminusFontTextWidth(labelText);
	int width = labelWidth + standaloneTerminusFontTextWidth(valueText);
	SDL_Rect chip = { *x, y, width + 8, standaloneTerminusFontHeight() };
	setColor(renderer, red, green, blue);
	SDL_RenderFillRect(renderer, &chip);
	standaloneTerminusFontDrawText(renderer, labelText, chip.x + 4, chip.y,
		true, 255, 255, 255);
	standaloneTerminusFontDrawText(renderer, valueText, chip.x + 4 + labelWidth, chip.y,
		false, 255, 255, 255);
	*x += chip.w + 4;
}

static void drawCpuRegisters(SDL_Renderer* renderer, SDL_Rect panel,
	const struct GamateCpu* cpu) {
	int x = panel.x + 8;
	int y = panel.y + registerHeaderHeight() + 3;
	standaloneTerminusFontDrawText(renderer, "CPU", x, y, true, 224, 230, 238);
	x += standaloneTerminusFontTextWidth("CPU") + 8;
	drawRegisterChip(renderer, "PC", cpu->pc, 4, &x, y, 47, 100, 153);
	drawRegisterChip(renderer, "A", cpu->a, 2, &x, y, 142, 53, 53);
	drawRegisterChip(renderer, "X", cpu->x, 2, &x, y, 49, 112, 67);
	drawRegisterChip(renderer, "Y", cpu->y, 2, &x, y, 104, 67, 150);
	drawRegisterChip(renderer, "S", cpu->s, 2, &x, y, 143, 93, 38);
	drawRegisterChip(renderer, "P", cpu->p, 2, &x, y, 32, 112, 123);
}

void standaloneRegistersDrawSystem(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel) {
	if (panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	struct GamatePeripheralState state;
	gamateGetPeripheralState(gamate, &state);
	struct RegisterField rows[REGISTER_ROWS][REGISTER_FIELDS_PER_ROW] = { 0 };
	unsigned fieldCounts[REGISTER_ROWS] = { 0 };
	setField(&rows[1][0], "CPU CYC:", "%016llX",
		(unsigned long long) gamate->cpu.cycles);
	setField(&rows[1][1], "STOP:", "%s", gamate->cpu.stopped ? "YES" : "NO");
	fieldCounts[1] = 2;
	setField(&rows[2][0], "IRQ:", "%s", state.interrupt.irq ? "ON" : "OFF");
	setField(&rows[2][1], "NMI:", "%s", state.interrupt.nmi ? "ON" : "OFF");
	setField(&rows[2][2], "IRQ CLOCKS:", "%08X", state.interrupt.irqClocks);
	fieldCounts[2] = 3;
	setField(&rows[3][0], "CLK:", "%016llX",
		(unsigned long long) state.clocks.masterClocks);
	setField(&rows[3][1], "FRAME:", "%05X", state.clocks.frameClocks);
	setField(&rows[3][2], "DONE:", "%s", state.clocks.frameDone ? "YES" : "NO");
	fieldCounts[3] = 3;
	setField(&rows[4][0], "CART:", "%s", mapperName(state.cartridge.mapper));
	setField(&rows[4][1], "BANK:", "%02X", state.cartridge.bank);
	setField(&rows[4][2], "FIXED:", "%02X", state.cartridge.firstBank);
	setField(&rows[4][3], "ROM:", "%u", (unsigned) gamate->romSize);
	fieldCounts[4] = 4;
	char buttons[9];
	for (unsigned bit = 0; bit < 8; ++bit)
		buttons[bit] = (gamate->buttons & (uint8_t) (0x80 >> bit)) ? '1' : '0';
	buttons[8] = '\0';
	setField(&rows[5][0], "INPUT BUTTONS:", "%s", buttons);
	setField(&rows[5][1], "OPEN BUS:", "%02X", gamate->openBus);
	fieldCounts[5] = 2;
	setField(&rows[6][0], "PROTECT PASS:", "%s", state.protection.passed ? "YES" : "NO");
	setField(&rows[6][1], "FAIL:", "%s", state.protection.failed ? "YES" : "NO");
	setField(&rows[6][2], "REPLY:", "%s", state.protection.reply ? "YES" : "NO");
	fieldCounts[6] = 3;
	setField(&rows[7][0], "PROTECT POS:", "%02X", state.protection.position);
	setField(&rows[7][1], "BYTE:", "%02X", state.protection.byte);
	setField(&rows[7][2], "SEQ:", "%02X", state.protection.sequence);
	fieldCounts[7] = 3;
	drawPanel(renderer, panel, "SYSTEM STATE");
	drawCpuRegisters(renderer, panel, &gamate->cpu);
	drawFields(renderer, panel, rows, fieldCounts);
}

void standaloneRegistersDrawPeripherals(SDL_Renderer* renderer, const struct Gamate* gamate,
	SDL_Rect panel) {
	if (panel.w <= 0 || panel.h <= 0) return;
	standaloneTerminusFontInit();
	struct GamatePeripheralState state;
	gamateGetPeripheralState(gamate, &state);
	struct RegisterField rows[REGISTER_ROWS][REGISTER_FIELDS_PER_ROW] = { 0 };
	unsigned fieldCounts[REGISTER_ROWS] = { 0 };
	setField(&rows[0][0], "LCD VRAM:", "%04X", state.lcd.vramAddress);
	setField(&rows[0][1], "SCROLL:", "%02X,%02X", state.lcd.scrollX, state.lcd.scrollY);
	setField(&rows[0][2], "PLANE:", "%u", state.lcd.vramPlane ? 1 : 0);
	fieldCounts[0] = 3;
	setField(&rows[1][0], "LCD INC:", "%s", state.lcd.incrementRow ? "ROW" : "BYTE");
	setField(&rows[1][1], "WINDOW:", "%s", state.lcd.window ? "ON" : "OFF");
	setField(&rows[1][2], "SWAP:", "%s", state.lcd.swapPlanes ? "ON" : "OFF");
	fieldCounts[1] = 3;
	setField(&rows[2][0], "LCD BLANK:", "%s", state.lcd.displayBlank ? "YES" : "NO");
	setField(&rows[2][1], "STOP:", "%s", state.lcd.displayStopped ? "YES" : "NO");
	setField(&rows[2][2], "CLK:", "%04X", state.lcd.lcdClock);
	setField(&rows[2][3], "ROW:", "%04X", state.lcd.lcdRowEvent);
	fieldCounts[2] = 4;
	setField(&rows[3][0], "UART TX:", "%02X", state.uart.tx);
	setField(&rows[3][1], "RX:", "%02X", state.uart.rx);
	setField(&rows[3][2], "BITS:", "%u/%u", state.uart.txBits, state.uart.rxBits);
	setField(&rows[3][3], "LINE:", "%u", state.uart.txLine ? 1 : 0);
	fieldCounts[3] = 4;
	setField(&rows[4][0], "AY ADDR:", "%02X", state.ay.address);
	setField(&rows[4][1], "TONE REG:", "%04X/%04X/%04X",
		(unsigned) state.ay.registers[0] | (unsigned) state.ay.registers[1] << 8,
		(unsigned) state.ay.registers[2] | (unsigned) state.ay.registers[3] << 8,
		(unsigned) state.ay.registers[4] | (unsigned) state.ay.registers[5] << 8);
	fieldCounts[4] = 2;
	setField(&rows[5][0], "NOISE REG:", "%04X", state.ay.registers[6]);
	setField(&rows[5][1], "ENVELOPE:", "%04X", state.ay.envelopePeriod);
	fieldCounts[5] = 2;
	for (unsigned row = 0; row < 2; ++row) {
		char values[48];
		int used = snprintf(values, sizeof(values), "%02X", state.ay.registers[row * 8]);
		for (unsigned i = 1; i < 8 && used > 0 && (size_t) used < sizeof(values); ++i)
			used += snprintf(values + used, sizeof(values) - (size_t) used, " %02X",
				state.ay.registers[row * 8 + i]);
		setField(&rows[6 + row][0], row ? "AY R8-RF:" : "AY R0-R7:", "%s", values);
		fieldCounts[6 + row] = 1;
	}
	drawPanel(renderer, panel, "LCD/UART/AY");
	drawFields(renderer, panel, rows, fieldCounts);
}
