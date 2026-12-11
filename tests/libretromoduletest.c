/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "bios-selection.h"
#include "input-mapping.h"
#include "link-transport.h"

#include <assert.h>
#include <string.h>

static bool buttons[2][32];
static int16_t axes[2][2][2];
static bool sawSolo, sawSideBySide, sawHeadToHead, sawDualStandard;
static uint8_t sentPacket[64];
static size_t sentSize;
static int sentFlags;
static uint16_t sentClient;
static unsigned sendCount;

static int16_t inputState(unsigned port, unsigned device, unsigned index, unsigned id) {
	if (device == RETRO_DEVICE_JOYPAD)
		return port < 2 && id < 32 && buttons[port][id];
	if (device == RETRO_DEVICE_ANALOG && port < 2 && index < 2)
		return axes[port][index][id == RETRO_DEVICE_ID_ANALOG_Y];
	return 0;
}

static bool environment(unsigned command, void* data) {
	assert(command == RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS);
	const struct retro_input_descriptor* descriptors = data;
	bool solo = false, side = false, head = false;
	unsigned upOnPort0 = 0, upOnPort1 = 0;
	for (const struct retro_input_descriptor* entry = descriptors;
			entry && entry->description; entry++) {
		if (entry->port == 0 && entry->id == RETRO_DEVICE_ID_JOYPAD_UP &&
			!strcmp(entry->description, "Up")) solo = true;
		if (entry->port == 0 && entry->id == RETRO_DEVICE_ID_JOYPAD_L3 &&
			!strcmp(entry->description, "Start (P1)")) side = true;
		if (entry->port == 0 && entry->id == RETRO_DEVICE_ID_JOYPAD_UP &&
			!strcmp(entry->description, "Left (P1)")) head = true;
		if (entry->device == RETRO_DEVICE_JOYPAD &&
			entry->id == RETRO_DEVICE_ID_JOYPAD_UP && !strcmp(entry->description, "Up")) {
			if (entry->port == 0) upOnPort0++;
			if (entry->port == 1) upOnPort1++;
		}
	}
	if (solo) sawSolo = true;
	if (side) sawSideBySide = true;
	if (head) sawHeadToHead = true;
	if (upOnPort0 && upOnPort1) sawDualStandard = true;
	return true;
}

static void resetInputs(void) {
	memset(buttons, 0, sizeof(buttons));
	memset(axes, 0, sizeof(axes));
}

static void testBiosSelection(void) {
	enum SwkBiosSource order[3];
	assert(swkBiosParsePreference(NULL) == SWK_BIOS_PREFER_UMC);
	assert(swkBiosParsePreference("invalid") == SWK_BIOS_PREFER_UMC);
	assert(swkBiosParsePreference("bit") == SWK_BIOS_PREFER_BIT);
	assert(swkBiosParsePreference("swk") == SWK_BIOS_PREFER_SWK);
	assert(swkBiosPreferenceOrder(SWK_BIOS_PREFER_UMC, order) == 3);
	assert(order[0] == SWK_BIOS_SOURCE_UMC && order[1] == SWK_BIOS_SOURCE_BIT &&
		order[2] == SWK_BIOS_SOURCE_SWK);
	assert(swkBiosPreferenceOrder(SWK_BIOS_PREFER_BIT, order) == 3);
	assert(order[0] == SWK_BIOS_SOURCE_BIT && order[1] == SWK_BIOS_SOURCE_UMC &&
		order[2] == SWK_BIOS_SOURCE_SWK);
	assert(swkBiosPreferenceOrder(SWK_BIOS_PREFER_SWK, order) == 1 &&
		order[0] == SWK_BIOS_SOURCE_SWK);
}

static void testInputMapping(void) {
	swkLibretroInputSetStateCallback(inputState);
	resetInputs();
	swkLibretroInputSetDescriptors(environment, false, true, 0);
	assert(sawSolo);
	buttons[0][RETRO_DEVICE_ID_JOYPAD_UP] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_A] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_L3] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_R2] = true;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = -0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = 0x4001;
	struct SwkLibretroInputResult result = swkLibretroInputRead(false, true, 0, false);
	assert(result.buttons[0] == 0xE8 && result.buttons[1] == 0xFF);
	assert(result.contrastShortcuts == 1 && result.fastForward);

	resetInputs();
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = -0x4000;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = 0x4000;
	result = swkLibretroInputRead(false, true, 0, false);
	assert(result.buttons[0] == 0xFF); /* threshold edges are not directions */
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = 0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = -0x4001;
	result = swkLibretroInputRead(false, true, 0, false);
	assert(result.buttons[0] == 0xF6);

	resetInputs();
	swkLibretroInputResetTapLatch();
	buttons[0][RETRO_DEVICE_ID_JOYPAD_A] = true;
	result = swkLibretroInputRead(false, true, 0, true);
	assert(result.buttons[0] == 0xEF);
	resetInputs();
	result = swkLibretroInputRead(false, true, 0, true);
	assert(result.buttons[0] == 0xEF); /* release keeps a quick tap visible */
	swkLibretroInputResetTapLatch();
	result = swkLibretroInputRead(false, true, 0, true);
	assert(result.buttons[0] == 0xFF);

	resetInputs();
	buttons[0][RETRO_DEVICE_ID_JOYPAD_B] = true;
	buttons[1][RETRO_DEVICE_ID_JOYPAD_START] = true;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = 0x4001;
	axes[1][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = -0x4001;
	swkLibretroInputSetDescriptors(environment, true, false, 1);
	assert(sawDualStandard);
	result = swkLibretroInputRead(true, false, 1, false);
	assert(result.buttons[0] == 0xD7 && result.buttons[1] == 0xBE);

	resetInputs();
	buttons[0][RETRO_DEVICE_ID_JOYPAD_L2] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_Y] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_R2] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_L3] = true;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = 0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = -0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_RIGHT][0] = -0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_RIGHT][1] = 0x4001;
	swkLibretroInputSetDescriptors(environment, true, true, 2);
	assert(sawSideBySide);
	result = swkLibretroInputRead(true, true, 2, true);
	assert(result.buttons[0] == 0xA6 && result.buttons[1] == 0xE9);
	assert(!result.fastForward && result.contrastShortcuts == 0);

	resetInputs();
	buttons[0][RETRO_DEVICE_ID_JOYPAD_RIGHT] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_A] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_R2] = true;
	buttons[0][RETRO_DEVICE_ID_JOYPAD_R3] = true;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][0] = 0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_LEFT][1] = 0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_RIGHT][0] = 0x4001;
	axes[0][RETRO_DEVICE_INDEX_ANALOG_RIGHT][1] = -0x4001;
	swkLibretroInputSetDescriptors(environment, true, true, 3);
	assert(sawHeadToHead);
	result = swkLibretroInputRead(true, true, 3, true);
	assert(result.buttons[0] == 0xCE && result.buttons[1] == 0x95);
	assert(result.fastForward && result.contrastShortcuts == 0);

	swkLibretroInputResetTapLatch();
}

static void sendPacket(int flags, const void* data, size_t size, uint16_t clientId) {
	assert(size <= sizeof(sentPacket));
	memcpy(sentPacket, data, size);
	sentSize = size;
	sentFlags = flags;
	sentClient = clientId;
	sendCount++;
}

static void writeEvent(uint8_t* packet, unsigned index, uint32_t delta, uint8_t bit) {
	uint8_t* event = packet + 13 + index * 5;
	event[0] = (uint8_t) delta;
	event[1] = (uint8_t) (delta >> 8);
	event[2] = (uint8_t) (delta >> 16);
	event[3] = (uint8_t) (delta >> 24);
	event[4] = bit;
}

static size_t makePacket(uint8_t* packet, uint64_t base, uint32_t delta, uint8_t bit) {
	memset(packet, 0, 18);
	packet[0] = 'G'; packet[1] = 'L'; packet[2] = 1;
	packet[3] = 1;
	for (unsigned i = 0; i < 8; i++) packet[5 + i] = (uint8_t) (base >> (i * 8));
	writeEvent(packet, 0, delta, bit);
	return 18;
}

static void testLinkTransport(void) {
	swkLibretroLinkReset();
	assert(!swkLibretroLinkIsActive());
	swkLibretroLinkStart(0, sendPacket);
	assert(swkLibretroLinkIsActive());
	assert(swkLibretroLinkConnected(7));
	assert(!swkLibretroLinkConnected(8));
	swkLibretroLinkQueueBit(true, 100);
	swkLibretroLinkSetCanSend(true);
	swkLibretroLinkQueueBit(true, 100);
	swkLibretroLinkQueueBit(false, 108);
	swkLibretroLinkFlush();
	assert(sendCount == 1 && sentClient == 7);
	assert(sentFlags == (RETRO_NETPACKET_RELIABLE | RETRO_NETPACKET_FLUSH_HINT));
	assert(sentSize == 23 && sentPacket[0] == 'G' && sentPacket[1] == 'L' && sentPacket[2] == 1);
	assert(sentPacket[3] == 2 && sentPacket[4] == 0);

	/* Start a receiver and verify sender-relative timestamps map onto its clock. */
	swkLibretroLinkStart(0, sendPacket);
	assert(swkLibretroLinkConnected(7));
	swkLibretroLinkReceive(sentPacket, sentSize, 8, true, 1000);
	assert(!swkLibretroLinkPeekReceived(NULL, NULL));
	swkLibretroLinkReceive(sentPacket, sentSize, 7, false, 1000);
	assert(!swkLibretroLinkPeekReceived(NULL, NULL));
	swkLibretroLinkReceive(sentPacket, sentSize - 1, 7, true, 1000);
	assert(!swkLibretroLinkPeekReceived(NULL, NULL));
	swkLibretroLinkReceive(sentPacket, sentSize, 7, true, 1000);
	bool bit;
	uint64_t clock;
	assert(swkLibretroLinkPeekReceived(&bit, &clock) && bit && clock == 1000);
	swkLibretroLinkPopReceived();
	assert(swkLibretroLinkPeekReceived(&bit, &clock) && !bit && clock == 1008);
	swkLibretroLinkPopReceived();
	assert(!swkLibretroLinkPeekReceived(NULL, NULL));

	uint8_t packet[18];
	size_t packetSize = makePacket(packet, 107, 0, 1);
	swkLibretroLinkReceive(packet, packetSize, 7, true, 1010);
	assert(!swkLibretroLinkPeekReceived(NULL, NULL)); /* old remote clock is rejected */
	packetSize = makePacket(packet, 108, 0, 1);
	swkLibretroLinkReceive(packet, packetSize, 7, true, 1010);
	assert(swkLibretroLinkPeekReceived(&bit, &clock) && bit && clock == 1010);
	swkLibretroLinkDisconnected(8);
	assert(swkLibretroLinkPeekReceived(NULL, NULL));
	swkLibretroLinkDisconnected(7);
	assert(!swkLibretroLinkPeekReceived(NULL, NULL));
	assert(swkLibretroLinkIsActive());
	swkLibretroLinkStop();
	assert(!swkLibretroLinkIsActive());
}

int main(void) {
	testBiosSelection();
	testInputMapping();
	testLinkTransport();
	return 0;
}
