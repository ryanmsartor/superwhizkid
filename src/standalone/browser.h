/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_STANDALONE_BROWSER_H
#define SUPERWHIZKID_STANDALONE_BROWSER_H

#include <stdbool.h>
#include <stddef.h>

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif

struct BrowserEntry {
	char* name;
	bool directory;
};

struct Browser {
	char directory[PATH_MAX];
	struct BrowserEntry* entries;
	size_t count, selected, top;
	char message[96];
};

void browserInit(struct Browser* browser);
void browserClearEntries(struct Browser* browser);
void browserRefresh(struct Browser* browser);
bool browserSetDirectory(struct Browser* browser, const char* path);
void browserGoParent(struct Browser* browser);
void browserEnterDirectory(struct Browser* browser, const char* name);
bool browserSelectedRomPath(struct Browser* browser, char* path, size_t capacity);
void browserSetMessage(struct Browser* browser, const char* message);

#endif
