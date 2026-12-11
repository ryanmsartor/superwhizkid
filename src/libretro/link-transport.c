/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "link-transport.h"

enum {
	LINK_PACKET_HEADER = 13,
	LINK_SEND_CAPACITY = 2048,
	LINK_RECEIVE_CAPACITY = 4096
};

static retro_netpacket_send_t linkSend;
static uint16_t linkLocalId, linkPeerId;
static bool linkActive, linkPeerConnected, linkCanSend;
static uint8_t linkBits[LINK_SEND_CAPACITY];
static uint64_t linkBitClocks[LINK_SEND_CAPACITY];
static unsigned linkBitCount;
static uint8_t linkReceivedBits[LINK_RECEIVE_CAPACITY];
static uint64_t linkReceivedClocks[LINK_RECEIVE_CAPACITY];
static unsigned linkReceiveHead, linkReceiveCount;
static uint64_t linkRemoteBase, linkLocalBase, linkLastRemoteClock;
static bool linkClockSynchronized;

static void write64le(uint8_t* out, uint64_t value) {
	for (unsigned i = 0; i < 8; i++) out[i] = (uint8_t) (value >> (i * 8));
}

static uint64_t read64le(const uint8_t* in) {
	uint64_t value = 0;
	for (unsigned i = 0; i < 8; i++) value |= (uint64_t) in[i] << (i * 8);
	return value;
}

void swkLibretroLinkClearReceived(void) {
	linkReceiveHead = linkReceiveCount = 0;
	linkClockSynchronized = false;
	linkLastRemoteClock = 0;
}

void swkLibretroLinkReset(void) {
	linkSend = NULL;
	linkLocalId = linkPeerId = 0;
	linkActive = linkPeerConnected = linkCanSend = false;
	linkBitCount = 0;
	swkLibretroLinkClearReceived();
	linkRemoteBase = linkLocalBase = 0;
}

void swkLibretroLinkFlush(void) {
	if (!linkBitCount) return;
	if (linkSend && linkPeerConnected) {
		uint8_t packet[LINK_PACKET_HEADER + sizeof(linkBits) * 5];
		packet[0] = 'G';
		packet[1] = 'L';
		packet[2] = 1;
		packet[3] = (uint8_t) linkBitCount;
		packet[4] = (uint8_t) (linkBitCount >> 8);
		uint64_t base = linkBitClocks[0];
		write64le(packet + 5, base);
		for (unsigned i = 0; i < linkBitCount; i++) {
			uint32_t delta = (uint32_t) (linkBitClocks[i] - base);
			uint8_t* event = packet + LINK_PACKET_HEADER + i * 5;
			event[0] = (uint8_t) delta;
			event[1] = (uint8_t) (delta >> 8);
			event[2] = (uint8_t) (delta >> 16);
			event[3] = (uint8_t) (delta >> 24);
			event[4] = linkBits[i];
		}
		linkSend(RETRO_NETPACKET_RELIABLE | RETRO_NETPACKET_FLUSH_HINT, packet,
			LINK_PACKET_HEADER + linkBitCount * 5, linkPeerId);
	}
	linkBitCount = 0;
}

void swkLibretroLinkQueueBit(bool bit, uint64_t localClock) {
	if (!linkActive || !linkPeerConnected || !linkCanSend) return;
	linkBits[linkBitCount] = bit;
	linkBitClocks[linkBitCount] = localClock;
	if (++linkBitCount == sizeof(linkBits)) swkLibretroLinkFlush();
}

void swkLibretroLinkStart(uint16_t clientId, retro_netpacket_send_t send) {
	linkLocalId = clientId;
	linkSend = send;
	linkActive = true;
	linkPeerConnected = clientId != 0;
	linkPeerId = 0;
	linkBitCount = 0;
	swkLibretroLinkClearReceived();
}

void swkLibretroLinkReceive(const void* data, size_t size, uint16_t clientId,
	bool loaded, uint64_t localClock) {
	if (!linkActive || !linkPeerConnected || !loaded || clientId != linkPeerId || !data ||
		size < LINK_PACKET_HEADER) return;
	const uint8_t* packet = data;
	unsigned count = packet[3] | (unsigned) packet[4] << 8;
	if (packet[0] != 'G' || packet[1] != 'L' || packet[2] != 1 ||
		!count || count > sizeof(linkBits) || size != LINK_PACKET_HEADER + count * 5 ||
		count > sizeof(linkReceivedBits) - linkReceiveCount) return;
	uint64_t remoteBase = read64le(packet + 5);
	if (!linkClockSynchronized) {
		linkRemoteBase = remoteBase;
		linkLocalBase = localClock;
		linkLastRemoteClock = remoteBase;
		linkClockSynchronized = true;
	} else if (remoteBase < linkLastRemoteClock) {
		return;
	}
	if (!linkReceiveCount) {
		uint64_t mappedBase = linkLocalBase + (remoteBase - linkRemoteBase);
		if (mappedBase < localClock) linkLocalBase += localClock - mappedBase;
	}
	uint64_t previousClock = linkLastRemoteClock;
	for (unsigned i = 0; i < count; i++) {
		const uint8_t* event = packet + LINK_PACKET_HEADER + i * 5;
		uint32_t delta = event[0] | (uint32_t) event[1] << 8 | (uint32_t) event[2] << 16 |
			(uint32_t) event[3] << 24;
		uint64_t remoteClock = remoteBase + delta;
		if (remoteClock < remoteBase || remoteClock < previousClock) return;
		previousClock = remoteClock;
	}
	for (unsigned i = 0; i < count; i++) {
		const uint8_t* event = packet + LINK_PACKET_HEADER + i * 5;
		uint32_t delta = event[0] | (uint32_t) event[1] << 8 | (uint32_t) event[2] << 16 |
			(uint32_t) event[3] << 24;
		uint64_t remoteClock = remoteBase + delta;
		unsigned tail = (linkReceiveHead + linkReceiveCount) % sizeof(linkReceivedBits);
		linkReceivedBits[tail] = event[4] != 0;
		linkReceivedClocks[tail] = linkLocalBase + (remoteClock - linkRemoteBase);
		linkReceiveCount++;
	}
	linkLastRemoteClock = previousClock;
}

void swkLibretroLinkStop(void) {
	linkSend = NULL;
	linkActive = linkPeerConnected = linkCanSend = false;
	linkBitCount = 0;
	swkLibretroLinkClearReceived();
}

void swkLibretroLinkPoll(void) {
	swkLibretroLinkFlush();
}

bool swkLibretroLinkConnected(uint16_t clientId) {
	if (!linkActive || linkLocalId != 0 || linkPeerConnected || clientId == 0) return false;
	linkPeerId = clientId;
	linkPeerConnected = true;
	linkBitCount = 0;
	swkLibretroLinkClearReceived();
	return true;
}

void swkLibretroLinkDisconnected(uint16_t clientId) {
	if (linkLocalId == 0 && linkPeerConnected && clientId == linkPeerId) {
		linkPeerConnected = false;
		linkBitCount = 0;
		swkLibretroLinkClearReceived();
	}
}

void swkLibretroLinkSetCanSend(bool canSend) {
	linkCanSend = canSend;
}

void swkLibretroLinkClearOutgoing(void) {
	linkBitCount = 0;
}

bool swkLibretroLinkIsActive(void) {
	return linkActive;
}

bool swkLibretroLinkPeekReceived(bool* bit, uint64_t* localClock) {
	if (!linkReceiveCount) return false;
	if (bit) *bit = linkReceivedBits[linkReceiveHead] != 0;
	if (localClock) *localClock = linkReceivedClocks[linkReceiveHead];
	return true;
}

void swkLibretroLinkPopReceived(void) {
	if (!linkReceiveCount) return;
	linkReceiveHead = (linkReceiveHead + 1) % sizeof(linkReceivedBits);
	linkReceiveCount--;
}
