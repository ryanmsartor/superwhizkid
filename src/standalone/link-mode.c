/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "link-mode.h"

#include <stdint.h>

static void transmitBit(void* context, bool bit) {
	struct StandaloneLinkEndpoint* endpoint = context;
	gamateUartReceiveBit(endpoint->link->machines[endpoint->machine ^ 1], bit);
}

void standaloneLinkInit(struct StandaloneLink* link, struct Gamate* first,
		struct Gamate* second) {
	link->machines[0] = first;
	link->machines[1] = second;
	for (unsigned machine = 0; machine < 2; ++machine) {
		link->endpoints[machine].link = link;
		link->endpoints[machine].machine = machine;
		gamateSetLink(link->machines[machine], transmitBit, &link->endpoints[machine]);
	}
}

void standaloneLinkRunFrame(struct StandaloneLink* link) {
	struct Gamate* first = link->machines[0];
	struct Gamate* second = link->machines[1];
	first->frameDone = second->frameDone = false;
	first->audioCount = second->audioCount = 0;
	while (!first->frameDone || !second->frameDone) {
		struct Gamate* machine = first->frameDone ? second : second->frameDone ? first :
			first->masterClocks <= second->masterClocks ? first : second;
		unsigned clocks = gamateCpuStep(machine) * 2;
		gamateRunClocks(machine, clocks ? clocks : 2);
	}
}
