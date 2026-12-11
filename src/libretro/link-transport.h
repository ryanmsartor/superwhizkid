/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_LIBRETRO_LINK_TRANSPORT_H
#define SUPERWHIZKID_LIBRETRO_LINK_TRANSPORT_H

#include <stdbool.h>
#include <stdint.h>

#include "libretro.h"

void swkLibretroLinkReset(void);
void swkLibretroLinkStart(uint16_t clientId, retro_netpacket_send_t send);
void swkLibretroLinkReceive(const void* data, size_t size, uint16_t clientId,
	bool loaded, uint64_t localClock);
void swkLibretroLinkStop(void);
void swkLibretroLinkPoll(void);
bool swkLibretroLinkConnected(uint16_t clientId);
void swkLibretroLinkDisconnected(uint16_t clientId);
void swkLibretroLinkSetCanSend(bool canSend);
void swkLibretroLinkQueueBit(bool bit, uint64_t localClock);
void swkLibretroLinkFlush(void);
void swkLibretroLinkClearOutgoing(void);
bool swkLibretroLinkIsActive(void);
void swkLibretroLinkClearReceived(void);
bool swkLibretroLinkPeekReceived(bool* bit, uint64_t* localClock);
void swkLibretroLinkPopReceived(void);

#endif
