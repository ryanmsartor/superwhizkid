/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_LINK_MODE_H
#define SUPERWHIZKID_STANDALONE_LINK_MODE_H

#include "core/gamate.h"

struct StandaloneLinkEndpoint {
	struct StandaloneLink* link;
	unsigned machine;
};

struct StandaloneLink {
	struct Gamate* machines[2];
	struct StandaloneLinkEndpoint endpoints[2];
};

void standaloneLinkInit(struct StandaloneLink* link, struct Gamate* first,
	struct Gamate* second);
void standaloneLinkRunFrame(struct StandaloneLink* link);

#endif
