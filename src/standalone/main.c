/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "core/gamate.h"
#include "browser.h"
#include "controls.h"
#include "menubar.h"
#include "font.h"
#include "palette.h"
#include "lcd-presentation.h"
#include "audio-presentation.h"
#include "debug-presentation.h"
#include "input-presentation.h"
#include "zip-rom.h"
#include "link-mode.h"
#include "memorymap.h"
#include "vrammap.h"
#include "registers.h"
#include "terminus-font.h"

#include <SDL.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#include <direct.h>
#include <windows.h>
#endif

extern const uint8_t embeddedSwkBios[GAMATE_BIOS_SIZE];

struct Config {
	unsigned palette, contrast, audio, ghosting, flicker, maxFastForwardSpeed;
	unsigned custom[5][3];
	bool fullFramebuffer, tapLatch, linked;
};

struct FrontendPreferences {
	char lastRomDirectory[PATH_MAX];
	char biosPath[PATH_MAX];
	unsigned volume, windowScale;
	bool muted, memoryMap, memoryMapCondensed, vramMap, systemState, lcdUartAy;
	enum StandaloneTerminusFontSize fontSize;
	struct StandaloneControls controls;
	struct StandaloneControls playerTwoControls;
};

enum { BROWSER_REPEAT_DELAY_MS = 400, BROWSER_REPEAT_INTERVAL_MS = 36 };
enum { STANDALONE_STATE_SLOT_COUNT = 5 };

struct StandaloneStateSlot {
	uint8_t* data;
	size_t size;
	uint32_t romCrc, biosCrc;
	size_t romSize, biosSize;
	bool linked;
	bool occupied;
};

static void clearStandaloneStateSlots(struct StandaloneStateSlot slots[STANDALONE_STATE_SLOT_COUNT]) {
	for (unsigned i = 0; i < STANDALONE_STATE_SLOT_COUNT; ++i) {
		slots[i].occupied = false;
		slots[i].romCrc = 0;
		slots[i].biosCrc = 0;
		slots[i].romSize = slots[i].biosSize = 0;
		slots[i].linked = false;
		if (slots[i].data) memset(slots[i].data, 0, slots[i].size);
	}
}

static bool initStandaloneStateSlots(struct StandaloneStateSlot slots[STANDALONE_STATE_SLOT_COUNT],
	const struct Gamate* gamate, bool linked) {
	size_t one = gamateStateSize(gamate);
	size_t size = one * (linked ? 2 : 1);
	if (!one || (!linked && size != one)) return false;
	for (unsigned i = 0; i < STANDALONE_STATE_SLOT_COUNT; ++i) {
		slots[i].data = calloc(1, size);
		if (!slots[i].data) {
			clearStandaloneStateSlots(slots);
			for (unsigned j = 0; j < i; ++j) {
				free(slots[j].data);
				slots[j].data = NULL;
				slots[j].size = 0;
			}
			return false;
		}
		slots[i].size = size;
		slots[i].occupied = false;
	}
	return true;
}

static void freeStandaloneStateSlots(struct StandaloneStateSlot slots[STANDALONE_STATE_SLOT_COUNT]) {
	for (unsigned i = 0; i < STANDALONE_STATE_SLOT_COUNT; ++i) {
		free(slots[i].data);
		slots[i].data = NULL;
		slots[i].size = 0;
		slots[i].occupied = false;
	}
}

static bool saveStandaloneStateSlot(struct StandaloneStateSlot* slot,
	struct Gamate* gamate, struct Gamate* second, bool linked,
	uint32_t romCrc, uint32_t biosCrc, size_t romSize, size_t biosSize) {
	if (!gamate->rom || !slot->data) return false;
	size_t one = gamateStateSize(gamate);
	if (slot->size != one * (linked ? 2 : 1)) return false;
	if (!gamateSaveState(gamate, slot->data, one)) return false;
	if (linked && !gamateSaveState(second, slot->data + one, one)) return false;
	slot->romCrc = romCrc;
	slot->biosCrc = biosCrc;
	slot->romSize = romSize;
	slot->biosSize = biosSize;
	slot->linked = linked;
	slot->occupied = true;
	return true;
}

static bool loadStandaloneStateSlot(const struct StandaloneStateSlot* slot,
	struct Gamate* gamate, struct Gamate* second, bool linked,
	uint32_t romCrc, uint32_t biosCrc, size_t romSize, size_t biosSize) {
	if (!slot->occupied || slot->linked != linked ||
		slot->romCrc != romCrc || slot->biosCrc != biosCrc ||
		slot->romSize != romSize || slot->biosSize != biosSize) return false;
	size_t one = gamateStateSize(gamate);
	if (slot->size != one * (linked ? 2 : 1)) return false;
	struct Gamate firstValidation = *gamate;
	if (!gamateLoadState(&firstValidation, slot->data, one)) return false;
	if (linked) {
		struct Gamate secondValidation = *second;
		if (!gamateLoadState(&secondValidation, slot->data + one, one)) return false;
	}
	if (!gamateLoadState(gamate, slot->data, one)) return false;
	if (linked && !gamateLoadState(second, slot->data + one, one)) return false;
	return true;
}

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

static unsigned displayWidth(const struct Config* config) {
	return config->fullFramebuffer ? SWK_DEBUG_FRAMEBUFFER_WIDTH : GAMATE_WIDTH;
}

static unsigned displayHeight(const struct Config* config) {
	return config->fullFramebuffer ? SWK_DEBUG_FRAMEBUFFER_HEIGHT : GAMATE_HEIGHT;
}

static unsigned displayScreenCount(const struct Config* config) {
	return config->linked ? 2 : 1;
}

static unsigned combinedDisplayWidth(const struct Config* config) {
	return displayWidth(config) * displayScreenCount(config);
}

static int minimumContentWidth(unsigned contentWidth, bool statePanelsEnabled) {
	int minimum = (int) contentWidth;
	if (statePanelsEnabled && minimum < standaloneRegistersMinimumWidth())
		minimum = standaloneRegistersMinimumWidth();
	return minimum;
}

static void resizeWindowForScale(SDL_Window* window, bool fullscreen, unsigned scale,
	unsigned contentWidth, unsigned contentHeight, int leftPanelWidth, int rightPanelWidth,
	int topPanelHeight, int bottomPanelHeight, int* windowedWidth, int* windowedHeight) {
	int panelWidth = leftPanelWidth + rightPanelWidth;
	int width = (int) contentWidth * (int) scale + panelWidth;
	int height = (int) contentHeight * (int) scale + MENUBAR_HEIGHT +
		topPanelHeight + bottomPanelHeight;
	int minimumWidth = menubarMinimumWidth();
	int gameMinimumWidth = minimumContentWidth(contentWidth,
		topPanelHeight || bottomPanelHeight) + panelWidth;
	if (minimumWidth < gameMinimumWidth) minimumWidth = gameMinimumWidth;
	if (width < minimumWidth) width = minimumWidth;
	*windowedWidth = width;
	*windowedHeight = height;
	if (!fullscreen) SDL_SetWindowSize(window, width, height);
}

static SDL_Rect gameDestinationRect(int windowWidth, int windowHeight, bool reserveMenuBar,
	int leftPanelWidth, int rightPanelWidth, int topPanelHeight, int bottomPanelHeight,
	unsigned contentWidth, unsigned contentHeight) {
	int menuOffset = reserveMenuBar ? MENUBAR_HEIGHT : 0;
	int topOffset = menuOffset + topPanelHeight;
	int availableHeight = windowHeight - topOffset - bottomPanelHeight;
	if (availableHeight < 1) availableHeight = 1;
	int availableWidth = windowWidth - leftPanelWidth - rightPanelWidth;
	if (availableWidth < 1) availableWidth = 1;
	float scaleX = (float) availableWidth / contentWidth;
	float scaleY = (float) availableHeight / contentHeight;
	float scale = scaleX < scaleY ? scaleX : scaleY;
	int width = (int) (contentWidth * scale);
	int height = (int) (contentHeight * scale);
	return (SDL_Rect) { leftPanelWidth + (availableWidth - width) / 2,
		topOffset + (availableHeight - height) / 2, width, height };
}

static int memoryMapPanelWidth(const struct StandaloneMemoryMap* memoryMap) {
	return standaloneMemoryMapIsEnabled(memoryMap) ? standaloneMemoryMapWidth() : 0;
}

static int vramMapPanelWidth(const struct StandaloneVramMap* vramMap) {
	return standaloneVramMapIsEnabled(vramMap) ? standaloneVramMapWidth() : 0;
}

static int systemStatePanelHeight(bool enabled) {
	return enabled ? standaloneRegistersPanelHeight() : 0;
}

static int lcdUartAyPanelHeight(bool enabled) {
	return enabled ? standaloneRegistersPanelHeight() : 0;
}

static int minimumWindowWidth(const struct Config* config,
	const struct StandaloneMemoryMap* memoryMap, const struct StandaloneVramMap* vramMap,
	bool systemStateEnabled, bool lcdUartAyEnabled) {
	int minimumWidth = menubarMinimumWidth();
	int gameMinimumWidth = minimumContentWidth(combinedDisplayWidth(config),
		systemStateEnabled || lcdUartAyEnabled) +
		memoryMapPanelWidth(memoryMap) +
		vramMapPanelWidth(vramMap);
	return minimumWidth < gameMinimumWidth ? gameMinimumWidth : minimumWidth;
}

static int minimumWindowHeight(const struct Config* config, bool systemStateEnabled,
	bool lcdUartAyEnabled) {
	return (int) displayHeight(config) + MENUBAR_HEIGHT +
		systemStatePanelHeight(systemStateEnabled) + lcdUartAyPanelHeight(lcdUartAyEnabled);
}

static void updateWindowMinimumSize(SDL_Window* window, const struct Config* config,
	const struct StandaloneMemoryMap* memoryMap, const struct StandaloneVramMap* vramMap,
	bool systemStateEnabled, bool lcdUartAyEnabled) {
	SDL_SetWindowMinimumSize(window,
		minimumWindowWidth(config, memoryMap, vramMap, systemStateEnabled, lcdUartAyEnabled),
		minimumWindowHeight(config, systemStateEnabled, lcdUartAyEnabled));
}

static int windowWidthForMapPanels(int windowWidth, int windowHeight, bool reserveMenuBar,
	int oldLeftWidth, int newLeftWidth, int oldRightWidth, int newRightWidth,
	int topPanelHeight, int bottomPanelHeight, const struct Config* config) {
	int oldPanelWidth = oldLeftWidth + oldRightWidth;
	int newPanelWidth = newLeftWidth + newRightWidth;
	int width;
	if (newPanelWidth > oldPanelWidth) {
		SDL_Rect game = gameDestinationRect(windowWidth, windowHeight, reserveMenuBar,
			oldLeftWidth, oldRightWidth, topPanelHeight, bottomPanelHeight,
			combinedDisplayWidth(config), displayHeight(config));
		width = game.w + newPanelWidth;
	} else {
		width = windowWidth - oldPanelWidth + newPanelWidth;
	}
	int minimumWidth = menubarMinimumWidth();
	int gameMinimumWidth = minimumContentWidth(combinedDisplayWidth(config),
		topPanelHeight || bottomPanelHeight) + newPanelWidth;
	if (minimumWidth < gameMinimumWidth) minimumWidth = gameMinimumWidth;
	return width < minimumWidth ? minimumWidth : width;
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

static Uint8 popupAlpha(bool* promptActive, uint64_t now, uint64_t deadline,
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

static void drawPopup(SDL_Renderer* renderer, int windowWidth, int windowHeight,
	const char* firstLine, const char* secondLine, Uint8 alpha) {
	if (!alpha) return;
	int firstWidth = standaloneFontTextWidth(firstLine);
	int secondWidth = secondLine ? standaloneFontTextWidth(secondLine) : 0;
	int width = (firstWidth > secondWidth ? firstWidth : secondWidth) + 20;
	int lineHeight = 6 * STANDALONE_FONT_SCALE;
	int height = lineHeight * (secondLine ? 2 : 1) + 16;
	SDL_Rect popup = { (windowWidth - width) / 2, (windowHeight - height) / 2, width, height };
	SDL_BlendMode oldBlendMode;
	SDL_GetRenderDrawBlendMode(renderer, &oldBlendMode);
	SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
	SDL_SetRenderDrawColor(renderer, 24, 29, 39, alpha);
	SDL_RenderFillRect(renderer, &popup);
	SDL_SetRenderDrawColor(renderer, 91, 105, 126, alpha);
	SDL_RenderDrawRect(renderer, &popup);
	int textY = popup.y + (popup.h - lineHeight * (secondLine ? 2 : 1)) / 2;
	standaloneFontDrawTextAlpha(renderer, firstLine, popup.x + 10, textY,
		240, 243, 248, alpha);
	if (secondLine)
		standaloneFontDrawTextAlpha(renderer, secondLine, popup.x + 10,
			textY + lineHeight, 240, 243, 248, alpha);
	SDL_SetRenderDrawBlendMode(renderer, oldBlendMode);
}

static void drawQuitPrompt(SDL_Renderer* renderer, int windowWidth, int windowHeight,
	Uint8 alpha) {
	drawPopup(renderer, windowWidth, windowHeight, "ESC AGAIN TO QUIT", NULL, alpha);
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

static void updateMenubarSelection(struct Menubar* menubar, const struct Config* config,
	const struct FrontendPreferences* preferences, const struct StandaloneMemoryMap* memoryMap,
	const struct StandaloneVramMap* vramMap, bool systemStateEnabled,
	bool lcdUartAyEnabled) {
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
		preferences->volume % 10 ? -1 : (int) preferences->volume,
		(int) config->audio, preferences->muted);
	menubarSetFastForwardSpeed(menubar, (int) config->maxFastForwardSpeed);
	menubarSetDebugSelection(menubar, config->fullFramebuffer,
		standaloneMemoryMapIsEnabled(memoryMap),
		standaloneMemoryMapIsCondensed(memoryMap),
		standaloneVramMapIsEnabled(vramMap), systemStateEnabled, lcdUartAyEnabled,
		(int) preferences->fontSize);
}

static bool createDefaultConfigFile(const char* path, const char* defaults) {
#ifdef _WIN32
	FILE* existing = fopen(path, "rb");
	if (existing) {
		fclose(existing);
		return true;
	}
	FILE* file = fopen(path, "wb");
#else
	FILE* file = fopen(path, "wx");
#endif
	if (!file) {
#ifndef _WIN32
		if (errno == EEXIST) return true;
#endif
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

static bool createOptionFile(const char* path) {
	static const char defaults[] =
		"superwhizkid_palette = \"original\"\n"
		"superwhizkid_contrast = \"8\"\n"
		"superwhizkid_audio_output = \"stereo\"\n"
		"superwhizkid_tap_latch = \"off\"\n"
		"superwhizkid_lcd_ghosting = \"off\"\n"
		"superwhizkid_flicker_reduction = \"off\"\n"
		"superwhizkid_debug_full_framebuffer = \"off\"\n"
		"superwhizkid_bios = \"umc\"\n"
		"superwhizkid_skip_intro = \"off\"\n"
		"superwhizkid_dual_mode = \"off\"\n"
		"superwhizkid_dual_screen = \"1P\"\n"
		"superwhizkid_composite_controls = \"specialized\"\n"
		"superwhizkid_max_ff_speed = \"2x\"\n"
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
	return createDefaultConfigFile(path, defaults);
}

static bool createPreferencesFile(const char* path) {
	static const char defaults[] =
		"last_rom_directory =\n"
		"bios_path = builtin\n"
		"volume = 100\n"
		"muted = off\n"
		"window_scale = 4\n"
		"player2_keyboard_up = W\n"
		"player2_keyboard_down = S\n"
		"player2_keyboard_left = A\n"
		"player2_keyboard_right = D\n"
		"player2_keyboard_a = J\n"
		"player2_keyboard_b = K\n"
		"player2_keyboard_start = Space\n"
		"player2_keyboard_select = Left Shift\n"
		"player2_keyboard_contrast_up = UNBOUND\n"
		"player2_keyboard_contrast_down = UNBOUND\n"
		"player2_keyboard_fast_forward = UNBOUND\n"
		"memory_map = off\n"
		"memory_map_condensed = off\n"
		"vram_map = off\n"
		"font_size = 8x16\n"
		"system_state = off\n"
		"lcd_uart_ay = off\n"
		"keyboard_up = Up\n"
		"keyboard_down = Down\n"
		"keyboard_left = Left\n"
		"keyboard_right = Right\n"
		"keyboard_a = X\n"
		"keyboard_b = Z\n"
		"keyboard_start = Return\n"
		"keyboard_select = Right Shift\n"
		"keyboard_contrast_up = W\n"
		"keyboard_contrast_down = Q\n"
		"keyboard_fast_forward = F\n";
	return createDefaultConfigFile(path, defaults);
}

static char* trim(char* text) {
	while (isspace((unsigned char) *text)) text++;
	char* end = text + strlen(text);
	while (end > text && isspace((unsigned char) end[-1])) *--end = '\0';
	return text;
}

static bool preferenceEnabled(const char* value) {
	return !strcmp(value, "on") || !strcmp(value, "true") || !strcmp(value, "1");
}

static enum StandaloneTerminusFontSize fontSizeFromName(const char* value) {
	if (!strcasecmp(value, "6x12")) return STANDALONE_TERMINUS_FONT_6X12;
	if (!strcasecmp(value, "8x14")) return STANDALONE_TERMINUS_FONT_8X14;
	if (!strcasecmp(value, "10x18")) return STANDALONE_TERMINUS_FONT_10X18;
	if (!strcasecmp(value, "10x20")) return STANDALONE_TERMINUS_FONT_10X20;
	return STANDALONE_TERMINUS_FONT_8X16;
}

static const char* fontSizeName(enum StandaloneTerminusFontSize size) {
	static const char* const names[STANDALONE_TERMINUS_FONT_COUNT] = {
		"6x12", "8x14", "8x16", "10x18", "10x20"
	};
	return size >= 0 && size < STANDALONE_TERMINUS_FONT_COUNT ? names[size] : "8x16";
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
			config->audio = !strcmp(value, "mono") ? SWK_AUDIO_OUTPUT_MONO :
				!strcmp(value, "speaker") ? SWK_AUDIO_OUTPUT_SPEAKER : SWK_AUDIO_OUTPUT_STEREO;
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
		} else if (!strcmp(key, "superwhizkid_max_ff_speed")) {
			config->maxFastForwardSpeed = !strcmp(value, "3x") ? 1 :
				!strcmp(value, "4x") ? 2 : !strcmp(value, "6x") ? 3 :
				!strcmp(value, "8x") ? 4 : !strcmp(value, "no_limit") ? 5 : 0;
		} else if (!strcmp(key, "superwhizkid_debug_full_framebuffer")) {
			config->fullFramebuffer = !strcmp(value, "on");
		} else if (customOption(config, key, value)) {
			/* Custom channels are retained even when another palette is selected. */
		} else if (!strcmp(key, "superwhizkid_tap_latch")) {
			config->tapLatch = !strcmp(value, "on") || !strcmp(value, "true") ||
				!strcmp(value, "1");
		} else if (!strcmp(key, "superwhizkid_bios") ||
			!strcmp(key, "superwhizkid_skip_intro") ||
			!strcmp(key, "superwhizkid_dual_mode") ||
			!strcmp(key, "superwhizkid_dual_screen") ||
			!strcmp(key, "superwhizkid_composite_controls")) {
			if (!strcmp(key, "superwhizkid_dual_mode"))
				config->linked = preferenceEnabled(value);
		} else if (!strncmp(key, "superwhizkid_", 13)) {
			fprintf(stderr, "Config option %s=%s is not supported by standalone\n", key, value);
		}
	}
	if (ferror(file)) { perror(path); ok = false; }
	if (fclose(file)) { perror(path); ok = false; }
	return ok;
}

static bool loadPreferences(const char* path, struct FrontendPreferences* preferences) {
	FILE* file = fopen(path, "r");
	if (!file) { perror(path); return false; }
	char line[4096];
	unsigned number = 0;
	bool ok = true;
	while (fgets(line, sizeof(line), file)) {
		number++;
		if (!strchr(line, '\n') && !feof(file)) {
			fprintf(stderr, "Preference line %u is too long\n", number);
			ok = false;
			break;
		}
		char* key = trim(line);
		if (!*key || *key == '#') continue;
		char* separator = strchr(key, '=');
		if (!separator) { fprintf(stderr, "Invalid preference line %u\n", number); ok = false; break; }
		*separator = '\0';
		key = trim(key);
		char* value = trim(separator + 1);
		size_t length = strlen(value);
		if (length >= 2 && value[0] == '"' && value[length - 1] == '"') {
			value[length - 1] = '\0';
			value++;
		}
		if (!strcmp(key, "last_rom_directory")) {
			if (strlen(value) < sizeof(preferences->lastRomDirectory))
				snprintf(preferences->lastRomDirectory, sizeof(preferences->lastRomDirectory), "%s", value);
			else fprintf(stderr, "Last ROM directory on preference line %u is too long\n", number);
		} else if (!strcmp(key, "bios_path")) {
			if (strlen(value) < sizeof(preferences->biosPath))
				snprintf(preferences->biosPath, sizeof(preferences->biosPath), "%s", value);
			else fprintf(stderr, "BIOS path on preference line %u is too long\n", number);
		} else if (!strcmp(key, "volume")) {
			preferences->volume = numberOption(value, 0, 100, 100);
		} else if (!strcmp(key, "muted")) {
			preferences->muted = preferenceEnabled(value);
		} else if (!strcmp(key, "window_scale")) {
			preferences->windowScale = numberOption(value, 1, 6, 4);
		} else if (!strcmp(key, "memory_map")) {
			preferences->memoryMap = preferenceEnabled(value);
		} else if (!strcmp(key, "memory_map_condensed")) {
			preferences->memoryMapCondensed = preferenceEnabled(value);
		} else if (!strcmp(key, "vram_map")) {
			preferences->vramMap = preferenceEnabled(value);
		} else if (!strcmp(key, "font_size")) {
			preferences->fontSize = fontSizeFromName(value);
		} else if (!strcmp(key, "system_state")) {
			preferences->systemState = preferenceEnabled(value);
		} else if (!strcmp(key, "lcd_uart_ay")) {
			preferences->lcdUartAy = preferenceEnabled(value);
		} else {
			int action = standaloneControlsActionFromConfigKey(key);
			bool playerTwo = false;
			if (action < 0) {
				action = standaloneControlsActionFromPlayerTwoConfigKey(key);
				playerTwo = action >= 0;
			}
			if (action >= 0) {
				SDL_Scancode parsed = standaloneControlsParseKey(value);
				if (parsed != SDL_SCANCODE_UNKNOWN || !strcmp(value, "UNBOUND"))
					standaloneControlsSetKey(playerTwo ? &preferences->playerTwoControls :
						&preferences->controls, action, parsed);
				else
					fprintf(stderr, "Unknown key '%s' on preference line %u\n", value, number);
			}
		}
	}
	if (ferror(file)) { perror(path); ok = false; }
	if (fclose(file)) { perror(path); ok = false; }
	return ok;
}

static bool savePreferences(const char* path, const struct FrontendPreferences* preferences) {
#ifdef _WIN32
	char temporary[PATH_MAX + 16];
	int length = snprintf(temporary, sizeof(temporary), "%s.tmp-%lu", path,
		(unsigned long) GetTickCount());
	if (length < 0 || (size_t) length >= sizeof(temporary)) {
		fprintf(stderr, "Preference file path is too long\n");
		return false;
	}
	FILE* file = fopen(temporary, "w");
	if (!file) {
		perror(path);
		return false;
	}
#else
	char temporary[PATH_MAX + 16];
	int length = snprintf(temporary, sizeof(temporary), "%s.XXXXXX", path);
	if (length < 0 || (size_t) length >= sizeof(temporary)) {
		fprintf(stderr, "Preference file path is too long\n");
		return false;
	}
	int descriptor = mkstemp(temporary);
	if (descriptor < 0) { perror(path); return false; }
	FILE* file = fdopen(descriptor, "w");
	if (!file) {
		close(descriptor);
		unlink(temporary);
		perror(path);
		return false;
	}
#endif
	bool ok = fprintf(file,
		"last_rom_directory = %s\n"
		"bios_path = %s\n"
		"volume = %u\n"
		"muted = %s\n"
		"window_scale = %u\n"
		"memory_map = %s\n"
		"memory_map_condensed = %s\n"
		"vram_map = %s\n"
		"font_size = %s\n"
		"system_state = %s\n"
		"lcd_uart_ay = %s\n",
		preferences->lastRomDirectory, preferences->biosPath, preferences->volume,
		preferences->muted ? "on" : "off", preferences->windowScale,
		preferences->memoryMap ? "on" : "off",
		preferences->memoryMapCondensed ? "on" : "off",
		preferences->vramMap ? "on" : "off",
		fontSizeName(preferences->fontSize),
		preferences->systemState ? "on" : "off",
		preferences->lcdUartAy ? "on" : "off") >= 0;
	for (int action = 0; ok && action < SWK_CONTROL_COUNT; ++action) {
		char keyName[64];
		standaloneControlsKeyName(standaloneControlsGetKey(&preferences->controls, action),
			keyName, sizeof(keyName));
		ok = fprintf(file, "%s = %s\n", standaloneControlsConfigKey(action), keyName) >= 0;
	}
	for (int action = 0; ok && action < SWK_CONTROL_COUNT; ++action) {
		char keyName[64];
		standaloneControlsKeyName(
			standaloneControlsGetKey(&preferences->playerTwoControls, action),
			keyName, sizeof(keyName));
		ok = fprintf(file, "%s = %s\n", standaloneControlsPlayerTwoConfigKey(action),
			keyName) >= 0;
	}
	if (fclose(file)) ok = false;
#ifdef _WIN32
	if (ok) {
		if (MoveFileExA(temporary, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
			return true;
		perror(path);
	}
#else
	if (ok && rename(temporary, path) == 0) return true;
#endif
	if (ok) perror(path);
	else fprintf(stderr, "Could not write preferences: %s\n", path);
	unlink(temporary);
	return false;
}

static bool defaultConfigPaths(char* confPath, size_t confCapacity,
	char* optPath, size_t optCapacity) {
	const char* home = getenv("HOME");
	if (!home || !*home) {
		fprintf(stderr, "HOME is not set; pass --conf and --opt explicitly\n");
		return false;
	}
	char directory[PATH_MAX];
	int length = snprintf(directory, sizeof(directory), "%s/.superwhizkid", home);
	if (length < 0 || (size_t) length >= sizeof(directory)) {
		fprintf(stderr, "Default configuration directory path is too long\n");
		return false;
	}
#ifdef _WIN32
	if (_mkdir(directory) && errno != EEXIST) {
#else
	if (mkdir(directory, 0700) && errno != EEXIST) {
#endif
		perror(directory);
		return false;
	}
	struct stat info;
	if (stat(directory, &info) || !S_ISDIR(info.st_mode)) {
		fprintf(stderr, "Default configuration path is not a directory: %s\n", directory);
		return false;
	}
	length = snprintf(confPath, confCapacity, "%s/superwhizkid.conf", directory);
	if (length < 0 || (size_t) length >= confCapacity) return false;
	length = snprintf(optPath, optCapacity, "%s/superwhizkid.opt", directory);
	return length >= 0 && (size_t) length < optCapacity;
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

static bool hasZipExtension(const char* path) {
	const char* extension = strrchr(path, '.');
	return extension && !strcasecmp(extension, ".zip");
}

static uint8_t* readRomFile(const char* path, size_t* size) {
	uint8_t* fileData = readFile(path, size);
	if (!fileData) return NULL;
	if (!hasZipExtension(path) && !swkZipLooksLikeArchive(fileData, *size)) return fileData;
	uint8_t* rom = NULL;
	size_t romSize = 0;
	bool extracted = swkZipExtractRom(fileData, *size, &rom, &romSize);
	free(fileData);
	if (!extracted) return NULL;
	*size = romSize;
	return rom;
}

static bool setBiosSelection(struct Gamate* gamate, struct Gamate* second, bool linked,
	const char* path,
	uint8_t** biosFile, const uint8_t** bios, size_t* biosSize) {
	uint8_t* candidate = NULL;
	const uint8_t* candidateData = embeddedSwkBios;
	size_t candidateSize = GAMATE_BIOS_SIZE;
	if (strcmp(path, "builtin")) {
		candidate = readFile(path, &candidateSize);
		if (!candidate || candidateSize != GAMATE_BIOS_SIZE) {
			free(candidate);
			return false;
		}
		candidateData = candidate;
	}
	if (gamate->rom) {
		uint8_t* romCopy = malloc(gamate->romSize);
		if (!romCopy) {
			free(candidate);
			return false;
		}
		memcpy(romCopy, gamate->rom, gamate->romSize);
		bool loaded = gamateLoad(gamate, romCopy, gamate->romSize,
			candidateData, candidateSize);
		free(romCopy);
		if (!loaded) {
			free(candidate);
			return false;
		}
	}
	if (linked && second->rom) {
		uint8_t* romCopy = malloc(second->romSize);
		if (!romCopy) {
			free(candidate);
			return false;
		}
		memcpy(romCopy, second->rom, second->romSize);
		bool loaded = gamateLoad(second, romCopy, second->romSize,
			candidateData, candidateSize);
		free(romCopy);
		if (!loaded) {
			free(candidate);
			return false;
		}
	}
	free(*biosFile);
	*biosFile = candidate;
	*bios = candidateData;
	*biosSize = candidateSize;
	return true;
}

static bool validBiosSelection(const char* path) {
	if (!strcmp(path, "builtin")) return true;
	size_t size = 0;
	uint8_t* data = readFile(path, &size);
	bool valid = data && size == GAMATE_BIOS_SIZE;
	free(data);
	return valid;
}

static bool rememberBiosSelection(struct FrontendPreferences* preferences,
	const char* path, const char* confPath) {
	if (!validBiosSelection(path) || strlen(path) >= sizeof(preferences->biosPath)) return false;
	snprintf(preferences->biosPath, sizeof(preferences->biosPath), "%s", path);
	savePreferences(confPath, preferences);
	return true;
}

static bool browserSelectedBiosPath(struct Browser* browser, char* path, size_t capacity) {
	if (browser->selected >= browser->count) return false;
	struct BrowserEntry* entry = &browser->entries[browser->selected];
	if (entry->directory) {
		browserEnterDirectory(browser, entry->name);
		return false;
	}
	if (!entry->biosCandidate) {
		browserSetMessage(browser, "NOT A BIOS FILE");
		return false;
	}
	return browserSelectedFilePath(browser, path, capacity);
}

static bool browserSetDirectoryForFile(struct Browser* browser, const char* path) {
	char directory[PATH_MAX];
	if (strlen(path) >= sizeof(directory)) return false;
	snprintf(directory, sizeof(directory), "%s", path);
	char* slash = strrchr(directory, '/');
	if (!slash) snprintf(directory, sizeof(directory), ".");
	else if (slash == directory) directory[1] = '\0';
	else *slash = '\0';
	return browserSetDirectory(browser, directory);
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
	standaloneFontDrawText(renderer, browser->biosOnly ? "LOAD BIOS" : "LOAD GAME",
		panel.x + 10, panel.y + 8, 240, 243, 248);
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
		bool isBiosCandidate = browser->entries[index].biosCandidate;
		const char* prefix = isDirectory ? "DIR " : isBiosCandidate ? "BIOS " : "ROM ";
		standaloneFontDrawText(renderer, prefix, panel.x + 10, y + 3,
			isDirectory ? 238 : isBiosCandidate ? 170 : 169,
			isDirectory ? 222 : isBiosCandidate ? 207 : 220,
			isDirectory ? 142 : isBiosCandidate ? 232 : 174);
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

static void browserMoveSelection(struct Browser* browser, int direction) {
	if (!browser->count) return;
	if (direction < 0) {
		if (browser->selected) browser->selected--;
		else browser->selected = browser->count - 1;
	} else {
		browser->selected = (browser->selected + 1) % browser->count;
	}
}

static bool activateBrowserSelection(struct Browser* browser, struct Gamate* gamate,
	struct Gamate* second, bool linked,
	const uint8_t* bios, size_t biosSize, struct Config* config, uint32_t* crc,
	uint16_t palette[4]) {
	char path[PATH_MAX];
	if (!browserSelectedFilePath(browser, path, sizeof(path))) return false;
	size_t romSize = 0;
	uint8_t* rom = readRomFile(path, &romSize);
	if (!rom) {
		browserSetMessage(browser, "CANNOT READ GAME");
		return false;
	}
	bool loaded = gamateLoad(gamate, rom, romSize, bios, biosSize);
	if (loaded && linked)
		loaded = gamateLoad(second, rom, romSize, bios, biosSize);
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

static SDL_Rect customPaletteResetButton(SDL_Rect panel) {
	return (SDL_Rect) { panel.x + panel.w - 106, panel.y + 5, 66, 18 };
}

static void resetCustomPalette(struct Config* config) {
	static const unsigned defaults[5][3] = {
		{ 31, 63, 31 }, { 21, 42, 21 }, { 10, 21, 10 }, { 0, 0, 0 }, { 0, 0, 0 }
	};
	memcpy(config->custom, defaults, sizeof(defaults));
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
	SDL_Rect reset = customPaletteResetButton(panel);
	int mouseX, mouseY;
	SDL_GetMouseState(&mouseX, &mouseY);
	bool resetHovered = pointInRect(mouseX, mouseY, reset);
	setColor(renderer, resetHovered ? 68 : 42, resetHovered ? 81 : 48,
		resetHovered ? 101 : 60);
	SDL_RenderFillRect(renderer, &reset);
	setColor(renderer, 110, 123, 143);
	SDL_RenderDrawRect(renderer, &reset);
	standaloneFontDrawText(renderer, "RESET", reset.x + 8, reset.y + 3,
		220, 225, 233);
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

int main(int argc, char** argv) {
	const char* confPath = NULL;
	const char* optPath = NULL;
	const char* biosPath = NULL;
	const char* cartridgePath = NULL;
	const char* recordInputPath = NULL;
	bool linkedArg = false;
	bool hasMemoryMapArg = false, memoryMapDenseArg = false, hasVramMapArg = false;
	bool hasSystemStateArg = false, hasLcdUartAyArg = false;
	bool invalidArgs = false;
	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "--conf") && i + 1 < argc && !confPath)
			confPath = argv[++i];
		else if (!strcmp(argv[i], "--opt") && i + 1 < argc && !optPath)
			optPath = argv[++i];
		else if (!strcmp(argv[i], "--bios") && i + 1 < argc && !biosPath)
			biosPath = argv[++i];
		else if (!strcmp(argv[i], "--game") && i + 1 < argc && !cartridgePath)
			cartridgePath = argv[++i];
		else if (!strcmp(argv[i], "--record-input") && i + 1 < argc && !recordInputPath)
			recordInputPath = argv[++i];
		else if (!strcmp(argv[i], "--linked") && !linkedArg)
			linkedArg = true;
		else if (!strcmp(argv[i], "--mem-map") && !hasMemoryMapArg) {
			hasMemoryMapArg = true;
			if (i + 1 < argc && !strcmp(argv[i + 1], "dense")) {
				memoryMapDenseArg = true;
				i++;
			}
		} else if (!strcmp(argv[i], "--vram-map") && !hasVramMapArg) {
			hasVramMapArg = true;
		} else if (!strcmp(argv[i], "--sys-state") && !hasSystemStateArg) {
			hasSystemStateArg = true;
		} else if (!strcmp(argv[i], "--lcd-uart-ay") && !hasLcdUartAyArg) {
			hasLcdUartAyArg = true;
		} else {
			invalidArgs = true;
			break;
		}
	}
	if (invalidArgs) {
		fprintf(stderr,
			"Usage: %s [--conf FILE] [--opt FILE] [--bios BIOS] [--game CARTRIDGE] "
			"[--record-input FILE] [--linked] [--mem-map [dense]] [--vram-map] "
			"[--sys-state] [--lcd-uart-ay]\n",
			argv[0]);
		return 2;
	}
	char defaultConfPath[PATH_MAX], defaultOptPath[PATH_MAX];
	if ((!confPath || !optPath) && !defaultConfigPaths(defaultConfPath,
		sizeof(defaultConfPath), defaultOptPath, sizeof(defaultOptPath))) return 1;
	if (!confPath) confPath = defaultConfPath;
	if (!optPath) optPath = defaultOptPath;
	struct Config config = { .contrast = 8, .custom = {
		{31, 63, 31}, {21, 42, 21}, {10, 21, 10}, {0, 0, 0}, {0, 0, 0} } };
	struct FrontendPreferences preferences = { .volume = 100, .windowScale = 4,
		.fontSize = STANDALONE_TERMINUS_FONT_8X16 };
	snprintf(preferences.biosPath, sizeof(preferences.biosPath), "builtin");
	standaloneControlsInit(&preferences.controls);
	standaloneControlsInitPlayerTwo(&preferences.playerTwoControls);
	bool configOk = createOptionFile(optPath) && loadConfig(optPath, &config) &&
		createPreferencesFile(confPath) && loadPreferences(confPath, &preferences);
	if (!configOk) return 1;
	if (linkedArg) config.linked = true;
	if (config.linked && recordInputPath) {
		fprintf(stderr, "--record-input is not supported in linked mode.\n");
		return 2;
	}
	standaloneTerminusFontSetSize(preferences.fontSize);
	bool systemStateEnabled = hasSystemStateArg ? true : preferences.systemState;
	bool lcdUartAyEnabled = hasLcdUartAyArg ? true : preferences.lcdUartAy;
	standaloneControlsSetTapLatch(&preferences.controls, config.tapLatch);
	struct SwkTapLatch tapLatchState = { 0 };
	size_t biosSize = GAMATE_BIOS_SIZE, romSize = 0;
	uint8_t* biosFile = NULL;
	const uint8_t* bios = embeddedSwkBios;
	/* A command-line BIOS overrides the saved choice for this run only. */
	const char* initialBiosPath = biosPath ? biosPath : preferences.biosPath;
	if (!strcmp(initialBiosPath, "builtin")) {
		fprintf(stderr, "Using embedded SWK BIOS.\n");
	} else {
		size_t candidateSize = 0;
		biosFile = readFile(initialBiosPath, &candidateSize);
		if (biosFile && candidateSize == GAMATE_BIOS_SIZE) {
			bios = biosFile;
			biosSize = candidateSize;
		} else {
			fprintf(stderr, "Could not load a valid BIOS from %s; using embedded SWK BIOS.\n",
				initialBiosPath);
			free(biosFile);
			biosFile = NULL;
		}
	}
	uint8_t* rom = cartridgePath ? readRomFile(cartridgePath, &romSize) : NULL;
	if (cartridgePath && !rom) {
		fprintf(stderr, "Could not read cartridge: %s\n", cartridgePath);
		free(biosFile);
		return 1;
	}
	struct Gamate g, second;
	gamateInit(&g);
	gamateInit(&second);
	bool loaded = rom && gamateLoad(&g, rom, romSize, bios, biosSize);
	if (loaded && config.linked) {
		loaded = gamateLoad(&second, rom, romSize, bios, biosSize);
		if (!loaded) fprintf(stderr, "Could not load second linked machine.\n");
	}
	uint32_t crc = loaded ? swkCartridgeCrc32(rom, romSize) : 0;
	if (rom && !loaded) {
		fprintf(stderr, "Could not load cartridge.\n");
		free(biosFile);
		free(rom);
		gamateFree(&g);
		gamateFree(&second);
		return 1;
	}
	if (recordInputPath && !loaded) {
		fprintf(stderr, "Input recording requires a cartridge supplied with --game.\n");
		free(biosFile);
		free(rom);
		gamateFree(&g);
		gamateFree(&second);
		return 1;
	}
	/* Keep the BIOS for cartridges selected later in the file browser. */
	free(rom);
	struct StandaloneLink standaloneLink;
	if (config.linked) standaloneLinkInit(&standaloneLink, &g, &second);
	struct StandaloneMemoryMap memoryMap;
	standaloneMemoryMapInit(&memoryMap);
	standaloneMemoryMapSetEnabled(&memoryMap,
		hasMemoryMapArg ? true : preferences.memoryMap);
	standaloneMemoryMapSetCondensed(&memoryMap,
		hasMemoryMapArg ? memoryMapDenseArg : preferences.memoryMapCondensed);
	struct StandaloneVramMap vramMap;
	standaloneVramMapInit(&vramMap);
	standaloneVramMapSetEnabled(&vramMap,
		hasVramMapArg ? true : preferences.vramMap);
	if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
		fprintf(stderr, "SDL initialization failed: %s\n", SDL_GetError());
		free(biosFile);
		gamateFree(&g);
		gamateFree(&second);
		return 1;
	}
	struct StandaloneStateSlot stateSlots[STANDALONE_STATE_SLOT_COUNT] = { 0 };
	if (!initStandaloneStateSlots(stateSlots, &g, config.linked)) {
		fprintf(stderr, "Could not allocate standalone state slots.\n");
		SDL_Quit();
		free(biosFile);
		gamateFree(&g);
		gamateFree(&second);
		return 1;
	}
	int initialWidth = (int) combinedDisplayWidth(&config) * (int) preferences.windowScale +
		memoryMapPanelWidth(&memoryMap) + vramMapPanelWidth(&vramMap);
	int systemPanelHeight = systemStatePanelHeight(systemStateEnabled);
	int peripheralPanelHeight = lcdUartAyPanelHeight(lcdUartAyEnabled);
	int initialHeight = (int) displayHeight(&config) * (int) preferences.windowScale +
		MENUBAR_HEIGHT + systemPanelHeight + peripheralPanelHeight;
	int minimumWidth = minimumWindowWidth(&config, &memoryMap, &vramMap,
		systemStateEnabled, lcdUartAyEnabled);
	if (initialWidth < minimumWidth) initialWidth = minimumWidth;
	SDL_Window* window = SDL_CreateWindow("superwhizkid v" SUPERWHIZKID_VERSION,
		SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
		initialWidth, initialHeight, SDL_WINDOW_RESIZABLE);
	if (window) updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
		systemStateEnabled, lcdUartAyEnabled);
	SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "nearest");
	SDL_Renderer* renderer = window ? SDL_CreateRenderer(window, -1, 0) : NULL;
	SDL_Texture* texture = renderer ? SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB565,
		SDL_TEXTUREACCESS_STREAMING, SWK_DEBUG_FRAMEBUFFER_WIDTH,
		SWK_DEBUG_FRAMEBUFFER_HEIGHT) : NULL;
	if (!texture) {
		fprintf(stderr, "Could not create display: %s\n", SDL_GetError());
		if (renderer) SDL_DestroyRenderer(renderer);
		if (window) SDL_DestroyWindow(window);
		freeStandaloneStateSlots(stateSlots);
		SDL_Quit();
		free(biosFile);
		gamateFree(&g);
		gamateFree(&second);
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
	gamateSetAudio(&second, NULL, 2048, 48000);
	uint16_t pixels[2][SWK_DEBUG_FRAMEBUFFER_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT];
	uint16_t palette[4];
	struct SwkAudioPresentation audioPresentation;
	swkAudioPresentationInit(&audioPresentation);
	struct SwkLcdPresentation lcdPresentation;
	swkLcdPresentationInit(&lcdPresentation);
	refreshVideoOptions(&config, crc, &lcdPresentation, palette);
	bool running = true, paused = false;
	bool fastForward = false;
	struct Menubar menubar;
	menubarInit(&menubar);
	bool pausedBeforeMenu = false;
	bool customPaletteOpen = false, customPaletteWasPaused = false;
	bool controlsWasPaused = false;
	int customPaletteDragColor = -1, customPaletteDragChannel = -1;
	struct Browser browser;
	browserInit(&browser);
	if (preferences.lastRomDirectory[0])
		browserSetDirectory(&browser, preferences.lastRomDirectory);
	bool browserOpen = !loaded, browserWasPaused = false;
	SDL_Scancode browserRepeatKey = SDL_SCANCODE_UNKNOWN;
	uint64_t browserRepeatDeadline = 0;
	if (browserOpen) paused = true;
	uint64_t nextFrame = SDL_GetPerformanceCounter();
	const uint64_t frequency = SDL_GetPerformanceFrequency();
	bool quitPromptActive = false;
	uint64_t quitPromptDeadline = 0;
	bool biosNoticeActive = false;
	uint64_t biosNoticeDeadline = 0;
	bool biosSelectionPending = false;
	FILE* inputRecording = NULL;
	uint64_t lastRecordedCycle = 0;
	uint8_t lastRecordedButtons = 0;
	bool recordedFrame = false;
	bool recordingFailed = false;
	const uint32_t recordedRomCrc = crc;
	const uint32_t recordedBiosCrc = swkCartridgeCrc32(g.bios, GAMATE_BIOS_SIZE);
	const size_t recordedRomSize = g.romSize;
	if (recordInputPath) {
		inputRecording = fopen(recordInputPath, "wx");
		if (!inputRecording) {
			perror("Cannot create input recording");
			recordingFailed = true;
			running = false;
		} else if (fprintf(inputRecording, "SWK_INPUT 1 %zu %08X %08X\n", recordedRomSize,
			recordedRomCrc, recordedBiosCrc) < 0) {
			fprintf(stderr, "Cannot write input recording.\n");
			fclose(inputRecording);
			inputRecording = NULL;
			recordingFailed = true;
			running = false;
		}
	}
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
			if (standaloneControlsIsOpen(&preferences.controls)) {
				enum StandaloneControlsResult result = standaloneControlsHandleEvent(
					&preferences.controls, &event, windowWidth, windowHeight);
				if (result == SWK_CONTROLS_KEY_CHANGED) {
					savePreferences(confPath, &preferences);
					swkTapLatchReset(&tapLatchState);
				}
				if (result == SWK_CONTROLS_TAP_LATCH_CHANGED ||
					result == SWK_CONTROLS_DEFAULTS_RESTORED) {
					config.tapLatch = standaloneControlsGetTapLatch(&preferences.controls);
					swkTapLatchReset(&tapLatchState);
				}
				if (result == SWK_CONTROLS_DEFAULTS_RESTORED)
					savePreferences(confPath, &preferences);
				if (result == SWK_CONTROLS_CLOSED) {
					paused = controlsWasPaused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				continue;
			}
			if (browserOpen) {
				if (event.type == SDL_MOUSEWHEEL && browser.count) {
					int direction = event.wheel.y;
					if (event.wheel.direction == SDL_MOUSEWHEEL_FLIPPED) direction = -direction;
					uint64_t magnitude = direction < 0 ? (uint64_t) -(int64_t) direction :
						(uint64_t) direction;
					size_t steps = (size_t) (magnitude % browser.count);
					if (direction > 0)
						browser.selected = (browser.selected + browser.count - steps) % browser.count;
					else if (direction < 0)
						browser.selected = (browser.selected + steps) % browser.count;
				}
				if (event.type == SDL_MOUSEBUTTONDOWN && event.button.button == SDL_BUTTON_LEFT) {
					SDL_Rect panel;
					int listTop;
					unsigned visibleRows;
					browserLayout(windowWidth, windowHeight, &panel, &listTop, &visibleRows);
					if (pointInRect(event.button.x, event.button.y, panelCloseButton(panel))) {
						browserOpen = false;
						browserSetBiosOnly(&browser, false);
						paused = browserWasPaused;
						quitPromptActive = false;
						if (audio) SDL_ClearQueuedAudio(audio);
					} else {
						int index = browserMouseEntry(&browser, windowWidth, windowHeight,
							event.button.x, event.button.y);
						if (index >= 0) {
							browser.selected = (size_t) index;
							if (event.button.clicks >= 2 && browser.biosOnly) {
								char selectedBiosPath[PATH_MAX];
								if (browserSelectedBiosPath(&browser, selectedBiosPath,
									sizeof(selectedBiosPath))) {
									if (rememberBiosSelection(&preferences, selectedBiosPath, confPath)) {
										biosSelectionPending = true;
										biosNoticeActive = true;
										biosNoticeDeadline = SDL_GetPerformanceCounter() +
										frequency * 3;
										browserOpen = false;
										browserSetBiosOnly(&browser, false);
										paused = browserWasPaused;
									} else browserSetMessage(&browser, "INVALID BIOS FILE");
								}
							} else if (event.button.clicks >= 2 && activateBrowserSelection(&browser,
								&g, &second, config.linked, bios, biosSize,
								&config, &crc, palette)) {
								clearStandaloneStateSlots(stateSlots);
								swkTapLatchReset(&tapLatchState);
								loaded = true;
								browserOpen = false;
								browserSetBiosOnly(&browser, false);
								paused = false;
								snprintf(preferences.lastRomDirectory,
									sizeof(preferences.lastRomDirectory), "%s", browser.directory);
								savePreferences(confPath, &preferences);
								refreshVideoOptions(&config, crc, &lcdPresentation, palette);
								swkLcdPresentationSnap(&lcdPresentation, 0);
								swkLcdPresentationSnap(&lcdPresentation, 1);
								swkAudioPresentationReset(&audioPresentation);
								if (audio) SDL_ClearQueuedAudio(audio);
							}
						}
					}
				}
				if (event.type == SDL_KEYUP && event.key.keysym.scancode == browserRepeatKey)
					browserRepeatKey = SDL_SCANCODE_UNKNOWN;
				if (event.type == SDL_KEYDOWN && !event.key.repeat) {
					SDL_Scancode key = event.key.keysym.scancode;
					if (key == SDL_SCANCODE_ESCAPE) {
						if (loaded) {
							browserOpen = false;
							browserSetBiosOnly(&browser, false);
							paused = browserWasPaused;
						} else {
							requestQuit(&running, &quitPromptActive, &quitPromptDeadline,
								SDL_GetPerformanceCounter(), frequency);
						}
					} else if (standaloneControlsKeyMatches(&preferences.controls,
						SWK_CONTROL_UP, key) && browser.count) {
						browserMoveSelection(&browser, -1);
						browserRepeatKey = key;
						browserRepeatDeadline = SDL_GetPerformanceCounter() +
							frequency * BROWSER_REPEAT_DELAY_MS / 1000;
					} else if (standaloneControlsKeyMatches(&preferences.controls,
						SWK_CONTROL_DOWN, key) && browser.count) {
						browserMoveSelection(&browser, 1);
						browserRepeatKey = key;
						browserRepeatDeadline = SDL_GetPerformanceCounter() +
							frequency * BROWSER_REPEAT_DELAY_MS / 1000;
					} else if (standaloneControlsKeyMatches(&preferences.controls,
						SWK_CONTROL_LEFT, key) || standaloneControlsBackKey(&preferences.controls, key)) {
						browserGoParent(&browser);
					} else if (standaloneControlsKeyMatches(&preferences.controls,
						SWK_CONTROL_RIGHT, key) && browser.count &&
						browser.entries[browser.selected].directory) {
						browserEnterDirectory(&browser, browser.entries[browser.selected].name);
					} else if (standaloneControlsAcceptKey(&preferences.controls, key) &&
						browser.count && browser.biosOnly) {
						char selectedBiosPath[PATH_MAX];
						if (browserSelectedBiosPath(&browser, selectedBiosPath,
							sizeof(selectedBiosPath))) {
							if (rememberBiosSelection(&preferences, selectedBiosPath, confPath)) {
								biosSelectionPending = true;
								biosNoticeActive = true;
								biosNoticeDeadline = SDL_GetPerformanceCounter() + frequency * 3;
								browserOpen = false;
								browserSetBiosOnly(&browser, false);
								paused = browserWasPaused;
							} else browserSetMessage(&browser, "INVALID BIOS FILE");
						}
					} else if (standaloneControlsAcceptKey(&preferences.controls, key) && browser.count) {
						if (activateBrowserSelection(&browser, &g, &second, config.linked,
							bios, biosSize,
							&config, &crc, palette)) {
							clearStandaloneStateSlots(stateSlots);
							swkTapLatchReset(&tapLatchState);
							loaded = true;
							browserOpen = false;
							browserSetBiosOnly(&browser, false);
							paused = false;
							snprintf(preferences.lastRomDirectory,
								sizeof(preferences.lastRomDirectory), "%s", browser.directory);
							savePreferences(confPath, &preferences);
							refreshVideoOptions(&config, crc, &lcdPresentation, palette);
							swkLcdPresentationSnap(&lcdPresentation, 0);
							swkLcdPresentationSnap(&lcdPresentation, 1);
							swkAudioPresentationReset(&audioPresentation);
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
						customPaletteResetButton(customPaletteEditorRect(windowWidth, windowHeight)))) {
					resetCustomPalette(&config);
					customPaletteDragColor = customPaletteDragChannel = -1;
					SDL_CaptureMouse(SDL_FALSE);
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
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
			if (standaloneMemoryMapIsEnabled(&memoryMap)) {
				int mouseX, mouseY;
				SDL_GetMouseState(&mouseX, &mouseY);
				int panelTop = !fullscreen || menubarIsOpen(&menubar) || mouseY < MENUBAR_HEIGHT ?
					MENUBAR_HEIGHT : 0;
				SDL_Rect mapRect = { 0, panelTop, memoryMapPanelWidth(&memoryMap),
					windowHeight - panelTop };
				if (standaloneMemoryMapHandleEvent(&memoryMap, &event, mapRect, mouseX, mouseY))
					continue;
			}
			if (standaloneVramMapIsEnabled(&vramMap)) {
				int mouseX, mouseY;
				SDL_GetMouseState(&mouseX, &mouseY);
				int panelTop = !fullscreen || menubarIsOpen(&menubar) || mouseY < MENUBAR_HEIGHT ?
					MENUBAR_HEIGHT : 0;
				int panelWidth = vramMapPanelWidth(&vramMap);
				SDL_Rect mapRect = { windowWidth - panelWidth, panelTop, panelWidth,
					windowHeight - panelTop };
				if (standaloneVramMapHandleEvent(&vramMap, &event, mapRect, mouseX, mouseY))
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
					bool biosApplied = biosSelectionPending && g.rom &&
						setBiosSelection(&g, &second, config.linked, preferences.biosPath,
							&biosFile, &bios, &biosSize);
					if (!biosApplied) {
						gamateReset(&g);
						if (config.linked) gamateReset(&second);
					}
					if (biosApplied) {
						biosSelectionPending = false;
						clearStandaloneStateSlots(stateSlots);
						refreshVideoOptions(&config, crc, &lcdPresentation, palette);
						swkAudioPresentationReset(&audioPresentation);
					}
					swkTapLatchReset(&tapLatchState);
					swkLcdPresentationSnap(&lcdPresentation, 0);
					swkLcdPresentationSnap(&lcdPresentation, 1);
					paused = false;
					if (!biosApplied) swkAudioPresentationReset(&audioPresentation);
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action >= MENUBAR_ACTION_STATE_LOAD_BASE &&
					action < MENUBAR_ACTION_STATE_LOAD_BASE + STANDALONE_STATE_SLOT_COUNT) {
					unsigned slot = (unsigned) (action - MENUBAR_ACTION_STATE_LOAD_BASE);
					if (loadStandaloneStateSlot(&stateSlots[slot], &g, &second, config.linked,
						crc, swkCartridgeCrc32(g.bios, GAMATE_BIOS_SIZE),
						g.romSize, biosSize)) {
						swkTapLatchReset(&tapLatchState);
						swkLcdPresentationSnap(&lcdPresentation, 0);
						swkLcdPresentationSnap(&lcdPresentation, 1);
						swkAudioPresentationReset(&audioPresentation);
						if (audio) SDL_ClearQueuedAudio(audio);
					}
				} else if (action >= MENUBAR_ACTION_STATE_SAVE_BASE &&
					action < MENUBAR_ACTION_STATE_SAVE_BASE + STANDALONE_STATE_SLOT_COUNT) {
					unsigned slot = (unsigned) (action - MENUBAR_ACTION_STATE_SAVE_BASE);
					saveStandaloneStateSlot(&stateSlots[slot], &g, &second, config.linked,
						crc, swkCartridgeCrc32(g.bios, GAMATE_BIOS_SIZE),
						g.romSize, biosSize);
				} else if (action == MENUBAR_ACTION_FULLSCREEN) {
					setFullscreen(window, &fullscreen, !fullscreen, &windowedWidth, &windowedHeight);
				} else if (action > MENUBAR_ACTION_SCALE_BASE && action < MENUBAR_ACTION_FULLSCREEN) {
					int scale = action - MENUBAR_ACTION_SCALE_BASE;
					if (!fullscreen || setFullscreen(window, &fullscreen, false,
							&windowedWidth, &windowedHeight)) {
						resizeWindowForScale(window, fullscreen, (unsigned) scale,
							combinedDisplayWidth(&config), displayHeight(&config),
							memoryMapPanelWidth(&memoryMap), vramMapPanelWidth(&vramMap),
							systemStatePanelHeight(systemStateEnabled),
							lcdUartAyPanelHeight(lcdUartAyEnabled),
							&windowedWidth, &windowedHeight);
						preferences.windowScale = (unsigned) scale;
						savePreferences(confPath, &preferences);
					}
				} else if (action >= MENUBAR_ACTION_PALETTE_BASE &&
					action < MENUBAR_ACTION_PALETTE_BASE + 6) {
					static const unsigned paletteMap[6] = {
						SWK_PALETTE_ORIGINAL, SWK_PALETTE_AUTO, SWK_PALETTE_ACCURATE,
						SWK_PALETTE_GREYSCALE, SWK_PALETTE_YELLOW_RGB, SWK_PALETTE_CUSTOM
					};
					unsigned paletteIndex = (unsigned) (action - MENUBAR_ACTION_PALETTE_BASE);
					config.palette = paletteMap[paletteIndex];
					refreshVideoOptions(&config, crc, &lcdPresentation, palette);
					if (paletteIndex == 5) {
						customPaletteWasPaused = paused;
						paused = true;
						customPaletteOpen = true;
						quitPromptActive = false;
					}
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
					preferences.volume = (unsigned) (action - MENUBAR_ACTION_VOLUME_BASE);
					savePreferences(confPath, &preferences);
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action >= MENUBAR_ACTION_AUDIO_OUTPUT_BASE &&
					action < MENUBAR_ACTION_AUDIO_OUTPUT_BASE + 3) {
					config.audio = (unsigned) (action - MENUBAR_ACTION_AUDIO_OUTPUT_BASE);
					swkAudioPresentationReset(&audioPresentation);
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_MUTE_TOGGLE) {
					preferences.muted = !preferences.muted;
					savePreferences(confPath, &preferences);
					if (audio) SDL_ClearQueuedAudio(audio);
				} else if (action == MENUBAR_ACTION_DEBUG_FULL_FRAMEBUFFER) {
					config.fullFramebuffer = !config.fullFramebuffer;
					updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					resizeWindowForScale(window, fullscreen, preferences.windowScale,
						combinedDisplayWidth(&config), displayHeight(&config),
						memoryMapPanelWidth(&memoryMap),
						vramMapPanelWidth(&vramMap),
						systemStatePanelHeight(systemStateEnabled),
						lcdUartAyPanelHeight(lcdUartAyEnabled),
						&windowedWidth, &windowedHeight);
					swkLcdPresentationSnap(&lcdPresentation, 0);
				} else if (action == MENUBAR_ACTION_DEBUG_MEMORY_MAP) {
					bool wasEnabled = standaloneMemoryMapIsEnabled(&memoryMap);
					int oldLeftWidth = memoryMapPanelWidth(&memoryMap);
					int newLeftWidth = wasEnabled ? 0 : standaloneMemoryMapWidth();
					int rightWidth = vramMapPanelWidth(&vramMap);
					if (fullscreen) {
						windowedWidth = windowWidthForMapPanels(windowedWidth, windowedHeight,
							true, oldLeftWidth, newLeftWidth, rightWidth, rightWidth,
							systemStatePanelHeight(systemStateEnabled),
							lcdUartAyPanelHeight(lcdUartAyEnabled), &config);
					} else {
						SDL_GetWindowSize(window, &windowWidth, &windowHeight);
						windowedWidth = windowWidthForMapPanels(windowWidth, windowHeight,
							true, oldLeftWidth, newLeftWidth, rightWidth, rightWidth,
							systemStatePanelHeight(systemStateEnabled),
							lcdUartAyPanelHeight(lcdUartAyEnabled), &config);
						windowedHeight = windowHeight;
					}
					standaloneMemoryMapSetEnabled(&memoryMap, !wasEnabled);
					preferences.memoryMap = !wasEnabled;
					savePreferences(confPath, &preferences);
					updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					int minimumWidth = minimumWindowWidth(&config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					if (windowedWidth < minimumWidth) windowedWidth = minimumWidth;
					if (!fullscreen) SDL_SetWindowSize(window, windowedWidth, windowedHeight);
				} else if (action == MENUBAR_ACTION_DEBUG_CONDENSED_MAP) {
					preferences.memoryMapCondensed = !standaloneMemoryMapIsCondensed(&memoryMap);
					standaloneMemoryMapSetCondensed(&memoryMap, preferences.memoryMapCondensed);
					savePreferences(confPath, &preferences);
				} else if (action == MENUBAR_ACTION_DEBUG_VRAM_MAP) {
					bool wasEnabled = standaloneVramMapIsEnabled(&vramMap);
					int leftWidth = memoryMapPanelWidth(&memoryMap);
					int oldRightWidth = vramMapPanelWidth(&vramMap);
					int newRightWidth = wasEnabled ? 0 : standaloneVramMapWidth();
					if (fullscreen) {
						windowedWidth = windowWidthForMapPanels(windowedWidth, windowedHeight,
							true, leftWidth, leftWidth, oldRightWidth, newRightWidth,
							systemStatePanelHeight(systemStateEnabled),
							lcdUartAyPanelHeight(lcdUartAyEnabled), &config);
					} else {
						SDL_GetWindowSize(window, &windowWidth, &windowHeight);
						windowedWidth = windowWidthForMapPanels(windowWidth, windowHeight,
							true, leftWidth, leftWidth, oldRightWidth, newRightWidth,
							systemStatePanelHeight(systemStateEnabled),
							lcdUartAyPanelHeight(lcdUartAyEnabled), &config);
						windowedHeight = windowHeight;
					}
					standaloneVramMapSetEnabled(&vramMap, !wasEnabled);
					preferences.vramMap = !wasEnabled;
					savePreferences(confPath, &preferences);
					updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					if (!fullscreen) SDL_SetWindowSize(window, windowedWidth, windowedHeight);
				} else if (action == MENUBAR_ACTION_DEBUG_SYSTEM_STATE ||
					action == MENUBAR_ACTION_DEBUG_LCD_UART_AY) {
					int oldHeight = systemStatePanelHeight(systemStateEnabled) +
						lcdUartAyPanelHeight(lcdUartAyEnabled);
					if (action == MENUBAR_ACTION_DEBUG_SYSTEM_STATE) {
						systemStateEnabled = !systemStateEnabled;
						preferences.systemState = systemStateEnabled;
					} else {
						lcdUartAyEnabled = !lcdUartAyEnabled;
						preferences.lcdUartAy = lcdUartAyEnabled;
					}
					int newHeight = systemStatePanelHeight(systemStateEnabled) +
						lcdUartAyPanelHeight(lcdUartAyEnabled);
					if (fullscreen) {
						windowedHeight += newHeight - oldHeight;
					} else {
						SDL_GetWindowSize(window, &windowWidth, &windowHeight);
						windowedWidth = windowWidth;
						windowedHeight = windowHeight + newHeight - oldHeight;
					}
					savePreferences(confPath, &preferences);
					updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					int minimumWidth = minimumWindowWidth(&config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					if (windowedWidth < minimumWidth) windowedWidth = minimumWidth;
					if (!fullscreen) SDL_SetWindowSize(window, windowedWidth, windowedHeight);
				} else if (action == MENUBAR_ACTION_BIOS_BUILTIN) {
					if (rememberBiosSelection(&preferences, "builtin", confPath)) {
						biosSelectionPending = true;
						biosNoticeActive = true;
						biosNoticeDeadline = SDL_GetPerformanceCounter() + frequency * 3;
					}
				} else if (action == MENUBAR_ACTION_BIOS_BROWSE) {
					browserWasPaused = pausedBeforeMenu;
					paused = true;
					if (audio) SDL_ClearQueuedAudio(audio);
					browserSetBiosOnly(&browser, true);
					if (strcmp(preferences.biosPath, "builtin"))
						browserSetDirectoryForFile(&browser, preferences.biosPath);
					browserOpen = true;
					quitPromptActive = false;
				} else if (action >= MENUBAR_ACTION_MAX_FF_SPEED_BASE &&
					action < MENUBAR_ACTION_MAX_FF_SPEED_BASE + 6) {
					config.maxFastForwardSpeed = (unsigned) (action - MENUBAR_ACTION_MAX_FF_SPEED_BASE);
				} else if (action >= MENUBAR_ACTION_FONT_BASE &&
					action < MENUBAR_ACTION_FONT_BASE + STANDALONE_TERMINUS_FONT_COUNT) {
					int oldTopHeight = systemStatePanelHeight(systemStateEnabled);
					int oldBottomHeight = lcdUartAyPanelHeight(lcdUartAyEnabled);
					preferences.fontSize = (enum StandaloneTerminusFontSize)
						(action - MENUBAR_ACTION_FONT_BASE);
					standaloneTerminusFontSetSize(preferences.fontSize);
					int newTopHeight = systemStatePanelHeight(systemStateEnabled);
					int newBottomHeight = lcdUartAyPanelHeight(lcdUartAyEnabled);
					if (!fullscreen) SDL_GetWindowSize(window, &windowWidth, &windowHeight);
					if (!fullscreen) windowedWidth = windowWidth;
					windowedHeight = (fullscreen ? windowedHeight : windowHeight) +
						newTopHeight + newBottomHeight - oldTopHeight - oldBottomHeight;
					updateWindowMinimumSize(window, &config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					int minimumWidth = minimumWindowWidth(&config, &memoryMap, &vramMap,
						systemStateEnabled, lcdUartAyEnabled);
					if (windowedWidth < minimumWidth) windowedWidth = minimumWidth;
					int minimumHeight = minimumWindowHeight(&config, systemStateEnabled,
						lcdUartAyEnabled);
					if (windowedHeight < minimumHeight) windowedHeight = minimumHeight;
					savePreferences(confPath, &preferences);
					if (!fullscreen) SDL_SetWindowSize(window, windowedWidth, windowedHeight);
				} else if (action == MENUBAR_ACTION_CONTROLS) {
					controlsWasPaused = pausedBeforeMenu;
					paused = true;
					swkTapLatchReset(&tapLatchState);
					if (audio) SDL_ClearQueuedAudio(audio);
					standaloneControlsOpen(&preferences.controls);
					quitPromptActive = false;
				} else if (action == MENUBAR_ACTION_LOAD) {
					browserWasPaused = pausedBeforeMenu;
					paused = true;
					if (audio) SDL_ClearQueuedAudio(audio);
					browserSetBiosOnly(&browser, false);
					browserSetDirectory(&browser, preferences.lastRomDirectory[0] ?
						preferences.lastRomDirectory : ".");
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
				if (standaloneControlsKeyMatches(&preferences.controls,
					SWK_CONTROL_FAST_FORWARD, event.key.keysym.scancode) && !browserOpen &&
					!customPaletteOpen && !standaloneControlsIsOpen(&preferences.controls)) {
					fastForward = !fastForward;
					nextFrame = SDL_GetPerformanceCounter();
				}
				if (event.key.keysym.sym == SDLK_p) {
					if (menubarIsOpen(&menubar)) pausedBeforeMenu = !pausedBeforeMenu;
					else paused = !paused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_F2) {
					gamateReset(&g);
					if (config.linked) gamateReset(&second);
					swkTapLatchReset(&tapLatchState);
					swkLcdPresentationSnap(&lcdPresentation, 0);
					swkLcdPresentationSnap(&lcdPresentation, 1);
					if (menubarIsOpen(&menubar)) pausedBeforeMenu = false;
					else paused = false;
					swkAudioPresentationReset(&audioPresentation);
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (standaloneControlsKeyMatches(&preferences.controls,
					SWK_CONTROL_CONTRAST_DOWN, event.key.keysym.scancode) &&
					!config.linked && config.contrast > 1) {
					config.contrast--;
					buildPalette(&config, crc, palette);
				}
				if (standaloneControlsKeyMatches(&preferences.controls,
					SWK_CONTROL_CONTRAST_UP, event.key.keysym.scancode) &&
					!config.linked && config.contrast < 16) {
					config.contrast++;
					buildPalette(&config, crc, palette);
				}
			}
		}
		if (!running) break;
		if (!browserOpen) browserRepeatKey = SDL_SCANCODE_UNKNOWN;
		if (browserOpen && browserRepeatKey != SDL_SCANCODE_UNKNOWN) {
			const Uint8* keyState = SDL_GetKeyboardState(NULL);
			if (!keyState[browserRepeatKey]) browserRepeatKey = SDL_SCANCODE_UNKNOWN;
			else if (SDL_GetPerformanceCounter() >= browserRepeatDeadline) {
				int direction = standaloneControlsKeyMatches(&preferences.controls,
					SWK_CONTROL_UP, browserRepeatKey) ? -1 : 1;
				browserMoveSelection(&browser, direction);
				browserRepeatDeadline = SDL_GetPerformanceCounter() +
					frequency * BROWSER_REPEAT_INTERVAL_MS / 1000;
			}
		}
		if (!paused) {
			uint64_t controllerReads = g.diagnostics.controllerReads;
			const Uint8* keyState = SDL_GetKeyboardState(NULL);
			g.buttons = standaloneControlsReadGamateButtonsFromKeyboardState(
				&preferences.controls, keyState);
			if (config.linked)
				second.buttons = standaloneControlsReadGamateButtonsFromKeyboardState(
					&preferences.playerTwoControls, keyState);
			if (config.tapLatch && !config.linked)
				g.buttons = swkTapLatchApply(&tapLatchState, g.buttons);
			else swkTapLatchReset(&tapLatchState);
			if (inputRecording) {
				bool invalid = !g.rom || g.romSize != recordedRomSize || crc != recordedRomCrc ||
					swkCartridgeCrc32(g.bios, GAMATE_BIOS_SIZE) != recordedBiosCrc ||
					(recordedFrame && g.cpu.cycles <= lastRecordedCycle);
				if (invalid) {
					fprintf(stderr, "Input recording stopped: the machine was reset or content changed.\n");
					fputs("ABORT\n", inputRecording);
					fclose(inputRecording);
					inputRecording = NULL;
					recordingFailed = true;
				} else {
					if (!recordedFrame || g.buttons != lastRecordedButtons)
						fprintf(inputRecording, "I %llu %02X\n", (unsigned long long)g.cpu.cycles, g.buttons);
					lastRecordedCycle = g.cpu.cycles;
					lastRecordedButtons = g.buttons;
					recordedFrame = true;
					if (ferror(inputRecording)) {
						fprintf(stderr, "Input recording stopped: write failed.\n");
						fclose(inputRecording);
						inputRecording = NULL;
						recordingFailed = true;
					}
				}
			}
			if (config.linked) standaloneLinkRunFrame(&standaloneLink);
			else gamateRunFrame(&g);
			if (g.diagnostics.controllerReads != controllerReads)
				swkTapLatchReset(&tapLatchState);
			size_t frames = g.audioCount < g.audioCapacity ? g.audioCount : g.audioCapacity;
			swkAudioPresentationRender(&audioPresentation, samples, frames,
				(enum SwkAudioOutput) config.audio);
			for (size_t i = 0; i < frames; i++) {
				int32_t left = samples[i * 2];
				int32_t right = samples[i * 2 + 1];
				if (preferences.muted) left = right = 0;
				else {
					left = left * (int32_t) preferences.volume / 100;
					right = right * (int32_t) preferences.volume / 100;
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
		unsigned contentWidth = displayWidth(&config);
		unsigned combinedWidth = combinedDisplayWidth(&config);
		unsigned contentHeight = displayHeight(&config);
		if (config.fullFramebuffer) {
			swkDebugRenderFullFramebuffer(&g, palette, pixels[0]);
			if (config.linked)
				swkDebugRenderFullFramebuffer(&second, palette, pixels[1]);
		} else {
			swkLcdPresentationRender(&lcdPresentation, g.frameBuffer, 0, pixels[0], palette);
			if (config.linked)
				swkLcdPresentationRender(&lcdPresentation, second.frameBuffer, 1,
					pixels[1], palette);
		}
		SDL_Rect source = { 0, 0, (int) contentWidth, (int) contentHeight };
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
			updateMenubarSelection(&menubar, &config, &preferences, &memoryMap, &vramMap,
				systemStateEnabled, lcdUartAyEnabled);
			int mapWidth = memoryMapPanelWidth(&memoryMap);
			int vramWidth = vramMapPanelWidth(&vramMap);
			int topPanelHeight = systemStatePanelHeight(systemStateEnabled);
			int bottomPanelHeight = lcdUartAyPanelHeight(lcdUartAyEnabled);
			SDL_Rect gameRect = gameDestinationRect(windowWidth, windowHeight, !fullscreen,
				mapWidth, vramWidth, topPanelHeight, bottomPanelHeight,
				combinedWidth, contentHeight);
			for (unsigned screen = 0; screen < displayScreenCount(&config); ++screen) {
				SDL_UpdateTexture(texture, &source, pixels[screen],
					(int) contentWidth * sizeof(**pixels));
				SDL_Rect screenRect = { gameRect.x + (int) screen * gameRect.w /
						(int) displayScreenCount(&config),
					gameRect.y, gameRect.w / (int) displayScreenCount(&config), gameRect.h };
				SDL_RenderCopy(renderer, texture, &source, &screenRect);
			}
			if (topPanelHeight || bottomPanelHeight) {
				int panelY = fullscreen ? 0 : MENUBAR_HEIGHT;
				int centerWidth = windowWidth - mapWidth - vramWidth;
				SDL_Rect topPanel = { mapWidth, panelY, centerWidth, topPanelHeight };
				SDL_Rect bottomPanel = { mapWidth, windowHeight - bottomPanelHeight,
					centerWidth, bottomPanelHeight };
				if (topPanelHeight) standaloneRegistersDrawSystem(renderer, &g, topPanel);
				if (bottomPanelHeight)
					standaloneRegistersDrawPeripherals(renderer, &g, bottomPanel);
			}
			int panelTop = !fullscreen || menuBarVisible ? MENUBAR_HEIGHT : 0;
			if (mapWidth) {
				SDL_Rect mapRect = { 0, panelTop, mapWidth, windowHeight - panelTop };
				standaloneMemoryMapDraw(renderer, &memoryMap, &g, mapRect);
			}
			if (vramWidth) {
				SDL_Rect mapRect = { windowWidth - vramWidth, panelTop, vramWidth,
					windowHeight - panelTop };
				standaloneVramMapDraw(renderer, &vramMap, &g, mapRect);
			}
			if (paused) drawPausedBadge(renderer, &gameRect);
			if (menuBarVisible)
				menubarDraw(renderer, &menubar, windowWidth,
					menubarIsOpen(&menubar) ? pausedBeforeMenu : paused);
			if (browserOpen) drawBrowser(renderer, &browser, windowWidth, windowHeight);
			if (customPaletteOpen)
				drawCustomPaletteEditor(renderer, windowWidth, windowHeight, &config);
			if (standaloneControlsIsOpen(&preferences.controls))
				standaloneControlsDraw(renderer, &preferences.controls, windowWidth, windowHeight);
			Uint8 promptAlpha = popupAlpha(&quitPromptActive,
				SDL_GetPerformanceCounter(), quitPromptDeadline, frequency);
			drawQuitPrompt(renderer, windowWidth, windowHeight, promptAlpha);
			Uint8 biosNoticeAlpha = popupAlpha(&biosNoticeActive,
				SDL_GetPerformanceCounter(), biosNoticeDeadline, frequency);
			drawPopup(renderer, windowWidth, windowHeight, "SELECTED BIOS WILL",
				"APPLY ON RESTART", biosNoticeAlpha);
		}
		SDL_RenderPresent(renderer);
		uint64_t now = SDL_GetPerformanceCounter();
		unsigned speed = 1;
		if (!paused && fastForward) {
			static const unsigned speeds[] = { 2, 3, 4, 6, 8, 0 };
			speed = speeds[config.maxFastForwardSpeed];
		}
		if (speed) {
			nextFrame += frequency * GAMATE_CLOCKS_PER_FRAME / 4433000 / speed;
			if (nextFrame > now) SDL_Delay((Uint32) ((nextFrame - now) * 1000 / frequency));
			else if (now - nextFrame > frequency / 4) nextFrame = now;
		} else {
			nextFrame = now;
		}
	}
	if (inputRecording) {
		if (!recordedFrame || !g.rom || g.romSize != recordedRomSize || crc != recordedRomCrc ||
			swkCartridgeCrc32(g.bios, GAMATE_BIOS_SIZE) != recordedBiosCrc || g.cpu.cycles <= lastRecordedCycle) {
			fputs("ABORT\n", inputRecording);
			recordingFailed = true;
		} else fprintf(inputRecording, "END %llu\n", (unsigned long long)g.cpu.cycles);
		if (fclose(inputRecording)) {
			fprintf(stderr, "Input recording could not be finalized.\n");
			recordingFailed = true;
		}
	}
	if (audio) SDL_CloseAudioDevice(audio);
	SDL_DestroyTexture(texture);
	SDL_DestroyRenderer(renderer);
	SDL_DestroyWindow(window);
	SDL_Quit();
	browserClearEntries(&browser);
	freeStandaloneStateSlots(stateSlots);
	free(biosFile);
	gamateFree(&g);
	gamateFree(&second);
	return recordingFailed ? 1 : 0;
}
