/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "browser.h"
#include "core/gamate.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#include <direct.h>
#include <windows.h>
#endif

static void writeFile(const char* path, size_t size) {
	FILE* file = fopen(path, "wb");
	assert(file);
	for (size_t i = 0; i < size; i++) assert(fputc(0, file) == 0);
	assert(fclose(file) == 0);
}

static void pathJoin(char* out, size_t capacity, const char* directory, const char* name) {
	int length = snprintf(out, capacity, "%s%s%s", directory,
#ifdef _WIN32
		directory[strlen(directory) - 1] == '\\' || directory[strlen(directory) - 1] == '/' ? "" : "\\",
#else
		directory[strlen(directory) - 1] == '/' ? "" : "/",
#endif
		name);
	assert(length >= 0 && (size_t) length < capacity);
}

static struct BrowserEntry* findEntry(struct Browser* browser, const char* name) {
	for (size_t i = 0; i < browser->count; i++)
		if (!strcmp(browser->entries[i].name, name)) return &browser->entries[i];
	return NULL;
}

int main(void) {
	char root[PATH_MAX];
#ifdef _WIN32
	char tempDirectory[PATH_MAX];
	DWORD tempLength = GetTempPathA(sizeof(tempDirectory), tempDirectory);
	assert(tempLength > 0 && tempLength < sizeof(tempDirectory));
	unsigned suffix = GetTickCount();
	do {
		snprintf(root, sizeof(root), "%sSWK-browser-test-%u", tempDirectory, suffix++);
	} while (CreateDirectoryA(root, NULL) == FALSE);
#else
	snprintf(root, sizeof(root), "/tmp/swk-browser-test-XXXXXX");
	assert(mkdtemp(root));
#endif
	char games[PATH_MAX], path[PATH_MAX];
	pathJoin(games, sizeof(games), root, "Games");
	assert(
#ifdef _WIN32
		_mkdir(games)
#else
		mkdir(games, 0700)
#endif
		== 0);
	pathJoin(path, sizeof(path), root, "alpha.GAM"); writeFile(path, 16);
	pathJoin(path, sizeof(path), root, "second.bin"); writeFile(path, 16);
	pathJoin(path, sizeof(path), root, "archived.zip"); writeFile(path, GAMATE_BIOS_SIZE);
	pathJoin(path, sizeof(path), root, "notes.txt"); writeFile(path, 8);
	pathJoin(path, sizeof(path), root, ".hidden.bin"); writeFile(path, 16);
	/* A zero-filled, length-only browser fixture; it is never loaded as firmware. */
	pathJoin(path, sizeof(path), root, "fixture-bios.bin"); writeFile(path, GAMATE_BIOS_SIZE);
	pathJoin(path, sizeof(path), games, "inside.gam"); writeFile(path, 16);

	struct Browser browser;
	browserInit(&browser);
	char cwd[PATH_MAX], parent[PATH_MAX];
	assert(getcwd(cwd, sizeof(cwd)));
	snprintf(parent, sizeof(parent), "%s", cwd);
	char* slash = strrchr(parent, '/');
#ifdef _WIN32
	char* backslash = strrchr(parent, '\\');
	if (backslash && (!slash || backslash > slash)) slash = backslash;
#endif
	assert(slash);
	if (slash == parent) parent[1] = '\0';
	else *slash = '\0';
	assert(browserSetDirectory(&browser, "."));
	browserGoParent(&browser);
	assert(!strcmp(browser.directory, parent));
	assert(browserSetDirectory(&browser, "."));
	browserEnterDirectory(&browser, "..");
	assert(!strcmp(browser.directory, parent));
	assert(browserSetDirectory(&browser, root));
	assert(browser.count == 6);
	assert(!strcmp(browser.entries[0].name, ".."));
	assert(!strcmp(browser.entries[1].name, "Games") && browser.entries[1].directory);
	struct BrowserEntry* bios = findEntry(&browser, "fixture-bios.bin");
	assert(bios && bios->biosCandidate && !bios->directory);
	assert(findEntry(&browser, "alpha.GAM"));
	assert(findEntry(&browser, "second.bin"));
	assert(findEntry(&browser, "archived.zip"));
	assert(!findEntry(&browser, "notes.txt") && !findEntry(&browser, ".hidden.bin"));

	browserSetBiosOnly(&browser, true);
	assert(browser.biosOnly && browser.count == 3);
	assert(findEntry(&browser, "Games") && findEntry(&browser, "fixture-bios.bin"));
	assert(!findEntry(&browser, "alpha.GAM") && !findEntry(&browser, "second.bin") &&
		!findEntry(&browser, "archived.zip"));
	struct BrowserEntry* gamesEntry = findEntry(&browser, "Games");
	assert(gamesEntry);
	browser.selected = (size_t) (gamesEntry - browser.entries);
	char selected[PATH_MAX];
	assert(!browserSelectedFilePath(&browser, selected, sizeof(selected)));
	assert(strstr(browser.directory,
#ifdef _WIN32
		"\\Games") != NULL);
#else
		"/Games") != NULL);
#endif

	assert(browser.count == 1 && findEntry(&browser, "inside.gam") == NULL);
	browserGoParent(&browser);
	assert(!strcmp(browser.directory, root));
	browserSetBiosOnly(&browser, false);
	assert(findEntry(&browser, "alpha.GAM"));

	struct BrowserEntry* game = findEntry(&browser, "alpha.GAM");
	assert(game);
	browser.selected = (size_t) (game - browser.entries);
	assert(browserSelectedFilePath(&browser, selected, sizeof(selected)));
	pathJoin(path, sizeof(path), root, "alpha.GAM");
	assert(!strcmp(selected, path));
	char tooSmall[2];
	assert(!browserSelectedFilePath(&browser, tooSmall, sizeof(tooSmall)));
	assert(!strcmp(browser.message, "FILE PATH TOO LONG"));
	assert(!browserSetDirectory(&browser,
#ifdef _WIN32
		"C:\\path\\that\\does\\not\\exist"));
#else
		"/path/that/does/not/exist"));
#endif
	assert(!strcmp(browser.directory, root));

	browserClearEntries(&browser);
	pathJoin(path, sizeof(path), games, "inside.gam"); unlink(path);
#ifdef _WIN32
	_rmdir(games);
	pathJoin(path, sizeof(path), root, "alpha.GAM"); _unlink(path);
	pathJoin(path, sizeof(path), root, "second.bin"); _unlink(path);
	pathJoin(path, sizeof(path), root, "archived.zip"); _unlink(path);
	pathJoin(path, sizeof(path), root, "notes.txt"); _unlink(path);
	pathJoin(path, sizeof(path), root, ".hidden.bin"); _unlink(path);
	pathJoin(path, sizeof(path), root, "fixture-bios.bin"); _unlink(path);
	_rmdir(root);
#else
	rmdir(games);
	pathJoin(path, sizeof(path), root, "alpha.GAM"); unlink(path);
	pathJoin(path, sizeof(path), root, "second.bin"); unlink(path);
	pathJoin(path, sizeof(path), root, "archived.zip"); unlink(path);
	pathJoin(path, sizeof(path), root, "notes.txt"); unlink(path);
	pathJoin(path, sizeof(path), root, ".hidden.bin"); unlink(path);
	pathJoin(path, sizeof(path), root, "fixture-bios.bin"); unlink(path);
	rmdir(root);
#endif
	return 0;
}
