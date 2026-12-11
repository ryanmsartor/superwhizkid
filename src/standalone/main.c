/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "core/gamate.h"
#include "browser.h"
#include "menubar.h"
#include "font.h"
#include "palette.h"
#include "lcd-presentation.h"

#include <SDL.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern const uint8_t embeddedSwkBios[GAMATE_BIOS_SIZE];

enum { AUDIO_STEREO, AUDIO_MONO, AUDIO_SPEAKER };
struct Config {
	unsigned palette, contrast, audio, ghosting, flicker, volume;
	bool muted;
	unsigned custom[5][3];
};

static void setColor(SDL_Renderer* renderer, Uint8 r, Uint8 g, Uint8 b) {
	SDL_SetRenderDrawColor(renderer, r, g, b, 255);
}

static void updateLcdFilters(const struct Config* config, uint32_t crc,
	struct SwkLcdPresentation* presentation) {
	static const unsigned darken[] = { 256, 256, 248, 240, 224, 208 };
	static const unsigned fade[] = { 256, 220, 184, 148, 112, 76 };
	unsigned flicker = config->flicker;
	if (flicker == 1) {
		const struct AutoProfile* profile = swkFindAutoProfile(crc);
		flicker = profile ? profile->flickerReduction : 1;
	} else if (flicker > 1) flicker--;
	swkLcdPresentationSetFilters(presentation, flicker, darken[config->ghosting],
		fade[config->ghosting]);
}

static bool setFullscreen(SDL_Window* window, bool* fullscreen, bool enable,
	int* windowedWidth, int* windowedHeight) {
	if (*fullscreen == enable) return true;
	if (enable) SDL_GetWindowSize(window, windowedWidth, windowedHeight);
	Uint32 flags = enable ? SDL_WINDOW_FULLSCREEN_DESKTOP : 0;
	if (SDL_SetWindowFullscreen(window, flags) != 0) {
		fprintf(stderr, "Could not change fullscreen mode: %s\n", SDL_GetError());
		return false;
	}
	*fullscreen = enable;
	if (!enable) SDL_SetWindowSize(window, *windowedWidth, *windowedHeight);
	return true;
}

static void updateMenuPause(bool wasOpen, const struct Menubar* menubar, bool* paused,
	bool* pausedBeforeMenu, SDL_AudioDeviceID audio) {
	bool isOpen = menubarIsOpen(menubar);
	if (!wasOpen && isOpen) {
		*pausedBeforeMenu = *paused;
		*paused = true;
		if (audio) SDL_ClearQueuedAudio(audio);
	} else if (wasOpen && !isOpen) {
		*paused = *pausedBeforeMenu;
		if (audio) SDL_ClearQueuedAudio(audio);
	}
}

static SDL_Rect gameDestinationRect(int windowWidth, int windowHeight, bool reserveMenuBar) {
	int menuOffset = reserveMenuBar ? MENUBAR_HEIGHT : 0;
	int availableHeight = windowHeight - menuOffset;
	if (availableHeight < 1) availableHeight = 1;
	float scaleX = (float) windowWidth / GAMATE_WIDTH;
	float scaleY = (float) availableHeight / GAMATE_HEIGHT;
	float scale = scaleX < scaleY ? scaleX : scaleY;
	int width = (int) (GAMATE_WIDTH * scale);
	int height = (int) (GAMATE_HEIGHT * scale);
	return (SDL_Rect) { (windowWidth - width) / 2,
		menuOffset + (availableHeight - height) / 2, width, height };
}

static void drawPausedBadge(SDL_Renderer* renderer, const SDL_Rect* gameRect) {
	int width = standaloneFontTextWidth("PAUSED") + 20;
	int height = 6 * STANDALONE_FONT_SCALE + 16;
	SDL_Rect badge = { gameRect->x + (gameRect->w - width) / 2,
		gameRect->y + (gameRect->h - height) / 2, width, height };
	setColor(renderer, 24, 29, 39);
	SDL_RenderFillRect(renderer, &badge);
	setColor(renderer, 91, 105, 126);
	SDL_RenderDrawRect(renderer, &badge);
	standaloneFontDrawText(renderer, "PAUSED", badge.x + 10,
		badge.y + (badge.h - 6 * STANDALONE_FONT_SCALE) / 2, 240, 243, 248);
}

static void requestQuit(bool* running, bool* promptActive, uint64_t* deadline,
	uint64_t now, uint64_t frequency) {
	if (*promptActive && now <= *deadline) {
		*running = false;
		return;
	}
	*promptActive = true;
	*deadline = now + frequency + frequency / 2;
}

static Uint8 quitPromptAlpha(bool* promptActive, uint64_t now, uint64_t deadline,
	uint64_t frequency) {
	if (!*promptActive) return 0;
	if (now <= deadline) return 255;
	uint64_t fadeDuration = frequency / 4;
	uint64_t fadeElapsed = now - deadline;
	if (!fadeDuration || fadeElapsed >= fadeDuration) {
		*promptActive = false;
		return 0;
	}
	return (Uint8) ((fadeDuration - fadeElapsed) * 255 / fadeDuration);
}

static void drawQuitPrompt(SDL_Renderer* renderer, int windowWidth, int windowHeight,
	Uint8 alpha) {
	if (!alpha) return;
	const char* text = "ESC AGAIN TO QUIT";
	int width = standaloneFontTextWidth(text) + 20;
	int height = 6 * STANDALONE_FONT_SCALE + 16;
	SDL_Rect popup = { (windowWidth - width) / 2,
		(windowHeight - height) / 2, width, height };
	SDL_BlendMode oldBlendMode;
	SDL_GetRenderDrawBlendMode(renderer, &oldBlendMode);
	SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
	SDL_SetRenderDrawColor(renderer, 24, 29, 39, alpha);
	SDL_RenderFillRect(renderer, &popup);
	SDL_SetRenderDrawColor(renderer, 91, 105, 126, alpha);
	SDL_RenderDrawRect(renderer, &popup);
	standaloneFontDrawTextAlpha(renderer, text, popup.x + 10,
		popup.y + (popup.h - 6 * STANDALONE_FONT_SCALE) / 2, 240, 243, 248, alpha);
	SDL_SetRenderDrawBlendMode(renderer, oldBlendMode);
}

static unsigned numberOption(const char* value, unsigned min, unsigned max, unsigned fallback) {
	char* end;
	unsigned long n = strtoul(value, &end, 10);
	return *value && !*end && n >= min && n <= max ? (unsigned) n : fallback;
}

static bool customOption(struct Config* config, const char* key, const char* value) {
	static const char* colors[] = { "shade0", "shade1", "shade2", "shade3", "ink" };
	static const char* channels[] = { "red", "green", "blue" };
	static const unsigned defaults[5][3] = {
		{31, 63, 31}, {21, 42, 21}, {10, 21, 10}, {0, 0, 0}, {0, 0, 0}
	};
	char name[64];
	for (unsigned i = 0; i < 5; i++) for (unsigned j = 0; j < 3; j++) {
		snprintf(name, sizeof(name), "superwhizkid_custom_%s_%s", colors[i], channels[j]);
		if (!strcmp(key, name)) {
			config->custom[i][j] = numberOption(value, 0, j == 1 ? 63 : 31, defaults[i][j]);
			return true;
		}
	}
	return false;
}

static void buildPalette(const struct Config* config, uint32_t crc, uint16_t output[4]) {
	uint16_t custom[5];
	for (unsigned i = 0; i < 5; ++i)
		custom[i] = (uint16_t) (config->custom[i][0] << 11 |
			config->custom[i][1] << 5 | config->custom[i][2]);
	const uint16_t* base = swkSelectPalette(config->palette, custom, crc, NULL);
	swkBuildContrastPalette(base, config->contrast, output);
}

static void refreshVideoOptions(const struct Config* config, uint32_t crc,
	struct SwkLcdPresentation* presentation, uint16_t palette[4]) {
	buildPalette(config, crc, palette);
	swkLcdPresentationBuildShades(presentation, palette);
	updateLcdFilters(config, crc, presentation);
}

static void updateMenubarSelection(struct Menubar* menubar, const struct Config* config) {
	static const unsigned paletteOptions[6] = {
		SWK_PALETTE_ORIGINAL, SWK_PALETTE_AUTO, SWK_PALETTE_ACCURATE,
		SWK_PALETTE_GREYSCALE, SWK_PALETTE_YELLOW_RGB, SWK_PALETTE_CUSTOM
	};
	int palette = -1;
	for (unsigned i = 0; i < sizeof(paletteOptions) / sizeof(*paletteOptions); ++i)
		if (paletteOptions[i] == config->palette) palette = (int) i;
	menubarSetVideoSelection(menubar, palette, (int) config->contrast - 1,
		(int) config->ghosting, (int) config->flicker);
	menubarSetAudioSelection(menubar,
		config->volume % 10 ? -1 : (int) config->volume,
		(int) config->audio, config->muted);
}

static bool createConfig(const char* path) {
	static const char defaults[] =
		"superwhizkid_palette = \"original\"\n"
		"superwhizkid_contrast = \"8\"\n"
		"superwhizkid_audio_output = \"stereo\"\n"
		"superwhizkid_volume = \"100\"\n"
		"superwhizkid_tap_latch = \"off\"\n"
		"superwhizkid_lcd_ghosting = \"off\"\n"
		"superwhizkid_flicker_reduction = \"off\"\n"
		"superwhizkid_debug_full_framebuffer = \"off\"\n"
		"superwhizkid_bios = \"umc\"\n"
		"superwhizkid_skip_intro = \"off\"\n"
		"superwhizkid_dual_mode = \"off\"\n"
		"superwhizkid_dual_screen = \"1P\"\n"
		"superwhizkid_composite_controls = \"specialized\"\n"
		"superwhizkid_custom_shade0_red = \"31\"\n"
		"superwhizkid_custom_shade0_green = \"63\"\n"
		"superwhizkid_custom_shade0_blue = \"31\"\n"
		"superwhizkid_custom_shade1_red = \"21\"\n"
		"superwhizkid_custom_shade1_green = \"42\"\n"
		"superwhizkid_custom_shade1_blue = \"21\"\n"
		"superwhizkid_custom_shade2_red = \"10\"\n"
		"superwhizkid_custom_shade2_green = \"21\"\n"
		"superwhizkid_custom_shade2_blue = \"10\"\n"
		"superwhizkid_custom_shade3_red = \"0\"\n"
		"superwhizkid_custom_shade3_green = \"0\"\n"
		"superwhizkid_custom_shade3_blue = \"0\"\n"
		"superwhizkid_custom_ink_red = \"0\"\n"
		"superwhizkid_custom_ink_green = \"0\"\n"
		"superwhizkid_custom_ink_blue = \"0\"\n";
	FILE* file = fopen(path, "wx");
	if (!file) {
		if (errno == EEXIST) return true;
		perror(path);
		return false;
	}
	bool ok = fputs(defaults, file) >= 0;
	if (fclose(file)) ok = false;
	if (!ok) {
		fprintf(stderr, "Could not write default config: %s\n", path);
		remove(path);
	}
	return ok;
}

static char* trim(char* text) {
	while (isspace((unsigned char) *text)) text++;
	char* end = text + strlen(text);
	while (end > text && isspace((unsigned char) end[-1])) *--end = '\0';
	return text;
}

static bool loadConfig(const char* path, struct Config* config) {
	FILE* file = fopen(path, "r");
	if (!file) { perror(path); return false; }
	char line[4096];
	unsigned number = 0;
	bool ok = true;
	while (fgets(line, sizeof(line), file)) {
		number++;
		if (!strchr(line, '\n') && !feof(file)) {
			fprintf(stderr, "Config line %u is too long\n", number);
			ok = false;
			break;
		}
		char* key = trim(line);
		if (!*key || *key == '#') continue;
		char* separator = strchr(key, '=');
		if (!separator) { fprintf(stderr, "Invalid config line %u\n", number); ok = false; break; }
		*separator = '\0';
		key = trim(key);
		char* value = trim(separator + 1);
		size_t length = strlen(value);
		if (length >= 2 && value[0] == '"' && value[length - 1] == '"') {
			value[length - 1] = '\0';
			value++;
		}
		if (!strcmp(key, "superwhizkid_audio_output")) {
			config->audio = !strcmp(value, "mono") ? AUDIO_MONO :
				!strcmp(value, "speaker") ? AUDIO_SPEAKER : AUDIO_STEREO;
		} else if (!strcmp(key, "superwhizkid_volume")) {
			config->volume = numberOption(value, 0, 100, 100);
		} else if (!strcmp(key, "superwhizkid_contrast")) {
			config->contrast = numberOption(value, 1, 16, 8);
		} else if (!strcmp(key, "superwhizkid_palette")) {
			config->palette = !strcmp(value, "accurate") ? SWK_PALETTE_ACCURATE :
				!strcmp(value, "greyscale") ? SWK_PALETTE_GREYSCALE :
				!strcmp(value, "yellow_rgb") ? SWK_PALETTE_YELLOW_RGB :
				!strcmp(value, "custom") ? SWK_PALETTE_CUSTOM :
				!strcmp(value, "auto") ? SWK_PALETTE_AUTO : SWK_PALETTE_ORIGINAL;
		} else if (!strcmp(key, "superwhizkid_lcd_ghosting")) {
			config->ghosting = !strcmp(value, "off") ? 0 : numberOption(value, 1, 5, 0);
		} else if (!strcmp(key, "superwhizkid_flicker_reduction")) {
			unsigned frames = numberOption(value, 1, 3, 0);
			config->flicker = !strcmp(value, "auto") ? 1 : !strcmp(value, "off") ? 0 :
				frames ? frames + 1 : 0;
		} else if (customOption(config, key, value)) {
			/* Custom channels are retained even when another palette is selected. */
		} else if (!strncmp(key, "superwhizkid_", 13)) {
			fprintf(stderr, "Config option %s=%s is not supported by standalone\n", key, value);
		}
	}
	if (ferror(file)) { perror(path); ok = false; }
	if (fclose(file)) { perror(path); ok = false; }
	return ok;
}

static uint8_t* readFile(const char* path, size_t* size) {
	FILE* file = fopen(path, "rb");
	if (!file) return NULL;
	if (fseek(file, 0, SEEK_END)) { fclose(file); return NULL; }
	long length = ftell(file);
	if (length <= 0 || fseek(file, 0, SEEK_SET)) { fclose(file); return NULL; }
	uint8_t* data = malloc((size_t) length);
	if (!data || fread(data, 1, (size_t) length, file) != (size_t) length) {
		free(data);
		fclose(file);
		return NULL;
	}
	fclose(file);
	*size = (size_t) length;
	return data;
}

static void browserEnsureVisible(struct Browser* browser, unsigned visibleRows) {
	if (!visibleRows) visibleRows = 1;
	if (browser->selected < browser->top) browser->top = browser->selected;
	if (browser->selected >= browser->top + visibleRows)
		browser->top = browser->selected - visibleRows + 1;
}

static void drawBrowserText(SDL_Renderer* renderer, const char* text, int x, int y,
	int maxWidth, Uint8 r, Uint8 g, Uint8 b, bool keepTail) {
	char clipped[256];
	size_t length = strlen(text);
	size_t maxChars = maxWidth > 0 ? (size_t) maxWidth / (6 * STANDALONE_FONT_SCALE) : 0;
	if (maxChars >= sizeof(clipped)) maxChars = sizeof(clipped) - 1;
	const char* start = text;
	if (length > maxChars) {
		if (keepTail) start += length - maxChars;
		length = maxChars;
	}
	memcpy(clipped, start, length);
	clipped[length] = '\0';
	standaloneFontDrawText(renderer, clipped, x, y, r, g, b);
}

static void browserLayout(int windowWidth, int windowHeight, SDL_Rect* panel,
	int* listTop, unsigned* visibleRows) {
	int width = windowWidth - 16;
	int height = windowHeight - MENUBAR_HEIGHT - 16;
	if (width < 1) width = 1;
	if (height < 1) height = 1;
	*panel = (SDL_Rect) { 8, MENUBAR_HEIGHT + 8, width, height };
	*listTop = panel->y + 58;
	int listHeight = panel->y + panel->h - 42 - *listTop;
	*visibleRows = listHeight > 0 ? (unsigned) (listHeight / MENUBAR_ENTRY_HEIGHT) : 1;
}

static SDL_Rect panelCloseButton(SDL_Rect panel) {
	return (SDL_Rect) { panel.x + panel.w - 32, panel.y + 5, 24, 18 };
}

static bool pointInRect(int x, int y, SDL_Rect rect) {
	return x >= rect.x && x < rect.x + rect.w && y >= rect.y && y < rect.y + rect.h;
}

static void drawPanelCloseButton(SDL_Renderer* renderer, SDL_Rect button) {
	int mouseX, mouseY;
	SDL_GetMouseState(&mouseX, &mouseY);
	bool hovered = mouseX >= button.x && mouseX < button.x + button.w &&
		mouseY >= button.y && mouseY < button.y + button.h;
	setColor(renderer, hovered ? 112 : 58, hovered ? 65 : 68, hovered ? 75 : 80);
	SDL_RenderFillRect(renderer, &button);
	setColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &button);
	standaloneFontDrawText(renderer, "X", button.x + 6, button.y + 3, 240, 243, 248);
}

static void drawBrowser(SDL_Renderer* renderer, struct Browser* browser,
	int windowWidth, int windowHeight) {
	SDL_Rect panel;
	int listTop;
	unsigned visibleRows;
	browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
	browserEnsureVisible(browser, visibleRows);
	setColor(renderer, 31, 36, 47);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 83, 91, 108);
	SDL_RenderDrawRect(renderer, &panel);
	standaloneFontDrawText(renderer, "LOAD GAME", panel.x + 10, panel.y + 8, 240, 243, 248);
	drawPanelCloseButton(renderer, panelCloseButton(panel));
	drawBrowserText(renderer, browser->directory, panel.x + 10, panel.y + 30,
		panel.w - 20, 174, 185, 201, true);
	setColor(renderer, 60, 67, 80);
	SDL_RenderDrawLine(renderer, panel.x + 8, panel.y + 50, panel.x + panel.w - 8, panel.y + 50);
	for (unsigned row = 0; row < visibleRows; ++row) {
		size_t index = browser->top + row;
		if (index >= browser->count) break;
		int y = listTop + (int) row * MENUBAR_ENTRY_HEIGHT;
		if (index == browser->selected) {
			SDL_Rect highlight = { panel.x + 4, y, panel.w - 8, MENUBAR_ENTRY_HEIGHT };
			setColor(renderer, 68, 81, 101);
			SDL_RenderFillRect(renderer, &highlight);
		}
		bool isDirectory = browser->entries[index].directory;
		const char* prefix = isDirectory ? "DIR " : "ROM ";
		standaloneFontDrawText(renderer, prefix, panel.x + 10, y + 3,
			isDirectory ? 238 : 169, isDirectory ? 222 : 220, isDirectory ? 142 : 174);
		drawBrowserText(renderer, browser->entries[index].name,
			panel.x + 10 + standaloneFontTextWidth(prefix) + 8, y + 3,
			panel.w - 20 - standaloneFontTextWidth(prefix) - 8, 220, 225, 233, false);
	}
	if (browser->message[0])
		drawBrowserText(renderer, browser->message, panel.x + 10, panel.y + panel.h - 34,
			panel.w - 20, 238, 173, 124, false);
	else
		standaloneFontDrawText(renderer, "ENTER OPEN ESC CANCEL", panel.x + 10,
			panel.y + panel.h - 34, 174, 185, 201);
}

static int browserMouseEntry(struct Browser* browser, int windowWidth, int windowHeight,
	int x, int y) {
	SDL_Rect panel;
	int listTop;
	unsigned visibleRows;
	browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
	if (x < panel.x || x >= panel.x + panel.w || y < listTop ||
		y >= listTop + (int) visibleRows * MENUBAR_ENTRY_HEIGHT) return -1;
	size_t index = browser->top + (unsigned) ((y - listTop) / MENUBAR_ENTRY_HEIGHT);
	return index < browser->count ? (int) index : -1;
}

static bool activateBrowserSelection(struct Browser* browser, struct Gamate* gamate,
	const uint8_t* bios, size_t biosSize, struct Config* config, uint32_t* crc,
	uint16_t palette[4]) {
	char path[PATH_MAX];
	if (!browserSelectedRomPath(browser, path, sizeof(path))) return false;
	size_t romSize = 0;
	uint8_t* rom = readFile(path, &romSize);
	if (!rom) {
		browserSetMessage(browser, "CANNOT READ GAME");
		return false;
	}
	bool loaded = gamateLoad(gamate, rom, romSize, bios, biosSize);
	if (loaded) {
		*crc = swkCartridgeCrc32(rom, romSize);
		buildPalette(config, *crc, palette);
		browserSetMessage(browser, "");
	} else {
		browserSetMessage(browser, "INVALID GAME FILE");
	}
	free(rom);
	return loaded;
}

static SDL_Rect customPaletteEditorRect(int windowWidth, int windowHeight) {
	int width = windowWidth < 500 ? windowWidth - 16 : 484;
	int height = windowHeight < 250 ? windowHeight - MENUBAR_HEIGHT - 16 : 224;
	if (width < 1) width = 1;
	if (height < 1) height = 1;
	return (SDL_Rect) { (windowWidth - width) / 2,
		MENUBAR_HEIGHT + (windowHeight - MENUBAR_HEIGHT - height) / 2, width, height };
}

static SDL_Rect customPaletteBarRect(SDL_Rect panel, unsigned color, unsigned channel) {
	int labelWidth = 88;
	int channelWidth = (panel.w - labelWidth - 20) / 3;
	int x = panel.x + labelWidth + (int) channel * channelWidth + 5;
	int y = panel.y + 46 + (int) color * 27;
	return (SDL_Rect) { x, y + 4, channelWidth - 30, 12 };
}

static void drawCustomPaletteEditor(SDL_Renderer* renderer, int windowWidth, int windowHeight,
	const struct Config* config) {
	static const char* const names[5] = { "SHADE 0", "SHADE 1", "SHADE 2", "SHADE 3", "INK" };
	static const char* const channels[3] = { "R", "G", "B" };
	static const unsigned maximum[3] = { 31, 63, 31 };
	SDL_Rect panel = customPaletteEditorRect(windowWidth, windowHeight);
	setColor(renderer, 31, 36, 47);
	SDL_RenderFillRect(renderer, &panel);
	setColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &panel);
	standaloneFontDrawText(renderer, "CUSTOM PALETTE", panel.x + 10, panel.y + 8,
		240, 243, 248);
	drawPanelCloseButton(renderer, panelCloseButton(panel));
	int labelWidth = 88;
	int channelWidth = (panel.w - labelWidth - 20) / 3;
	for (unsigned channel = 0; channel < 3; ++channel)
		standaloneFontDrawText(renderer, channels[channel],
			panel.x + labelWidth + channel * channelWidth + 5, panel.y + 28,
			174, 185, 201);
	for (unsigned color = 0; color < 5; ++color) {
		int y = panel.y + 46 + color * 27;
		standaloneFontDrawText(renderer, names[color], panel.x + 10, y + 5,
			220, 225, 233);
		for (unsigned channel = 0; channel < 3; ++channel) {
			int x = panel.x + labelWidth + channel * channelWidth + 5;
			int value = (int) config->custom[color][channel];
			SDL_Rect track = customPaletteBarRect(panel, color, channel);
			int barWidth = track.w;
			setColor(renderer, 55, 62, 75);
			SDL_RenderFillRect(renderer, &track);
			SDL_Rect fill = track;
			fill.w = barWidth * value / (int) maximum[channel];
			setColor(renderer, channel == 0 ? 175 : channel == 1 ? 150 : 160,
				channel == 1 ? 205 : 165, channel == 2 ? 220 : 165);
			SDL_RenderFillRect(renderer, &fill);
			char number[4];
			snprintf(number, sizeof(number), "%u", config->custom[color][channel]);
			standaloneFontDrawText(renderer, number, x + barWidth + 5, y + 5,
				220, 225, 233);
		}
	}
	standaloneFontDrawText(renderer, "DRAG TO SET  ESC TO CLOSE",
		panel.x + 10, panel.y + panel.h - 16, 174, 185, 201);
}

static bool customPaletteBarAt(int windowWidth, int windowHeight, int mouseX, int mouseY,
	int* color, int* channel) {
	SDL_Rect panel = customPaletteEditorRect(windowWidth, windowHeight);
	for (int i = 0; i < 5; ++i) for (int j = 0; j < 3; ++j) {
		SDL_Rect bar = customPaletteBarRect(panel, (unsigned) i, (unsigned) j);
		if (mouseX >= bar.x && mouseX < bar.x + bar.w &&
			mouseY >= bar.y && mouseY < bar.y + bar.h) {
			*color = i;
			*channel = j;
			return true;
		}
	}
	return false;
}

static bool setCustomPaletteFromDrag(struct Config* config, int windowWidth, int windowHeight,
	int color, int channel, int mouseX) {
	if (color < 0 || color >= 5 || channel < 0 || channel >= 3) return false;
	static const unsigned maximum[3] = { 31, 63, 31 };
	SDL_Rect bar = customPaletteBarRect(customPaletteEditorRect(windowWidth, windowHeight),
		(unsigned) color, (unsigned) channel);
	if (bar.w <= 1) return false;
	int position = mouseX - bar.x;
	if (position < 0) position = 0;
	if (position >= bar.w) position = bar.w - 1;
	unsigned value = (unsigned) (position * (int) maximum[channel] / (bar.w - 1));
	if (value == config->custom[color][channel]) return false;
	config->custom[color][channel] = value;
	return true;
}

static uint8_t readButtons(void) {
	const Uint8* keys = SDL_GetKeyboardState(NULL);
	const SDL_Scancode mapping[8] = { SDL_SCANCODE_UP, SDL_SCANCODE_DOWN,
		SDL_SCANCODE_LEFT, SDL_SCANCODE_RIGHT, SDL_SCANCODE_X, SDL_SCANCODE_Z,
		SDL_SCANCODE_RETURN, SDL_SCANCODE_RSHIFT };
	uint8_t buttons = 0xff;
	for (unsigned i = 0; i < 8; ++i)
		if (keys[mapping[i]]) buttons &= (uint8_t) ~(1u << i);
	return buttons;
}

int main(int argc, char** argv) {
	const char* configPath = NULL;
	const char* biosPath = NULL;
	const char* cartridgePath = NULL;
	const char* positional[2];
	unsigned positionalCount = 0;
	bool invalidArgs = false;
	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "--config") && i + 1 < argc && !configPath)
			configPath = argv[++i];
		else if (!strcmp(argv[i], "--bios") && i + 1 < argc && !biosPath)
			biosPath = argv[++i];
		else if (!strcmp(argv[i], "--game") && i + 1 < argc && !cartridgePath)
			cartridgePath = argv[++i];
		else if (argv[i][0] != '-' && positionalCount < 2)
			positional[positionalCount++] = argv[i];
		else {
			invalidArgs = true;
			break;
		}
	}
	if (positionalCount && (biosPath || cartridgePath)) invalidArgs = true;
	if (positionalCount == 1) biosPath = positional[0];
	if (positionalCount == 2) {
		biosPath = positional[0];
		cartridgePath = positional[1];
	}
	if (invalidArgs) {
		fprintf(stderr, "Usage: %s [--config FILE] [--bios BIOS] [--game CARTRIDGE] "
			"[BIOS [CARTRIDGE]]\n", argv[0]);
		return 2;
	}
	struct Config config = { .contrast = 8, .volume = 100, .custom = {
		{31, 63, 31}, {21, 42, 21}, {10, 21, 10}, {0, 0, 0}, {0, 0, 0} } };
	char* basePath = NULL;
	char* implicitPath = NULL;
	if (!configPath) {
		basePath = SDL_GetBasePath();
		if (!basePath) {
			fprintf(stderr, "Could not find executable directory: %s\n", SDL_GetError());
			return 1;
		}
		size_t length = strlen(basePath) + sizeof("superwhizkid.opt");
		implicitPath = malloc(length);
		if (implicitPath) snprintf(implicitPath, length, "%ssuperwhizkid.opt", basePath);
		SDL_free(basePath);
		if (!implicitPath) { fprintf(stderr, "Out of memory\n"); return 1; }
		configPath = implicitPath;
	}
	bool configOk = createConfig(configPath) && loadConfig(configPath, &config);
	free(implicitPath);
	if (!configOk) return 1;
	size_t biosSize = GAMATE_BIOS_SIZE, romSize = 0;
	uint8_t* biosFile = NULL;
	const uint8_t* bios = embeddedSwkBios;
	if (!biosPath) {
		fprintf(stderr, "Using embedded SWK BIOS.\n");
	} else {
		size_t candidateSize = 0;
		biosFile = readFile(biosPath, &candidateSize);
		if (biosFile && candidateSize == GAMATE_BIOS_SIZE) {
			bios = biosFile;
			biosSize = candidateSize;
		} else {
			fprintf(stderr, "Could not load a valid BIOS from %s; using embedded SWK BIOS.\n",
				biosPath);
			free(biosFile);
			biosFile = NULL;
		}
	}
	uint8_t* rom = cartridgePath ? readFile(cartridgePath, &romSize) : NULL;
	if (cartridgePath && !rom) {
		fprintf(stderr, "Could not read cartridge: %s\n", cartridgePath);
		free(biosFile);
		return 1;
	}
	struct Gamate g;
	gamateInit(&g);
	bool loaded = rom && gamateLoad(&g, rom, romSize, bios, biosSize);
	uint32_t crc = loaded ? swkCartridgeCrc32(rom, romSize) : 0;
	if (rom && !loaded) {
		fprintf(stderr, "Could not load cartridge.\n");
		free(biosFile);
		free(rom);
		gamateFree(&g);
		return 1;
	}
	/* Keep the BIOS for cartridges selected later in the file browser. */
	free(rom);
	if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
		fprintf(stderr, "SDL initialization failed: %s\n", SDL_GetError());
		free(biosFile);
		gamateFree(&g);
		return 1;
	}
	SDL_Window* window = SDL_CreateWindow("superwhizkid v" SUPERWHIZKID_VERSION,
		SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
		GAMATE_WIDTH * 4, GAMATE_HEIGHT * 4 + MENUBAR_HEIGHT, SDL_WINDOW_RESIZABLE);
	if (window) SDL_SetWindowMinimumSize(window, menubarMinimumWidth(), GAMATE_HEIGHT + MENUBAR_HEIGHT);
	SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "nearest");
	SDL_Renderer* renderer = window ? SDL_CreateRenderer(window, -1, 0) : NULL;
	SDL_Texture* texture = renderer ? SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB565,
		SDL_TEXTUREACCESS_STREAMING, GAMATE_WIDTH, GAMATE_HEIGHT) : NULL;
	if (!texture) {
		fprintf(stderr, "Could not create display: %s\n", SDL_GetError());
		if (renderer) SDL_DestroyRenderer(renderer);
		if (window) SDL_DestroyWindow(window);
		SDL_Quit();
		free(biosFile);
		gamateFree(&g);
		return 1;
	}
	int windowWidth, windowHeight;
	SDL_GetWindowSize(window, &windowWidth, &windowHeight);
	int windowedWidth = windowWidth, windowedHeight = windowHeight;
	bool fullscreen = false;
	SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
	int logicalWidth = windowWidth, logicalHeight = windowHeight;
	SDL_AudioSpec desired = { 0 };
	desired.freq = 48000;
	desired.format = AUDIO_S16SYS;
	desired.channels = 2;
	desired.samples = 1024;
	SDL_AudioDeviceID audio = SDL_OpenAudioDevice(NULL, 0, &desired, NULL, 0);
	if (!audio) fprintf(stderr, "Audio unavailable: %s\n", SDL_GetError());
	else SDL_PauseAudioDevice(audio, 0);
	int16_t samples[2048 * 2];
	gamateSetAudio(&g, samples, 2048, 48000);
	uint16_t pixels[GAMATE_WIDTH * GAMATE_HEIGHT];
	uint16_t palette[4];
	struct SwkLcdPresentation lcdPresentation;
	swkLcdPresentationInit(&lcdPresentation);
	refreshVideoOptions(&config, crc, &lcdPresentation, palette);
	int32_t speakerBass = 0, speakerTreble[2] = { 0, 0 };
	bool running = true, paused = false;
	struct Menubar menubar;
	menubarInit(&menubar);
	bool pausedBeforeMenu = false;
	bool customPaletteOpen = false, customPaletteWasPaused = false;
	int customPaletteDragColor = -1, customPaletteDragChannel = -1;
	struct Browser browser;
	browserInit(&browser);
	bool browserOpen = !loaded, browserWasPaused = false;
	if (browserOpen) paused = true;
	uint64_t nextFrame = SDL_GetPerformanceCounter();
	const uint64_t frequency = SDL_GetPerformanceFrequency();
	bool quitPromptActive = false;
	uint64_t quitPromptDeadline = 0;
	while (running) {
		SDL_Event event;
		while (SDL_PollEvent(&event)) {
			if (event.type == SDL_QUIT) running = false;
			if (event.type == SDL_WINDOWEVENT &&
				(event.window.event == SDL_WINDOWEVENT_SIZE_CHANGED ||
				 event.window.event == SDL_WINDOWEVENT_RESIZED)) {
				SDL_GetWindowSize(window, &windowWidth, &windowHeight);
				if (!fullscreen && windowWidth > 0 && windowHeight > 0) {
					windowedWidth = windowWidth;
					windowedHeight = windowHeight;
				}
				if (windowWidth > 0 && windowHeight > 0 &&
					(windowWidth != logicalWidth || windowHeight != logicalHeight)) {
					SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
					logicalWidth = windowWidth;
					logicalHeight = windowHeight;
				}
			}
			if (browserOpen) {
				if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) {
					SDL_Rect panel;
					int listTop;
					unsigned visibleRows;
					browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
					if (pointInRect(event.button.x, event.button.y, panelCloseButton(panel))) {
						browserOpen = false;
						paused = browserWasPaused;
						quitPromptActive = false;
						if (audio) SDL_ClearQueuedAudio(audio);
					} else {
						int index = browserMouseEntry(&browser, windowWidth, windowHeight,
							event.button.x, event.button.y);
						if (index >= 0) {
							browser.selected = (size_t) index;
							if (event.button.clicks >= 2 && activateBrowserSelection(&browser,
								&g, bios, biosSize, &config, &crc, palette)) {
								loaded = true;
								browserOpen = false;
								paused = false;
								refreshVideoOptions(&config, crc, &lcdPresentation, palette);
								swkLcdPresentationSnap(&lcdPresentation, 0);
								speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
								if (audio) SDL_ClearQueuedAudio(audio);
							}
						}
					}
				}
				if (event.type == SDL_KEYDOWN && !event.key.repeat) {
					if (event.key.keysym.sym == SDLK_ESCAPE) {
						if (loaded) {
							browserOpen = false;
							paused = browserWasPaused;
						} else {
							requestQuit(&running, &quitPromptActive, &quitPromptDeadline,
								SDL_GetPerformanceCounter(), frequency);
						}
					} else if (event.key.keysym.sym == SDLK_UP && browser.count) {
					if (browser.selected) browser.selected--;
					else browser.selected = browser.count - 1;
				} else if (event.key.keysym.sym == SDLK_DOWN && browser.count) {
					browser.selected = (browser.selected + 1) % browser.count;
					} else if (event.key.keysym.sym == SDLK_BACKSPACE ||
						event.key.keysym.sym == SDLK_LEFT || event.key.keysym.sym == SDLK_z) {
					browserGoParent(&browser);
					} else if ((event.key.keysym.sym == SDLK_RETURN ||
						event.key.keysym.sym == SDLK_x || event.key.keysym.sym == SDLK_SPACE) &&
						browser.count) {
					if (activateBrowserSelection(&browser, &g, bios, biosSize,
						&config, &crc, palette)) {
						loaded = true;
						browserOpen = false;
						paused = false;
						refreshVideoOptions(&config, crc, &lcdPresentation, palette);
						swkLcdPresentationSnap(&lcdPresentation, 0);
						speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
						if (audio) SDL_ClearQueuedAudio(audio);
					}
				}
				}
				continue;
			}
			if (customPaletteOpen) {
				if (event.type == SDL_KEYDOWN && !event.key.repeat &&
					event.key.keysym.sym == SDLK_ESCAPE) {
					customPaletteOpen = false;
					customPaletteDragColor = customPaletteDragChannel = -1;
					SDL_CaptureMouse(SDL_FALSE);
					paused = customPaletteWasPaused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT &&
					pointInRect(event.button.x, event.button.y,
						panelCloseButton(customPaletteEditorRect(windowWidth, windowHeight)))) {
					customPaletteOpen = false;
					customPaletteDragColor = customPaletteDragChannel = -1;
					SDL_CaptureMouse(SDL_FALSE);
					paused = customPaletteWasPaused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (customPaletteOpen && event.type == SDL_MOUSEBUTTONDOWN &&
					event.button.button == SDL_BUTTON_LEFT &&
					customPaletteBarAt(windowWidth, windowHeight, event.button.x, event.button.y,
						&customPaletteDragColor, &customPaletteDragChannel)) {
					SDL_CaptureMouse(SDL_TRUE);
					if (setCustomPaletteFromDrag(&config, windowWidth, windowHeight,
						customPaletteDragColor, customPaletteDragChannel, event.button.x))
						refreshVideoOptions(&config, crc, &lcdPresentation, palette);
				}
				if (event.type == SDL_MOUSEMOTION && customPaletteDragColor >= 0 &&
					setCustomPaletteFromDrag(&config, windowWidth, windowHeight,
						customPaletteDragColor, customPaletteDragChannel, event.motion.x))
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
				if (event.type == SDL_MOUSEBUTTONUP && event.button.button == SDL_BUTTON_LEFT &&
					customPaletteDragColor >= 0) {
					customPaletteDragColor = customPaletteDragChannel = -1;
					SDL_CaptureMouse(SDL_FALSE);
				}
				continue;
			}
			if (event.type == SDL_MOUSEMOTION)
				menubarHandleMotion(&menubar, event.motion.x, event.motion.y, windowWidth,
					menubarIsOpen(&menubar) ? pausedBeforeMenu : paused);
			if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) {
				bool menuWasOpen = menubarIsOpen(&menubar);
				int action = menubarHandleClick(&menubar, event.button.x, event.button.y,
					windowWidth, menuWasOpen ? pausedBeforeMenu : paused);
				updateMenuPause(menuWasOpen, &menubar, &paused, &pausedBeforeMenu, audio);
				if (!menuWasOpen && menubarIsOpen(&menubar)) quitPromptActive = false;
				if (action == MENUBAR_ACTION_PAUSE) {
					paused = !pausedBeforeMenu;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_RESET) {
					gamateReset(&g);
					swkLcdPresentationSnap(&lcdPresentation, 0);
					paused = false;
					speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_FULLSCREEN) {
					setFullscreen(window, &fullscreen, !fullscreen, &windowedWidth, &windowedHeight);
				} else if (action > MENUBAR_ACTION_SCALE_BASE && action < MENUBAR_ACTION_FULLSCREEN) {
					int scale = action - MENUBAR_ACTION_SCALE_BASE;
					int width = GAMATE_WIDTH * scale;
					int height = GAMATE_HEIGHT * scale + MENUBAR_HEIGHT;
					if (width < menubarMinimumWidth()) width = menubarMinimumWidth();
					if (!fullscreen || setFullscreen(window, &fullscreen, false,
							&windowedWidth, &windowedHeight)) {
						windowedWidth = width;
						windowedHeight = height;
						SDL_SetWindowSize(window, windowedWidth, windowedHeight);
					}
				} else if (action >= MENUBAR_ACTION_PALETTE_BASE &&
					action < MENUBAR_ACTION_PALETTE_BASE + 6) {
					static const unsigned paletteMap[6] = {
						SWK_PALETTE_ORIGINAL, SWK_PALETTE_AUTO, SWK_PALETTE_ACCURATE,
						SWK_PALETTE_GREYSCALE, SWK_PALETTE_YELLOW_RGB, SWK_PALETTE_CUSTOM
					};
					config.palette = paletteMap[action - MENUBAR_ACTION_PALETTE_BASE];
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
				} else if (action >= MENUBAR_ACTION_CONTRAST_BASE + 1 &&
					action <= MENUBAR_ACTION_CONTRAST_BASE + 16) {
					config.contrast = (unsigned) (action - MENUBAR_ACTION_CONTRAST_BASE);
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
				} else if (action >= MENUBAR_ACTION_GHOSTING_BASE &&
					action <= MENUBAR_ACTION_GHOSTING_BASE + 5) {
					config.ghosting = (unsigned) (action - MENUBAR_ACTION_GHOSTING_BASE);
					updateLcdFilters(&config, crc, &lcdPresentation);
				} else if (action >= MENUBAR_ACTION_FLICKER_BASE &&
					action <= MENUBAR_ACTION_FLICKER_BASE + 4) {
					config.flicker = (unsigned) (action - MENUBAR_ACTION_FLICKER_BASE);
					updateLcdFilters(&config, crc, &lcdPresentation);
				} else if (action >= MENUBAR_ACTION_VOLUME_BASE &&
					action <= MENUBAR_ACTION_VOLUME_BASE + 100 &&
					(action - MENUBAR_ACTION_VOLUME_BASE) % 10 == 0) {
					config.volume = (unsigned) (action - MENUBAR_ACTION_VOLUME_BASE);
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action >= MENUBAR_ACTION_AUDIO_OUTPUT_BASE &&
					action < MENUBAR_ACTION_AUDIO_OUTPUT_BASE + 3) {
					config.audio = (unsigned) (action - MENUBAR_ACTION_AUDIO_OUTPUT_BASE);
					speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_MUTE_TOGGLE) {
					config.muted = !config.muted;
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_CUSTOM_PALETTE) {
					config.palette = SWK_PALETTE_CUSTOM;
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
					customPaletteWasPaused = paused;
					paused = true;
					customPaletteOpen = true;
					quitPromptActive = false;
				} else if (action == MENUBAR_ACTION_LOAD) {
					browserWasPaused = pausedBeforeMenu;
					paused = true;
					if (audio) SDL_ClearQueuedAudio(audio);
					browserRefresh(&browser);
					browserOpen = true;
					quitPromptActive = false;
				}
			}
			if (event.type == SDL_KEYDOWN && !event.key.repeat) {
				if (event.key.keysym.sym == SDLK_ESCAPE) {
					if (menubarIsOpen(&menubar)) {
						bool menuWasOpen = true;
						menubarClose(&menubar);
						updateMenuPause(menuWasOpen, &menubar, &paused, &pausedBeforeMenu, audio);
					}
					else requestQuit(&running, &quitPromptActive, &quitPromptDeadline,
						SDL_GetPerformanceCounter(), frequency);
				}
				if (event.key.keysym.sym == SDLK_F10) {
					bool menuWasOpen = menubarIsOpen(&menubar);
					menubarToggleGame(&menubar);
					updateMenuPause(menuWasOpen, &menubar, &paused, &pausedBeforeMenu, audio);
					if (!menuWasOpen && menubarIsOpen(&menubar)) quitPromptActive = false;
				}
				if (event.key.keysym.sym == SDLK_F11)
					setFullscreen(window, &fullscreen, !fullscreen, &windowedWidth, &windowedHeight);
				if (event.key.keysym.sym == SDLK_p) {
					if (menubarIsOpen(&menubar)) pausedBeforeMenu = !pausedBeforeMenu;
					else paused = !paused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_F2) {
					gamateReset(&g);
					swkLcdPresentationSnap(&lcdPresentation, 0);
					if (menubarIsOpen(&menubar)) pausedBeforeMenu = false;
					else paused = false;
					speakerBass = speakerTreble[0] = speakerTreble[1] = 0;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_q && config.contrast > 1) {
					config.contrast--;
					buildPalette(&config, crc, palette);
				}
				if (event.key.keysym.sym == SDLK_w && config.contrast < 16) {
					config.contrast++;
					buildPalette(&config, crc, palette);
				}
			}
		}
		if (!running) break;
		g.buttons = readButtons();
		if (!paused) {
			gamateRunFrame(&g);
			size_t frames = g.audioCount < g.audioCapacity ? g.audioCount : g.audioCapacity;
			for (size_t i = 0; i < frames; i++) {
				int32_t left = samples[i * 2];
				int32_t right = samples[i * 2 + 1];
				if (config.audio != AUDIO_STEREO) {
					int32_t mixed = (left + right) / 2;
					if (config.audio == AUDIO_SPEAKER) {
						speakerBass += (mixed - speakerBass) * 1262 / 32768;
						mixed -= speakerBass;
						for (unsigned stage = 0; stage < 2; stage++) {
							speakerTreble[stage] += (mixed - speakerTreble[stage]) * 17828 / 32768;
							mixed = speakerTreble[stage];
						}
						int32_t driven = mixed * 13 / 8;
						int32_t sign = driven < 0 ? -1 : 1;
						int32_t magnitude = driven < 0 ? -driven : driven;
						if (magnitude > 15360) {
							int32_t excess = magnitude - 15360;
							magnitude = 15360 + excess * 15360 / (excess + 15360);
						}
						mixed = magnitude * sign;
					}
					left = right = mixed;
				}
				if (config.muted) left = right = 0;
				else {
					left = left * (int32_t) config.volume / 100;
					right = right * (int32_t) config.volume / 100;
				}
				if (left > 32767) left = 32767;
				if (left < -32768) left = -32768;
				if (right > 32767) right = 32767;
				if (right < -32768) right = -32768;
				samples[i * 2] = (int16_t) left;
				samples[i * 2 + 1] = (int16_t) right;
			}
			if (audio && SDL_GetQueuedAudioSize(audio) < 48000 * 4 / 5)
				SDL_QueueAudio(audio, samples, (Uint32) (frames * 4));
		}
		swkLcdPresentationRender(&lcdPresentation, g.frameBuffer, 0, pixels, palette);
		SDL_UpdateTexture(texture, NULL, pixels, GAMATE_WIDTH * sizeof(*pixels));
		setColor(renderer, 40, 44, 54);
		SDL_RenderClear(renderer);
		SDL_GetWindowSize(window, &windowWidth, &windowHeight);
		if (windowWidth > 0 && windowHeight > 0) {
			if (windowWidth != logicalWidth || windowHeight != logicalHeight) {
				SDL_RenderSetLogicalSize(renderer, windowWidth, windowHeight);
				logicalWidth = windowWidth;
				logicalHeight = windowHeight;
			}
			int mouseY;
			SDL_GetMouseState(NULL, &mouseY);
			bool menuBarVisible = !fullscreen || menubarIsOpen(&menubar) || mouseY < MENUBAR_HEIGHT;
			updateMenubarSelection(&menubar, &config);
			SDL_Rect gameRect = gameDestinationRect(windowWidth, windowHeight, !fullscreen);
			SDL_RenderCopy(renderer, texture, NULL, &gameRect);
			if (paused) drawPausedBadge(renderer, &gameRect);
			if (menuBarVisible)
				menubarDraw(renderer, &menubar, windowWidth,
					menubarIsOpen(&menubar) ? pausedBeforeMenu : paused);
			if (browserOpen) drawBrowser(renderer, &browser, windowWidth, windowHeight);
			if (customPaletteOpen)
				drawCustomPaletteEditor(renderer, windowWidth, windowHeight, &config);
			Uint8 promptAlpha = quitPromptAlpha(&quitPromptActive,
				SDL_GetPerformanceCounter(), quitPromptDeadline, frequency);
			drawQuitPrompt(renderer, windowWidth, windowHeight, promptAlpha);
		}
		SDL_RenderPresent(renderer);
		nextFrame += frequency * GAMATE_CLOCKS_PER_FRAME / 4433000;
		uint64_t now = SDL_GetPerformanceCounter();
		if (nextFrame > now) SDL_Delay((Uint32) ((nextFrame - now) * 1000 / frequency));
		else if (now - nextFrame > frequency / 4) nextFrame = now;
	}
	if (audio) SDL_CloseAudioDevice(audio);
	SDL_DestroyTexture(texture);
	SDL_DestroyRenderer(renderer);
	SDL_DestroyWindow(window);
	SDL_Quit();
	browserClearEntries(&browser);
	free(biosFile);
	gamateFree(&g);
	return 0;
}
