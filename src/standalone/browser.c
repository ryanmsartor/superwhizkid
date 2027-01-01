/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "browser.h"
#include "core/gamate.h"

#include <dirent.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

static bool browserAddEntry(struct Browser* browser, const char* name, bool directory,
	bool biosCandidate) {
	struct BrowserEntry* entries = realloc(browser->entries,
		(browser->count + 1) * sizeof(*browser->entries));
	if (!entries) return false;
	browser->entries = entries;
	size_t length = strlen(name) + 1;
	char* copy = malloc(length);
	if (!copy) return false;
	memcpy(copy, name, length);
	browser->entries[browser->count++] = (struct BrowserEntry) { copy, directory, biosCandidate };
	return true;
}

static int compareBrowserEntries(const void* left, const void* right) {
	const struct BrowserEntry* a = left;
	const struct BrowserEntry* b = right;
	if (a->directory != b->directory) return a->directory ? -1 : 1;
	if (!strcmp(a->name, "..")) return !strcmp(b->name, "..") ? 0 : -1;
	if (!strcmp(b->name, "..")) return 1;
	return strcasecmp(a->name, b->name);
}

static bool isZipFile(const char* name) {
	const char* extension = strrchr(name, '.');
	return extension && !strcasecmp(extension, ".zip");
}

static bool isCartridgeFile(const char* name) {
	const char* extension = strrchr(name, '.');
	return extension && (!strcasecmp(extension, ".bin") || !strcasecmp(extension, ".gam") ||
		isZipFile(name));
}

static bool browserIsRoot(const char* path) {
	size_t length = strlen(path);
#ifdef _WIN32
	return (length == 3 && path[1] == ':' &&
		(path[2] == '/' || path[2] == '\\'));
#else
	return length == 1 && path[0] == '/';
#endif
}

static char* browserFindSeparator(char* path) {
	char* slash = strrchr(path, '/');
	char* backslash = strrchr(path, '\\');
	return !slash || (backslash && backslash > slash) ? backslash : slash;
}

static bool browserEndsWithSeparator(const char* path) {
	size_t length = strlen(path);
	return length && (path[length - 1] == '/' || path[length - 1] == '\\');
}

void browserClearEntries(struct Browser* browser) {
	for (size_t i = 0; i < browser->count; ++i) free(browser->entries[i].name);
	free(browser->entries);
	browser->entries = NULL;
	browser->count = 0;
	browser->selected = browser->top = 0;
}

void browserSetMessage(struct Browser* browser, const char* message) {
	snprintf(browser->message, sizeof(browser->message), "%s", message);
}

void browserRefresh(struct Browser* browser) {
	browserClearEntries(browser);
	browser->message[0] = '\0';
	DIR* directory = opendir(browser->directory);
	if (!directory) {
		browserSetMessage(browser, "CANNOT OPEN FOLDER");
		return;
	}
	if (!browserIsRoot(browser->directory) &&
		!browserAddEntry(browser, "..", true, false)) {
		browserSetMessage(browser, "OUT OF MEMORY");
		closedir(directory);
		return;
	}
	struct dirent* entry;
	while ((entry = readdir(directory))) {
		if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..") ||
			entry->d_name[0] == '.') continue;
		char path[PATH_MAX];
		int length = snprintf(path, sizeof(path), "%s%s%s", browser->directory,
			browserEndsWithSeparator(browser->directory) ? "" :
#ifdef _WIN32
			"\\",
#else
			"/",
#endif
			entry->d_name);
		if (length < 0 || (size_t) length >= sizeof(path)) continue;
		struct stat info;
		if (stat(path, &info)) continue;
		bool isDirectory = S_ISDIR(info.st_mode);
		bool biosCandidate = !isDirectory && S_ISREG(info.st_mode) &&
			info.st_size == GAMATE_BIOS_SIZE && !isZipFile(entry->d_name);
		if (!isDirectory && (!S_ISREG(info.st_mode) ||
			(browser->biosOnly ? !biosCandidate :
				(!isCartridgeFile(entry->d_name) && !biosCandidate)))) continue;
		if (!browserAddEntry(browser, entry->d_name, isDirectory, biosCandidate)) {
			browserSetMessage(browser, "OUT OF MEMORY");
			break;
		}
	}
	closedir(directory);
	if (browser->count > 1)
		qsort(browser->entries, browser->count, sizeof(*browser->entries), compareBrowserEntries);
	if (!browser->count && !browser->message[0])
		browserSetMessage(browser, browser->biosOnly ? "NO BIOS FILES OR FOLDERS" :
			"NO GAMES OR FOLDERS");
}

void browserSetBiosOnly(struct Browser* browser, bool enabled) {
	browser->biosOnly = enabled;
	browserRefresh(browser);
}

bool browserSetDirectory(struct Browser* browser, const char* path) {
	if (!path || !*path || strlen(path) >= sizeof(browser->directory)) return false;
	DIR* directory = opendir(path);
	if (!directory) return false;
	closedir(directory);
	snprintf(browser->directory, sizeof(browser->directory), "%s", path);
	browserRefresh(browser);
	return true;
}

void browserInit(struct Browser* browser) {
	memset(browser, 0, sizeof(*browser));
	if (!getcwd(browser->directory, sizeof(browser->directory)))
		snprintf(browser->directory, sizeof(browser->directory), ".");
	browserRefresh(browser);
}

void browserGoParent(struct Browser* browser) {
	if (browserIsRoot(browser->directory)) return;
	if (!strcmp(browser->directory, ".") &&
		!getcwd(browser->directory, sizeof(browser->directory))) return;
	char* slash = browserFindSeparator(browser->directory);
	if (!slash) {
		snprintf(browser->directory, sizeof(browser->directory), ".");
	} else if (slash == browser->directory) {
		browser->directory[1] = '\0';
#ifdef _WIN32
	} else if (slash == browser->directory + 2 && browser->directory[1] == ':') {
		browser->directory[3] = '\0';
#endif
	} else {
		*slash = '\0';
	}
	browserRefresh(browser);
}

void browserEnterDirectory(struct Browser* browser, const char* name) {
	if (!strcmp(name, "..")) {
		browserGoParent(browser);
		return;
	}
	char path[PATH_MAX];
	int length = snprintf(path, sizeof(path), "%s%s%s", browser->directory,
		browserEndsWithSeparator(browser->directory) ? "" :
#ifdef _WIN32
		"\\",
#else
		"/",
#endif
		name);
	if (length < 0 || (size_t) length >= sizeof(path)) {
		browserSetMessage(browser, "FOLDER PATH TOO LONG");
		return;
	}
	memcpy(browser->directory, path, (size_t) length + 1);
	browserRefresh(browser);
}

bool browserSelectedFilePath(struct Browser* browser, char* path, size_t capacity) {
	if (browser->selected >= browser->count) return false;
	struct BrowserEntry* entry = &browser->entries[browser->selected];
	if (entry->directory) {
		browserEnterDirectory(browser, entry->name);
		return false;
	}
	int length = snprintf(path, capacity, "%s%s%s", browser->directory,
		browserEndsWithSeparator(browser->directory) ? "" :
#ifdef _WIN32
		"\\",
#else
		"/",
#endif
		entry->name);
	if (length < 0 || (size_t) length >= capacity) {
		browserSetMessage(browser, "FILE PATH TOO LONG");
		return false;
	}
	return true;
}
