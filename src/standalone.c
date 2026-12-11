/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "gamate/gamate.h"

#include <SDL.h>
#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Config { bool mono; };

static bool createConfig(const char* path) {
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
		if (!strcmp(key, "superwhizkid_audio_output") &&
				(!strcmp(value, "stereo") || !strcmp(value, "mono"))) {
			config->mono = !strcmp(value, "mono");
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
	const char* files[2];
	unsigned fileCount = 0;
	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "--config") && i + 1 < argc && !configPath)
			configPath = argv[++i];
		else if (argv[i][0] != '-' && fileCount < 2) files[fileCount++] = argv[i];
		else { fileCount = 0; break; }
	}
	if (fileCount != 2) {
		fprintf(stderr, "Usage: %s [--config FILE] BIOS CARTRIDGE\n", argv[0]);
		return 2;
	}
	struct Config config = { 0 };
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
	size_t biosSize = 0, romSize = 0;
	uint8_t* bios = readFile(files[0], &biosSize);
	uint8_t* rom = readFile(files[1], &romSize);
	struct Gamate g;
	gamateInit(&g);
	bool loaded = bios && rom && gamateLoad(&g, rom, romSize, bios, biosSize);
	free(bios);
	free(rom);
	if (!loaded) {
		fprintf(stderr, "Could not load BIOS or cartridge (BIOS must be 4096 bytes).\n");
		return 1;
	}
	if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO) != 0) {
		fprintf(stderr, "SDL initialization failed: %s\n", SDL_GetError());
		gamateFree(&g);
		return 1;
	}
	SDL_Window* window = SDL_CreateWindow("superwhizkid", SDL_WINDOWPOS_CENTERED,
		SDL_WINDOWPOS_CENTERED, GAMATE_WIDTH * 4, GAMATE_HEIGHT * 4, SDL_WINDOW_RESIZABLE);
	SDL_Renderer* renderer = window ? SDL_CreateRenderer(window, -1, 0) : NULL;
	SDL_Texture* texture = renderer ? SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB565,
		SDL_TEXTUREACCESS_STREAMING, GAMATE_WIDTH, GAMATE_HEIGHT) : NULL;
	if (!texture) {
		fprintf(stderr, "Could not create display: %s\n", SDL_GetError());
		if (renderer) SDL_DestroyRenderer(renderer);
		if (window) SDL_DestroyWindow(window);
		SDL_Quit();
		gamateFree(&g);
		return 1;
	}
	SDL_RenderSetLogicalSize(renderer, GAMATE_WIDTH, GAMATE_HEIGHT);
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
	const uint16_t palette[4] = { 0xffff, 0xad55, 0x52aa, 0x0000 };
	bool running = true, paused = false;
	uint64_t nextFrame = SDL_GetPerformanceCounter();
	const uint64_t frequency = SDL_GetPerformanceFrequency();
	while (running) {
		SDL_Event event;
		while (SDL_PollEvent(&event)) {
			if (event.type == SDL_QUIT) running = false;
			if (event.type == SDL_KEYDOWN && !event.key.repeat) {
				if (event.key.keysym.sym == SDLK_ESCAPE) running = false;
				if (event.key.keysym.sym == SDLK_F5) {
					paused = !paused;
					if (audio) SDL_ClearQueuedAudio(audio);
				}
				if (event.key.keysym.sym == SDLK_F2) {
					gamateReset(&g);
					if (audio) SDL_ClearQueuedAudio(audio);
				}
			}
		}
		g.buttons = readButtons();
		if (!paused) {
			gamateRunFrame(&g);
			size_t frames = g.audioCount < g.audioCapacity ? g.audioCount : g.audioCapacity;
			if (config.mono) {
				for (size_t i = 0; i < frames; i++) {
					int16_t mono = (int16_t) (((int32_t) samples[i * 2] + samples[i * 2 + 1]) / 2);
					samples[i * 2] = samples[i * 2 + 1] = mono;
				}
			}
			if (audio && SDL_GetQueuedAudioSize(audio) < 48000 * 4 / 5)
				SDL_QueueAudio(audio, samples, (Uint32) (frames * 4));
		}
		for (size_t i = 0; i < GAMATE_WIDTH * GAMATE_HEIGHT; ++i)
			pixels[i] = palette[g.frameBuffer[i] & 3];
		SDL_UpdateTexture(texture, NULL, pixels, GAMATE_WIDTH * sizeof(*pixels));
		SDL_RenderClear(renderer);
		SDL_RenderCopy(renderer, texture, NULL, NULL);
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
	gamateFree(&g);
	return 0;
}
