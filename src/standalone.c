/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "gamate/gamate.h"

#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>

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
	if (argc != 3) {
		fprintf(stderr, "Usage: %s BIOS CARTRIDGE\n", argv[0]);
		return 2;
	}
	size_t biosSize = 0, romSize = 0;
	uint8_t* bios = readFile(argv[1], &biosSize);
	uint8_t* rom = readFile(argv[2], &romSize);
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
			if (audio && SDL_GetQueuedAudioSize(audio) < 48000 * 4 / 5)
				SDL_QueueAudio(audio, samples, (Uint32) (g.audioCount * 4));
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
