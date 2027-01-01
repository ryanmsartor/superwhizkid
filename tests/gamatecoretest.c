/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "libretro.h"

#include <assert.h>
#ifndef _WIN32
#include <dlfcn.h>
#else
#include <direct.h>
#include <windows.h>
#endif
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <zlib.h>

#ifdef _WIN32
#define removeFile _unlink
#define removeDirectory _rmdir
#else
#define removeFile unlink
#define removeDirectory rmdir
#endif

static char systemDirectory[PATH_MAX];
static unsigned activeButton = ~0u, polls, videoFrames, audioBatches;
static int16_t activeAnalogX, activeAnalogY;
static int16_t activeRightAnalogX, activeRightAnalogY;
static unsigned extraActiveButton[2] = { ~0u, ~0u };
static bool videoVaries, audioActive, audioChannelsDiffer, lastAudioChannelsEqual;
static bool sawAccurateBackground;
static int16_t lastAudio[2048 * 2];
static size_t lastAudioFrames;
static const char* paletteOption = "original";
static const char* customColorOptions[5][3] = {
	{ "31", "63", "31" }, { "21", "42", "21" }, { "10", "21", "10" },
	{ "0", "0", "0" }, { "0", "0", "0" }
};
static const char* contrastOption = "8";
static const char* audioOutputOption = "stereo";
static const char* tapLatchOption = "off";
static const char* ghostingOption = "off";
static const char* flickerOption = "off";
static const char* fullFramebufferOption = "off";
static const char* biosOption = "umc";
static const char* skipIntroOption = "off";
static const char* dualModeOption = "off";
static const char* dualScreenOption = "1P";
static const char* compositeControlsOption = "specialized";
static bool optionUpdate, modernOptions, legacyOptions, supportModernOptions = true;
static unsigned coreOptionsVersion = 2;
static unsigned dualModeReads, controllerPortCount;
static bool countDualModeReads = true;
static bool sideBySideInputDescriptors, headToHeadInputDescriptors;
static struct retro_core_options_update_display_callback optionsDisplayCallback;
static unsigned customOptionsShown, customOptionsHidden;
static unsigned dualOptionsShown, dualOptionsHidden;
static bool sawPaletteLight, frameIsGreyscale;
static bool fastForwardEnabled, supportFastForwardOverride = true;
static unsigned fastForwardOverrideCalls;
static struct retro_fastforwarding_override fastForwardOverride;
static uint16_t firstVideoPixel;
static uint16_t fullFramebufferPixel;
static uint16_t capturedVideo[256 * 256];
static unsigned lastVideoWidth, lastVideoHeight, geometryUpdates;
static struct retro_game_geometry lastGeometry;
static bool fullFramebufferOutline;
static bool reportVideoHash;
static uint32_t videoHash = 2166136261U;
static unsigned messageCount;
static char lastMessage[128];
static struct retro_netpacket_callback netpacket;
static bool netpacketRegistered;
static uint8_t sentPacket[512];
static size_t sentPacketSize;
static int sentPacketFlags;
static uint16_t sentPacketClient;
static unsigned secondActiveButton = ~0u;

static void netpacketSend(int flags, const void* data, size_t size, uint16_t clientId) {
	assert(data && size <= sizeof(sentPacket));
	memcpy(sentPacket, data, size);
	sentPacketSize = size;
	sentPacketFlags = flags;
	sentPacketClient = clientId;
}

static unsigned optionMask(const char* key) {
	static const char* keys[] = {
		"superwhizkid_palette", "superwhizkid_contrast", "superwhizkid_audio_output",
		"superwhizkid_tap_latch",
		"superwhizkid_lcd_ghosting",
		"superwhizkid_flicker_reduction", "superwhizkid_debug_full_framebuffer",
		"superwhizkid_bios", "superwhizkid_skip_intro", "superwhizkid_dual_mode",
		"superwhizkid_dual_screen", "superwhizkid_composite_controls"
	};
	for (unsigned i = 0; i < sizeof(keys) / sizeof(*keys); i++) {
		if (!strcmp(key, keys[i])) return 1u << i;
	}
	return 0;
}

static const char* expectedOptionDefault(const char* key) {
	if (!strcmp(key, "superwhizkid_palette")) return "original";
	if (!strcmp(key, "superwhizkid_contrast")) return "8";
	if (!strcmp(key, "superwhizkid_audio_output")) return "stereo";
	if (!strcmp(key, "superwhizkid_bios")) return "umc";
	if (!strcmp(key, "superwhizkid_dual_screen")) return "1P";
	if (!strcmp(key, "superwhizkid_composite_controls")) return "specialized";
	return "off";
}

static bool customColorIndex(const char* key, unsigned* color, unsigned* channel) {
	static const char* suffixes[] = { "red", "green", "blue" };
	static const char* names[] = { "shade0", "shade1", "shade2", "shade3", "ink" };
	for (unsigned c = 0; c < 5; c++) {
		for (unsigned k = 0; k < 3; k++) {
			char expected[64];
			snprintf(expected, sizeof(expected), "superwhizkid_custom_%s_%s", names[c], suffixes[k]);
			if (!strcmp(key, expected)) {
				if (color) *color = c;
				if (channel) *channel = k;
				return true;
			}
		}
	}
	return false;
}

static unsigned colorDistance(uint16_t a, uint16_t b) {
	int ar = a >> 11, ag = a >> 5 & 63, ab = a & 31;
	int br = b >> 11, bg = b >> 5 & 63, bb = b & 31;
	return (unsigned) (abs(ar - br) + abs(ag - bg) + abs(ab - bb));
}

static uint32_t testCrc32(const uint8_t* data, size_t size) {
	uint32_t crc = 0xFFFFFFFF;
	for (size_t i = 0; i < size; i++) {
		crc ^= data[i];
		for (unsigned bit = 0; bit < 8; bit++)
			crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t) -(int32_t) (crc & 1));
	}
	return ~crc;
}

static void zipPut16(uint8_t* data, uint16_t value) {
	data[0] = (uint8_t) value;
	data[1] = (uint8_t) (value >> 8);
}

static void zipPut32(uint8_t* data, uint32_t value) {
	zipPut16(data, (uint16_t) value);
	zipPut16(data + 2, (uint16_t) (value >> 16));
}

static uint8_t* makeStoredRomZip(const char* name, const uint8_t* rom, size_t romSize,
	size_t* archiveSize) {
	size_t nameLength = strlen(name);
	size_t localSize = 30 + nameLength + romSize;
	size_t directorySize = 46 + nameLength;
	*archiveSize = localSize + directorySize + 22;
	uint8_t* archive = calloc(1, *archiveSize);
	assert(archive);
	uint32_t crc = (uint32_t) crc32(crc32(0L, Z_NULL, 0), rom, (uInt) romSize);
	zipPut32(archive, 0x04034B50);
	zipPut16(archive + 4, 20);
	zipPut32(archive + 14, crc);
	zipPut32(archive + 18, (uint32_t) romSize);
	zipPut32(archive + 22, (uint32_t) romSize);
	zipPut16(archive + 26, (uint16_t) nameLength);
	memcpy(archive + 30, name, nameLength);
	memcpy(archive + 30 + nameLength, rom, romSize);
	uint8_t* entry = archive + localSize;
	zipPut32(entry, 0x02014B50);
	zipPut16(entry + 4, 20);
	zipPut16(entry + 6, 20);
	zipPut32(entry + 16, crc);
	zipPut32(entry + 20, (uint32_t) romSize);
	zipPut32(entry + 24, (uint32_t) romSize);
	zipPut16(entry + 28, (uint16_t) nameLength);
	memcpy(entry + 46, name, nameLength);
	uint8_t* end = entry + directorySize;
	zipPut32(end, 0x06054B50);
	zipPut16(end + 8, 1);
	zipPut16(end + 10, 1);
	zipPut32(end + 12, (uint32_t) directorySize);
	zipPut32(end + 16, (uint32_t) localSize);
	return archive;
}

static bool environment(unsigned command, void* data) {
	switch (command) {
	case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
		if (!supportModernOptions) return false;
		*(unsigned*) data = coreOptionsVersion;
		return true;
	case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2: {
		const struct retro_core_options_v2* set = data;
		bool category = set && set->categories && set->categories[0].key &&
			!strcmp(set->categories[0].key, "custom_palette") &&
			set->categories[0].desc && !strcmp(set->categories[0].desc, "Custom Palette");
		bool customAfterPalette = set && set->definitions && set->definitions[0].key &&
			!strcmp(set->definitions[0].key, "superwhizkid_palette") &&
			set->definitions[1].key && customColorIndex(set->definitions[1].key, NULL, NULL) &&
			set->definitions[16].key &&
			!strcmp(set->definitions[16].key, "superwhizkid_contrast");
		unsigned baseMask = 0, customCount = 0;
		bool defaults = true, paletteCustom = false, channelRanges = true;
		bool dualModeValues = false, dualScreenValues = false, compositeControlsValues = false, removedDualLinkOption = false;
		for (const struct retro_core_option_v2_definition* option = set ? set->definitions : NULL;
				option && option->key; option++) {
			unsigned color, channel;
			if (customColorIndex(option->key, &color, &channel)) {
				customCount++;
				unsigned limit = channel == 1 ? 64 : 32;
				for (unsigned i = 0; i < limit; i++) {
					char expected[3];
					if (i < 10) {
						expected[0] = (char) ('0' + i);
						expected[1] = '\0';
					} else {
						expected[0] = (char) ('0' + i / 10);
						expected[1] = (char) ('0' + i % 10);
						expected[2] = '\0';
					}
					channelRanges &= option->values[i].value &&
						!strcmp(option->values[i].value, expected);
				}
				channelRanges &= !option->values[limit].value && option->category_key &&
					!strcmp(option->category_key, "custom_palette") && option->default_value &&
					!strcmp(option->default_value, customColorOptions[color][channel]);
				continue;
			}
			baseMask |= optionMask(option->key);
			removedDualLinkOption |= !strcmp(option->key, "superwhizkid_dual_link");
			if (!strcmp(option->key, "superwhizkid_palette"))
				paletteCustom = option->values[5].value &&
					!strcmp(option->values[5].value, "custom");
			if (!strcmp(option->key, "superwhizkid_dual_mode"))
				dualModeValues = option->values[0].value && !strcmp(option->values[0].value, "off") &&
					option->values[1].value && !strcmp(option->values[1].value, "on") &&
					!option->values[2].value;
			if (!strcmp(option->key, "superwhizkid_dual_screen"))
				dualScreenValues = option->values[0].value && !strcmp(option->values[0].value, "1P") &&
					option->values[1].value && !strcmp(option->values[1].value, "2P") &&
					option->values[2].value && !strcmp(option->values[2].value, "side_by_side") &&
					option->values[3].value && !strcmp(option->values[3].value, "head_to_head") &&
					!option->values[4].value;
			if (!strcmp(option->key, "superwhizkid_composite_controls"))
				compositeControlsValues = option->values[0].value &&
					!strcmp(option->values[0].value, "specialized") && option->values[1].value &&
					!strcmp(option->values[1].value, "standard") && !option->values[2].value;
			const char* expected = expectedOptionDefault(option->key);
			defaults &= option->default_value && !strcmp(option->default_value, expected);
		}
		modernOptions = category && customAfterPalette && baseMask == 0xFFF &&
			customCount == 15 && defaults && paletteCustom && channelRanges && dualModeValues &&
			dualScreenValues && compositeControlsValues && !removedDualLinkOption;
		return true;
	}
	case RETRO_ENVIRONMENT_SET_CORE_OPTIONS: {
		const struct retro_core_option_definition* options = data;
		bool customAfterPalette = options && options[0].key &&
			!strcmp(options[0].key, "superwhizkid_palette") && options[1].key &&
			customColorIndex(options[1].key, NULL, NULL) && options[16].key &&
			!strcmp(options[16].key, "superwhizkid_contrast");
		unsigned mask = 0, customCount = 0;
		bool defaults = true, audioValues = false, paletteLabels = false;
		bool yellowPaletteValues = false;
		bool contrastValues = false, flickerValues = false, debugValues = false, biosValues = false;
		bool dualModeValues = false, dualScreenValues = false, compositeControlsValues = false, removedDualLinkOption = false;
		for (; options && options->key; options++) {
			unsigned color, channel;
			if (customColorIndex(options->key, &color, &channel)) {
				customCount++;
				defaults &= options->default_value &&
					!strcmp(options->default_value, customColorOptions[color][channel]);
				continue;
			}
			mask |= optionMask(options->key);
			removedDualLinkOption |= !strcmp(options->key, "superwhizkid_dual_link");
			if (!strcmp(options->key, "superwhizkid_audio_output")) {
				audioValues = options->values[0].value &&
					!strcmp(options->values[0].value, "stereo") &&
					options->values[1].value && !strcmp(options->values[1].value, "mono") &&
					options->values[2].value && !strcmp(options->values[2].value, "speaker") &&
					!options->values[3].value;
			}
			if (!strcmp(options->key, "superwhizkid_palette")) {
				paletteLabels = options->values[1].value &&
					!strcmp(options->values[1].value, "auto") && options->values[1].label &&
					!strcmp(options->values[1].label, "Auto") && options->values[2].label &&
					!strcmp(options->values[2].label, "Gamate LCD");
				yellowPaletteValues = options->values[4].value &&
					!strcmp(options->values[4].value, "yellow_rgb") &&
					options->values[4].label &&
					!strcmp(options->values[4].label, "RGB") && options->values[5].value &&
					!strcmp(options->values[5].value, "custom") && !options->values[6].value;
			}
			if (!strcmp(options->key, "superwhizkid_contrast")) {
				contrastValues = true;
				for (unsigned i = 0; i < 16; i++) {
					char expectedValue[3];
					snprintf(expectedValue, sizeof(expectedValue), "%u", i + 1);
					contrastValues &= options->values[i].value &&
						!strcmp(options->values[i].value, expectedValue);
				}
				contrastValues &= !options->values[16].value && options->values[7].label &&
					!strcmp(options->values[7].label, "8 (default)");
			}
			if (!strcmp(options->key, "superwhizkid_flicker_reduction")) {
				flickerValues = options->values[1].value &&
					!strcmp(options->values[1].value, "auto") && options->values[1].label &&
					!strcmp(options->values[1].label, "Auto") && options->values[2].value &&
					!strcmp(options->values[2].value, "1") && options->values[4].value &&
					!strcmp(options->values[4].value, "3") && !options->values[5].value;
			}
			if (!strcmp(options->key, "superwhizkid_debug_full_framebuffer")) {
				debugValues = options->values[0].value &&
					!strcmp(options->values[0].value, "off") && options->values[1].value &&
					!strcmp(options->values[1].value, "on") && !options->values[2].value;
			}
			if (!strcmp(options->key, "superwhizkid_bios")) {
				biosValues = options->values[0].value &&
					!strcmp(options->values[0].value, "umc") &&
					options->values[1].value && !strcmp(options->values[1].value, "bit") &&
					options->values[2].value && !strcmp(options->values[2].value, "swk") &&
					options->values[2].label &&
					!strcmp(options->values[2].label, "SWK (built-in)") && !options->values[3].value;
			}
			if (!strcmp(options->key, "superwhizkid_dual_mode"))
				dualModeValues = options->values[0].value && !strcmp(options->values[0].value, "off") &&
					options->values[1].value && !strcmp(options->values[1].value, "on") &&
					!options->values[2].value;
			if (!strcmp(options->key, "superwhizkid_dual_screen"))
				dualScreenValues = options->values[0].value && !strcmp(options->values[0].value, "1P") &&
					options->values[1].value && !strcmp(options->values[1].value, "2P") &&
					options->values[2].value && !strcmp(options->values[2].value, "side_by_side") &&
					options->values[3].value && !strcmp(options->values[3].value, "head_to_head") &&
					!options->values[4].value;
			if (!strcmp(options->key, "superwhizkid_composite_controls"))
				compositeControlsValues = options->values[0].value &&
					!strcmp(options->values[0].value, "specialized") && options->values[1].value &&
					!strcmp(options->values[1].value, "standard") && !options->values[2].value;
			const char* expected = expectedOptionDefault(options->key);
			defaults &= options->default_value && !strcmp(options->default_value, expected);
		}
		modernOptions = customAfterPalette && mask == 0xFFF && customCount == 15 &&
			defaults && audioValues && paletteLabels && yellowPaletteValues && contrastValues &&
			flickerValues && debugValues && biosValues && dualModeValues && dualScreenValues &&
			compositeControlsValues && !removedDualLinkOption;
		return true;
	}
	case RETRO_ENVIRONMENT_SET_VARIABLES: {
		const struct retro_variable* variables = data;
		const struct retro_variable* allVariables = variables;
		bool customAfterPalette = variables && variables[0].key &&
			!strcmp(variables[0].key, "superwhizkid_palette") && variables[1].key &&
			customColorIndex(variables[1].key, NULL, NULL) && variables[16].key &&
			!strcmp(variables[16].key, "superwhizkid_contrast");
		unsigned mask = 0, customCount = 0;
		bool yellowPaletteValues = false, flickerValues = false;
		bool debugValues = false, biosValues = false;
		for (; variables && variables->key; variables++) {
			unsigned color, channel;
			if (customColorIndex(variables->key, &color, &channel)) {
				customCount++;
				continue;
			}
			mask |= optionMask(variables->key);
			if (!strcmp(variables->key, "superwhizkid_palette")) {
				yellowPaletteValues = variables->value &&
					strstr(variables->value, "original|auto|accurate|greyscale|yellow_rgb|custom") != NULL;
			}
			if (!strcmp(variables->key, "superwhizkid_flicker_reduction")) {
				flickerValues = variables->value && !strcmp(variables->value,
					"Redraw Flicker Reduction; off|auto|1|2|3");
			}
			if (!strcmp(variables->key, "superwhizkid_bios")) {
				biosValues = variables->value &&
					!strcmp(variables->value, "BIOS Priority (SWK built-in); umc|bit|swk");
			}
			if (!strcmp(variables->key, "superwhizkid_debug_full_framebuffer")) {
				debugValues = variables->value && !strcmp(variables->value,
					"Debug: Display Full Framebuffer; off|on");
			}
		}
		bool dualModeValues = false, dualScreenValues = false, compositeControlsValues = false, removedDualLinkOption = false;
		legacyOptions = customAfterPalette && mask == 0xFFF && customCount == 15 && yellowPaletteValues &&
			flickerValues && debugValues && biosValues;
		for (const struct retro_variable* option = allVariables; option && option->key; option++) {
			if (!strcmp(option->key, "superwhizkid_dual_mode"))
				dualModeValues = option->value && strstr(option->value,
					"Local Two-Player Mode (requires core restart); off|on");
			if (!strcmp(option->key, "superwhizkid_dual_screen"))
				dualScreenValues = option->value && strstr(option->value,
					"Screen; 1P|2P|side_by_side|head_to_head");
			if (!strcmp(option->key, "superwhizkid_composite_controls"))
				compositeControlsValues = option->value && strstr(option->value,
					"Composite View Controls; specialized|standard");
			removedDualLinkOption |= !strcmp(option->key, "superwhizkid_dual_link");
		}
		legacyOptions &= dualModeValues && dualScreenValues && compositeControlsValues && !removedDualLinkOption;
		return true;
	}
	case RETRO_ENVIRONMENT_SET_NETPACKET_INTERFACE:
		netpacket = *(const struct retro_netpacket_callback*) data;
		netpacketRegistered = netpacket.start && netpacket.receive && netpacket.stop &&
			netpacket.poll && netpacket.connected && netpacket.disconnected &&
			netpacket.protocol_version && !strcmp(netpacket.protocol_version,
				"superwhizkid-gamate-link-1");
		return true;
	case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK:
		optionsDisplayCallback = *(const struct retro_core_options_update_display_callback*) data;
		return true;
	case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY: {
		const struct retro_core_option_display* display = data;
		unsigned color, channel;
		if (display && customColorIndex(display->key, &color, &channel)) {
			if (display->visible) customOptionsShown++;
			else customOptionsHidden++;
		} else if (display && (!strcmp(display->key, "superwhizkid_dual_screen") ||
				!strcmp(display->key, "superwhizkid_composite_controls"))) {
			if (display->visible) dualOptionsShown++;
			else dualOptionsHidden++;
		}
		return true;
	}
	case RETRO_ENVIRONMENT_GET_VARIABLE: {
		struct retro_variable* variable = data;
		if (!strcmp(variable->key, "superwhizkid_dual_mode")) {
			if (countDualModeReads) dualModeReads++;
			variable->value = dualModeOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_dual_screen")) {
			variable->value = dualScreenOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_composite_controls")) {
			variable->value = compositeControlsOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_palette")) {
			variable->value = paletteOption;
			return true;
		}
		unsigned color, channel;
		if (customColorIndex(variable->key, &color, &channel)) {
			variable->value = customColorOptions[color][channel];
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_contrast")) {
			variable->value = contrastOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_audio_output")) {
			variable->value = audioOutputOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_tap_latch")) {
			variable->value = tapLatchOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_lcd_ghosting")) {
			variable->value = ghostingOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_flicker_reduction")) {
			variable->value = flickerOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_debug_full_framebuffer")) {
			variable->value = fullFramebufferOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_bios")) {
			variable->value = biosOption;
			return true;
		}
		if (!strcmp(variable->key, "superwhizkid_skip_intro")) {
			variable->value = skipIntroOption;
			return true;
		}
		return false;
	}
	case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
		*(bool*) data = optionUpdate;
		optionUpdate = false;
		return true;
	case RETRO_ENVIRONMENT_SET_VARIABLE: {
		const struct retro_variable* variable = data;
		if (variable && !strcmp(variable->key, "superwhizkid_contrast")) {
			contrastOption = variable->value;
			return true;
		}
		return false;
	}
	case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
		*(const char**) data = systemDirectory;
		return true;
	case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
		return *(const enum retro_pixel_format*) data == RETRO_PIXEL_FORMAT_RGB565;
	case RETRO_ENVIRONMENT_SET_GEOMETRY:
		lastGeometry = *(const struct retro_game_geometry*) data;
		geometryUpdates++;
		return true;
	case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO: {
		const struct retro_controller_info* controllers = data;
		controllerPortCount = 0;
		while (controllers && controllers[controllerPortCount].types)
			controllerPortCount++;
		return true;
	}
	case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS: {
		const struct retro_input_descriptor* descriptors = data;
		bool p1Start = false, p2Start = false, p1Stick = false, p2Stick = false;
		bool p2FaceUp = false, p1Shoulders = false, p2Shoulders = false;
		bool p1Select = false, p2Select = false;
		bool p1UpLeft = false, p1RightUp = false, p1DownRight = false, p1LeftDown = false;
		bool p1StickA = false, p1StickB = false;
		bool p2FaceA = false, p2FaceB = false, p2RotatedX = false, p2RotatedY = false;
		for (const struct retro_input_descriptor* input = descriptors;
				input && input->description; input++) {
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_L3 &&
				!strcmp(input->description, "Start (P1)")) p1Start = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_R3 &&
				!strcmp(input->description, "Start (P2)")) p2Start = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_LEFT) p1Stick = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_RIGHT) p2Stick = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_X &&
				!strcmp(input->description, "Up (P2)")) p2FaceUp = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_L &&
				!strcmp(input->description, "B (P1)") && input->index == 0) p1Shoulders = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_R2 &&
				!strcmp(input->description, "A (P2)") && input->index == 0) p2Shoulders = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_SELECT &&
				!strcmp(input->description, "Select (P1)")) p1Select = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_START &&
				!strcmp(input->description, "Select (P2)")) p2Select = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_UP &&
				!strcmp(input->description, "Left (P1)")) p1UpLeft = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_RIGHT &&
				!strcmp(input->description, "Up (P1)")) p1RightUp = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_DOWN &&
				!strcmp(input->description, "Right (P1)")) p1DownRight = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_LEFT &&
				!strcmp(input->description, "Down (P1)")) p1LeftDown = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_LEFT &&
				!strcmp(input->description, "A (stick up/down) (P1)")) p1StickA = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_LEFT &&
				!strcmp(input->description, "B (stick left/right) (P1)")) p1StickB = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_RIGHT &&
				input->id == RETRO_DEVICE_ID_ANALOG_X &&
				strstr(input->description, "Rotated D-pad")) p2RotatedX = true;
			if (input->port == 0 && input->device == RETRO_DEVICE_ANALOG &&
				input->index == RETRO_DEVICE_INDEX_ANALOG_RIGHT &&
				input->id == RETRO_DEVICE_ID_ANALOG_Y &&
				strstr(input->description, "Rotated D-pad")) p2RotatedY = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_X &&
				!strcmp(input->description, "A (P2)") && input->index == 0) p2FaceA = true;
			if (input->port == 0 && input->id == RETRO_DEVICE_ID_JOYPAD_A &&
				!strcmp(input->description, "B (P2)") && input->index == 0) p2FaceB = true;
		}
		sideBySideInputDescriptors = p1Start && p2Start && p1Stick && p2Stick &&
			p2FaceUp && p1Shoulders && p2Shoulders && p1Select && p2Select;
		headToHeadInputDescriptors = p1UpLeft && p1RightUp && p1DownRight && p1LeftDown &&
			p1StickA && p1StickB &&
			p2FaceA && p2FaceB && p2RotatedX && p2RotatedY && p2Select;
		return true;
	}
	case RETRO_ENVIRONMENT_SET_MESSAGE:
		messageCount++;
		snprintf(lastMessage, sizeof(lastMessage), "%s", ((const struct retro_message*) data)->msg);
		return true;
	case RETRO_ENVIRONMENT_SET_FASTFORWARDING_OVERRIDE:
		fastForwardOverrideCalls++;
		if (!supportFastForwardOverride) return false;
		fastForwardOverride = *(const struct retro_fastforwarding_override*) data;
		fastForwardEnabled = fastForwardOverride.fastforward;
		return true;
	default:
		return false;
	}
}

static void video(const void* data, unsigned width, unsigned height, size_t pitch) {
	assert(data && (width == 160 || width == 256 || width == 300 || width == 320) &&
		pitch >= width * sizeof(uint16_t));
	assert((width == 160 || width == 320) ? height == 150 :
		width == 300 ? height == 160 : height == 256);
	lastVideoWidth = width;
	lastVideoHeight = height;
	const uint16_t* first = data;
	firstVideoPixel = first[0];
	if (width == 256) {
		const uint16_t* row9 = (const uint16_t*) ((const uint8_t*) data + 9 * pitch);
		const uint16_t* row10 = (const uint16_t*) ((const uint8_t*) data + 10 * pitch);
		const uint16_t* row160 = (const uint16_t*) ((const uint8_t*) data + 160 * pitch);
		fullFramebufferPixel = row10[0];
		fullFramebufferOutline = row9[0] == 0xF800 && row10[255] == 0xF800 &&
			row10[160] == 0xF800 && row160[0] == 0xF800;
	}
	for (unsigned y = 0; y < height; y++) {
		const uint16_t* row = (const uint16_t*) ((const uint8_t*) data + y * pitch);
		memcpy(capturedVideo + y * width, row, width * sizeof(*row));
	}
	frameIsGreyscale = true;
	for (unsigned y = 0; y < height; y++) {
		const uint16_t* row = (const uint16_t*) ((const uint8_t*) data + y * pitch);
		for (unsigned x = 0; x < width; x++) videoVaries |= row[x] != first[0];
		for (unsigned x = 0; x < width; x++) {
			sawAccurateBackground |= row[x] == 0x8C6A;
			if (reportVideoHash) {
				videoHash = (videoHash ^ (uint8_t) row[x]) * 16777619U;
				videoHash = (videoHash ^ (row[x] >> 8)) * 16777619U;
			}
			sawPaletteLight |= row[x] == 0xFFFF;
			frameIsGreyscale &= row[x] == 0xFFFF || row[x] == 0xAD55 ||
				row[x] == 0x52AA || row[x] == 0x0000;
		}
	}
	videoFrames++;
}

static void audioSample(int16_t left, int16_t right) { (void) left; (void) right; }

static size_t audioBatch(const int16_t* data, size_t frames) {
	assert(frames <= sizeof(lastAudio) / sizeof(lastAudio[0]) / 2);
	memcpy(lastAudio, data, frames * 2 * sizeof(*data));
	lastAudioFrames = frames;
	lastAudioChannelsEqual = true;
	for (size_t i = 0; i < frames; i++) {
		audioActive |= data[i * 2] != 0 || data[i * 2 + 1] != 0;
		audioChannelsDiffer |= data[i * 2] != data[i * 2 + 1];
		lastAudioChannelsEqual &= data[i * 2] == data[i * 2 + 1];
	}
	audioBatches++;
	return frames;
}

static void inputPoll(void) { polls++; }

static int16_t inputState(unsigned port, unsigned device, unsigned index, unsigned id) {
	if (port > 1) return 0;
	unsigned button = port ? secondActiveButton : activeButton;
	if (device == RETRO_DEVICE_JOYPAD)
		return index == 0 && (id == button || id == extraActiveButton[port]);
	if (device == RETRO_DEVICE_ANALOG) {
		if (port == 0 && index == RETRO_DEVICE_INDEX_ANALOG_LEFT) {
			if (id == RETRO_DEVICE_ID_ANALOG_X) return activeAnalogX;
			if (id == RETRO_DEVICE_ID_ANALOG_Y) return activeAnalogY;
		}
		if (index == RETRO_DEVICE_INDEX_ANALOG_RIGHT) {
			if (id == RETRO_DEVICE_ID_ANALOG_X) return activeRightAnalogX;
			if (id == RETRO_DEVICE_ID_ANALOG_Y) return activeRightAnalogY;
		}
	}
	return 0;
}

static void writeFirmwareFile(const char* name, const uint8_t* firmware) {
	char path[sizeof(systemDirectory) + 24];
	snprintf(path, sizeof(path), "%s/%s", systemDirectory, name);
	FILE* file = fopen(path, "wb");
	assert(file && fwrite(firmware, 1, 0x1000, file) == 0x1000);
	assert(fclose(file) == 0);
}

static void writeTestFirmware(const char* name, uint8_t marker) {
	uint8_t firmware[0x1000] = { 0 };
	// Purpose-written test program: identify its selected BIOS in RAM $0003, initialize one AY tone
	// and a visible pixel, then mirror $4400
	// to RAM whenever RAM $0002 is nonzero. Tests can pause controller reads by clearing that byte.
	// RAM $0004 controls the first displayed byte so LCD response can be tested deterministically.
	// Setting RAM $0005 writes RAM $0006 to the UART and emits its eight clocked data bits once.
	// The temporary discovery filename below does not imply commercial firmware contents.
	uint8_t program[] = {
		0x78,                         // SEI
		0xD8,                         // CLD
		0xA9, marker, 0x8D, 0x03, 0x00, // identify selected synthetic BIOS
		0xA9, 0x20, 0x8D, 0x00, 0x40, // tone A period low
		0xA9, 0x00, 0x8D, 0x01, 0x40, // tone A period high
		0xA9, 0x3E, 0x8D, 0x07, 0x40, // enable tone A only
		0xA9, 0x0F, 0x8D, 0x08, 0x40, // channel A volume
		0xA9, 0x00, 0x8D, 0x09, 0x00, // default controlled plane-1 byte to zero
		0xA9, 0x00, 0x8D, 0x04, 0x50, // plane 0, X address 0
		0xA9, 0x0A, 0x8D, 0x05, 0x50, // row 10 (initial visible top row)
		0xA9, 0x80, 0x8D, 0x07, 0x50, // set its first pixel
		0xAD, 0x02, 0x00,             // loop ($E02F): LDA $0002
		0xF0, 0xFB,                   // BEQ loop
		0xAD, 0x00, 0x44,             // LDA $4400
		0x8D, 0x00, 0x00,             // STA $0000
		0xEE, 0x01, 0x00,             // INC $0001
		0xA9, 0x00, 0x8D, 0x04, 0x50, // reset plane 0/X address
		0xA9, 0x0A, 0x8D, 0x05, 0x50, // reset row 10
		0xAD, 0x04, 0x00,             // read controlled pixel byte
		0x8D, 0x07, 0x50,             // write controlled pixel byte
		0xA9, 0x80, 0x8D, 0x04, 0x50, // reset plane 1/X address
		0xA9, 0x0A, 0x8D, 0x05, 0x50, // reset row 10
		0xAD, 0x09, 0x00,             // read controlled plane-1 byte
		0x8D, 0x07, 0x50,             // write controlled plane-1 byte
		0xAD, 0x0D, 0x00, 0xC9, 0x5A, 0xD0, 0x12, // optional LCD-control test block
		0xAD, 0x0A, 0x00, 0x8D, 0x02, 0x50, // controlled horizontal scroll
		0xAD, 0x0B, 0x00, 0x8D, 0x03, 0x50, // controlled vertical scroll
		0xAD, 0x0C, 0x00, 0x8D, 0x01, 0x50, // controlled LCD flags/window mode
		0xAD, 0x05, 0x00,             // check one-shot UART request
		0xF0, 0x23,                   // skip UART block when zero
		0xAD, 0x06, 0x00,             // transmitter data
		0x8D, 0x00, 0x44,             // load UART transmitter
		0xAD, 0x00, 0x4C, 0xAD, 0x00, 0x4C, // emit eight UART clocks
		0xAD, 0x00, 0x4C, 0xAD, 0x00, 0x4C,
		0xAD, 0x00, 0x4C, 0xAD, 0x00, 0x4C,
		0xAD, 0x00, 0x4C, 0xAD, 0x00, 0x4C,
		0xA9, 0x00, 0x8D, 0x05, 0x00, // clear one-shot request
		0x4C, 0x2F, 0xE0              // JMP loop
	};
	memcpy(firmware, program, sizeof(program));
	uint8_t nmi[] = {
		0xAD, 0x00, 0x48, 0x8D, 0x07, 0x00, // save received byte
		0xEE, 0x08, 0x00, 0x40              // count received-byte NMIs, RTI
	};
	memcpy(firmware + 0x100, nmi, sizeof(nmi));
	firmware[0xFFA] = 0x00;
	firmware[0xFFB] = 0xE1;
	firmware[0xFFC] = 0x00;
	firmware[0xFFD] = 0xE0;
	writeFirmwareFile(name, firmware);
}

static void writeIntroFirmware(const char* name, uint8_t marker) {
	uint8_t firmware[0x1000] = { 0 };
	size_t p = 0;
#define EMIT(byte) do { assert(p < 0xFFC); firmware[p++] = (byte); } while (0)
	EMIT(0x78); // SEI
	EMIT(0xA9); EMIT(marker); EMIT(0x8D); EMIT(0x03); EMIT(0x00); // BIOS marker
	static const uint8_t key[] = "BIT CORPORATION";
	for (size_t i = 0; i < sizeof(key) - 1; i++) {
		for (int bit = 7; bit >= 0; bit--) {
			EMIT(0xA9); EMIT((key[i] >> bit & 1) ? 4 : 0);
			EMIT(0x8D); EMIT(0x00); EMIT(0x60);
		}
		EMIT(0xA9); EMIT(0); EMIT(0x8D); EMIT(0x00); EMIT(0x60);
	}
	for (unsigned i = 0; i < 8; i++) { EMIT(0xAD); EMIT(0x00); EMIT(0x60); }
	EMIT(0x4C); EMIT(0x20); EMIT(0x60); // cartridge entry
#undef EMIT
	firmware[0xFFC] = 0x00;
	firmware[0xFFD] = 0xE0;
	writeFirmwareFile(name, firmware);
}

#ifdef _WIN32
static void* coreOpen(const char* path) {
	return (void*) LoadLibraryA(path);
}
static void* coreSymbol(void* core, const char* name) {
	return (void*) GetProcAddress((HMODULE) core, name);
}
static void coreClose(void* core) {
	FreeLibrary((HMODULE) core);
}
#else
static void* coreOpen(const char* path) {
	return dlopen(path, RTLD_NOW);
}
static void* coreSymbol(void* core, const char* name) {
	return dlsym(core, name);
}
static void coreClose(void* core) {
	dlclose(core);
}
#endif

#define LOAD_SYMBOL(name) do { *(void**) (&p_##name) = coreSymbol(core, #name); assert(p_##name); } while (0)

int main(int argc, char** argv) {
#ifdef _WIN32
	char tempDirectory[PATH_MAX];
	DWORD tempLength = GetTempPathA(sizeof(tempDirectory), tempDirectory);
	assert(tempLength > 0 && tempLength < sizeof(tempDirectory));
	unsigned suffix = GetTickCount();
	do {
		snprintf(systemDirectory, sizeof(systemDirectory),
			"%ssuperwhizkid-coretest-%u", tempDirectory, suffix++);
	} while (CreateDirectoryA(systemDirectory, NULL) == FALSE);
	assert(argc == 2);
#else
	snprintf(systemDirectory, sizeof(systemDirectory),
		"/tmp/superwhizkid-coretest-XXXXXX");
	assert(argc == 2 && mkdtemp(systemDirectory));
#endif
	reportVideoHash = getenv("GAMATECORETEST_VIDEO_HASH") != NULL;
	writeTestFirmware("gamate_bios_umc.bin", 0x55);
	writeTestFirmware("gamate_bios_bit.bin", 0xAA);
	writeTestFirmware("gamate_bios_swk.bin", 0xCC);
	void* core = coreOpen(argv[1]);
	assert(core);

	typeof(&retro_set_environment) p_retro_set_environment;
	typeof(&retro_set_video_refresh) p_retro_set_video_refresh;
	typeof(&retro_set_audio_sample) p_retro_set_audio_sample;
	typeof(&retro_set_audio_sample_batch) p_retro_set_audio_sample_batch;
	typeof(&retro_set_input_poll) p_retro_set_input_poll;
	typeof(&retro_set_input_state) p_retro_set_input_state;
	typeof(&retro_init) p_retro_init;
	typeof(&retro_deinit) p_retro_deinit;
	typeof(&retro_load_game) p_retro_load_game;
	typeof(&retro_unload_game) p_retro_unload_game;
	typeof(&retro_run) p_retro_run;
	typeof(&retro_reset) p_retro_reset;
	typeof(&retro_serialize_size) p_retro_serialize_size;
	typeof(&retro_serialize) p_retro_serialize;
	typeof(&retro_unserialize) p_retro_unserialize;
	typeof(&retro_get_memory_data) p_retro_get_memory_data;
	LOAD_SYMBOL(retro_set_environment);
	LOAD_SYMBOL(retro_set_video_refresh);
	LOAD_SYMBOL(retro_set_audio_sample);
	LOAD_SYMBOL(retro_set_audio_sample_batch);
	LOAD_SYMBOL(retro_set_input_poll);
	LOAD_SYMBOL(retro_set_input_state);
	LOAD_SYMBOL(retro_init);
	LOAD_SYMBOL(retro_deinit);
	LOAD_SYMBOL(retro_load_game);
	LOAD_SYMBOL(retro_unload_game);
	LOAD_SYMBOL(retro_run);
	LOAD_SYMBOL(retro_reset);
	LOAD_SYMBOL(retro_serialize_size);
	LOAD_SYMBOL(retro_serialize);
	LOAD_SYMBOL(retro_unserialize);
	LOAD_SYMBOL(retro_get_memory_data);

	p_retro_set_environment(environment);
	assert(modernOptions);
	coreOptionsVersion = 1;
	modernOptions = false;
	p_retro_set_environment(environment);
	assert(modernOptions);
	supportModernOptions = false;
	p_retro_set_environment(environment);
	assert(legacyOptions);
	supportModernOptions = true;
	coreOptionsVersion = 2;
	p_retro_set_environment(environment);
	p_retro_set_video_refresh(video);
	p_retro_set_audio_sample(audioSample);
	p_retro_set_audio_sample_batch(audioBatch);
	p_retro_set_input_poll(inputPoll);
	p_retro_set_input_state(inputState);
	p_retro_init();
	assert(netpacketRegistered && dualModeReads == 1 && controllerPortCount == 1);
	size_t stateSizeBeforeLoad = p_retro_serialize_size();
	assert(stateSizeBeforeLoad > 0);

	uint8_t rom[0x8000] = { 0 };
	struct retro_game_info game = { "test-cartridge.gam", rom, sizeof(rom), NULL };
	assert(p_retro_load_game(&game));
	assert(p_retro_serialize_size() == stateSizeBeforeLoad);
	p_retro_unload_game();
	size_t archiveSize = 0;
	uint8_t* archive = makeStoredRomZip("synthetic-cartridge.bin", rom, sizeof(rom),
		&archiveSize);
	struct retro_game_info archiveGame = { "test-cartridge.zip", archive, archiveSize, NULL };
	assert(p_retro_load_game(&archiveGame));
	p_retro_unload_game();
	free(archive);
	assert(p_retro_load_game(&game));
	// This synthetic 32 KiB image is zero-filled except for a four-byte CRC patch. Its CRC selects
	// Bomb Blaster (alt)'s documented profile without including commercial cartridge data.
	static const uint8_t bombBlasterAltCrcPatch[4] = { 0x23, 0xDD, 0x5A, 0x94 };
	p_retro_unload_game();
	memcpy(rom + sizeof(rom) - sizeof(bombBlasterAltCrcPatch), bombBlasterAltCrcPatch,
		sizeof(bombBlasterAltCrcPatch));
	assert(testCrc32(rom, sizeof(rom)) == 0x81FFB896);
	assert(p_retro_load_game(&game));
	activeButton = ~0u;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB); // explicit Original remains unchanged
	paletteOption = "auto";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x92E3); // Auto selects the CRC-matched shade 1
	flickerOption = "auto";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	uint8_t* autoFlickerRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(autoFlickerRam);
	autoFlickerRam[4] = 0;
	for (unsigned frame = 0; frame < 3; frame++) {
		p_retro_run();
		assert(firstVideoPixel == 0x92E3);
	}
	p_retro_run();
	assert(firstVideoPixel == 0xCE79); // Bomb Blaster (alt)'s profile holds lightening for 3 frames
	p_retro_unload_game();
	memset(rom + sizeof(rom) - sizeof(bombBlasterAltCrcPatch), 0,
		sizeof(bombBlasterAltCrcPatch));
	assert(testCrc32(rom, sizeof(rom)) == 0x011FFCA6);
	paletteOption = "auto";
	flickerOption = "auto";
	assert(p_retro_load_game(&game));
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB); // an unknown CRC falls back to Original
	p_retro_reset();
	p_retro_run();
	uint8_t* fallbackFlickerRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(fallbackFlickerRam);
	fallbackFlickerRam[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0xCE93); // unknown CRCs use the documented one-frame fallback
	p_retro_unload_game();
	static const uint8_t undefinedPaletteCrcPatch[4] = { 0x87, 0x3C, 0xDE, 0xF2 };
	memcpy(rom + sizeof(rom) - sizeof(undefinedPaletteCrcPatch), undefinedPaletteCrcPatch,
		sizeof(undefinedPaletteCrcPatch));
	assert(testCrc32(rom, sizeof(rom)) == 0x10E81571); // known 4-in-1 CRC has no defined palette
	assert(p_retro_load_game(&game));
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_reset();
	p_retro_run();
	uint8_t* undefinedFlickerRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(undefinedFlickerRam);
	undefinedFlickerRam[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0xCE93); // known CRCs without a profile also use one frame
	p_retro_unload_game();
	memset(rom + sizeof(rom) - sizeof(undefinedPaletteCrcPatch), 0,
		sizeof(undefinedPaletteCrcPatch));
	paletteOption = "original";
	flickerOption = "off";
	memcpy(rom + sizeof(rom) - sizeof(bombBlasterAltCrcPatch), bombBlasterAltCrcPatch,
		sizeof(bombBlasterAltCrcPatch));
	assert(p_retro_load_game(&game));
	uint8_t* ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram);
	ram[0x0A] = 0;
	ram[0x0B] = 10;
	ram[0x0C] = 0;
	ram[0x0D] = 0x5A;
	activeButton = RETRO_DEVICE_ID_JOYPAD_R2;
	p_retro_run();
	assert(fastForwardEnabled);
	// Netpacket transports each locally clocked UART bit reliably and accepts only one peer.
	netpacket.start(0, netpacketSend, NULL);
	assert(netpacket.connected(7));
	assert(!netpacket.connected(8));
	p_retro_run();
	assert(!fastForwardEnabled); // accelerated execution is disabled while link transport is active
	ram[5] = 1;
	ram[6] = 0xA5;
	p_retro_run();
	assert(sentPacketSize == 53 && sentPacket[0] == 'G' && sentPacket[1] == 'L' &&
		sentPacket[2] == 1 && sentPacket[3] == 8 && sentPacket[4] == 0);
	uint8_t sentByte = 0;
	for (unsigned bit = 0; bit < 8; bit++) sentByte = (uint8_t) (sentByte << 1 | sentPacket[17 + bit * 5]);
	assert(sentByte == 0xA5);
	assert((sentPacketFlags & (RETRO_NETPACKET_RELIABLE | RETRO_NETPACKET_FLUSH_HINT)) ==
		(RETRO_NETPACKET_RELIABLE | RETRO_NETPACKET_FLUSH_HINT));
	assert(sentPacketClient == 7 && ram[5] == 0);
	ram[8] = 0;
	uint8_t receivedPacket[53] = { 'G', 'L', 1, 8, 0 };
	for (unsigned bit = 0; bit < 8; bit++) {
		receivedPacket[13 + bit * 5] = (uint8_t) (bit * 2); // sender-clock delta
		receivedPacket[17 + bit * 5] = (0x3C >> (7 - bit)) & 1;
	}
	netpacket.receive(receivedPacket, sizeof(receivedPacket), 7);
	p_retro_run();
	assert(ram[7] == 0x3C && ram[8] == 1); // eight bits requested NMI and exposed the UART byte
	uint8_t twoBytePacket[93] = { 'G', 'L', 1, 16, 0 };
	uint64_t secondBase = 73000;
	for (unsigned byte = 0; byte < 8; byte++) twoBytePacket[5 + byte] = secondBase >> (byte * 8);
	for (unsigned bit = 0; bit < 16; bit++) {
		unsigned delta = bit < 8 ? bit * 4 : 200 + (bit - 8) * 4;
		twoBytePacket[13 + bit * 5] = (uint8_t) delta;
		twoBytePacket[14 + bit * 5] = (uint8_t) (delta >> 8);
		uint8_t value = bit < 8 ? 0xA5 : 0x5A;
		twoBytePacket[17 + bit * 5] = (value >> (7 - (bit & 7))) & 1;
	}
	netpacket.receive(twoBytePacket, sizeof(twoBytePacket), 7);
	p_retro_run();
	assert(ram[7] == 0x5A && ram[8] == 3); // both NMI edges survived packet delivery
	netpacket.disconnected(7);
	assert(netpacket.connected(8));
	netpacket.disconnected(8);
	netpacket.stop();
	ram[2] = 1;
	// All defaults: UMC BIOS, original palette, raw LCD output, no tap latch, no intro skip.
	activeButton = ~0u;
	p_retro_run();
	assert(ram[3] == 0x55 && firstVideoPixel == 0x8CEB);
	assert(lastVideoWidth == 160 && lastVideoHeight == 150 && geometryUpdates == 0);
	fullFramebufferOption = "on";
	optionUpdate = true;
	p_retro_run();
	assert(lastVideoWidth == 256 && lastVideoHeight == 256 && fullFramebufferOutline);
	assert(firstVideoPixel == 0xCE93 && fullFramebufferPixel == 0x8CEB);
	assert(geometryUpdates == 1 && lastGeometry.base_width == 256 &&
		lastGeometry.base_height == 256 && lastGeometry.max_width == 320 &&
		lastGeometry.max_height == 256 && lastGeometry.aspect_ratio == 1.0f);
	// The ordinary viewport wraps independently across the 256-pixel X axis and 200-row
	// scrolling region.
	ram[0x0A] = 250;
	ram[0x0B] = 190;
	p_retro_run();
	assert(capturedVideo[189 * 256 + 250] == 0xF800);
	assert(capturedVideo[190 * 256 + 249] == 0xF800);
	assert(capturedVideo[190 * 256 + 154] == 0xF800);
	assert(capturedVideo[140 * 256 + 250] == 0xF800);
	// LCD window mode replaces the first 16 lines with the fixed $D0-$DF region and leaves the
	// remaining scrolled region boxed separately.
	ram[0x0C] = 0x20;
	p_retro_run();
	assert(capturedVideo[207 * 256] == 0xFFE0);
	assert(capturedVideo[208 * 256 + 255] == 0xFFE0);
	assert(capturedVideo[208 * 256 + 160] == 0xFFE0);
	assert(capturedVideo[224 * 256] == 0xFFE0);
	assert(capturedVideo[5 * 256 + 250] == 0xF800);
	// The high-scroll fixed-line mode exposes a wrapping strip at $F8-$FF and a separate main
	// region beginning at row zero.
	ram[0x0C] = 0;
	ram[0x0B] = 0xF2;
	p_retro_run();
	assert(capturedVideo[249 * 256] == 0xFFE0);
	assert(capturedVideo[250 * 256 + 255] == 0xFFE0);
	assert(capturedVideo[250 * 256 + 160] == 0xFFE0);
	assert(capturedVideo[0] == 0xFFE0);
	assert(capturedVideo[255 * 256 + 250] == 0xF800);
	assert(capturedVideo[144 * 256 + 250] == 0xF800);
	ram[0x0A] = 0;
	ram[0x0B] = 10;
	ram[0x0D] = 0;
	fullFramebufferOption = "invalid";
	optionUpdate = true;
	p_retro_run();
	assert(lastVideoWidth == 160 && lastVideoHeight == 150 && geometryUpdates == 2);
	assert(lastGeometry.base_width == 160 && lastGeometry.base_height == 150 &&
		lastGeometry.max_width == 320 && lastGeometry.max_height == 256);
	fullFramebufferOption = "off";
	static const unsigned ids[8] = {
		RETRO_DEVICE_ID_JOYPAD_UP, RETRO_DEVICE_ID_JOYPAD_DOWN,
		RETRO_DEVICE_ID_JOYPAD_LEFT, RETRO_DEVICE_ID_JOYPAD_RIGHT,
		RETRO_DEVICE_ID_JOYPAD_A, RETRO_DEVICE_ID_JOYPAD_B,
		RETRO_DEVICE_ID_JOYPAD_START, RETRO_DEVICE_ID_JOYPAD_SELECT
	};
	unsigned pollsBeforeButtons = polls, videoBeforeButtons = videoFrames, audioBeforeButtons = audioBatches;
	for (unsigned bit = 0; bit < 8; bit++) {
		activeButton = ids[bit];
		p_retro_run();
		assert(ram[0] == (uint8_t) ~(1u << bit));
	}
	assert(polls == pollsBeforeButtons + 8 && videoFrames == videoBeforeButtons + 8 &&
		audioBatches == audioBeforeButtons + 8 && videoVaries && audioActive && audioChannelsDiffer);
	activeButton = ~0u;
	static const int16_t analogDirections[][2] = {
		{ 0, -32767 }, { 0, 32767 }, { -32767, 0 }, { 32767, 0 }
	};
	for (unsigned bit = 0; bit < 4; bit++) {
		activeAnalogX = analogDirections[bit][0];
		activeAnalogY = analogDirections[bit][1];
		p_retro_run();
		assert(ram[0] == (uint8_t) ~(1u << bit));
	}
	activeAnalogX = activeAnalogY = 0;
	activeAnalogX = 0x3000;
	p_retro_run();
	assert(ram[0] == 0xFF); // ordinary stick drift remains inside the dead zone
	activeAnalogX = 0;
	unsigned fastForwardCalls = fastForwardOverrideCalls;
	activeButton = RETRO_DEVICE_ID_JOYPAD_R2;
	p_retro_run();
	assert(fastForwardEnabled && fastForwardOverride.ratio == -1.0f &&
		fastForwardOverride.notification && !fastForwardOverride.inhibit_toggle);
	assert(ram[0] == 0xFF && fastForwardOverrideCalls == fastForwardCalls + 1);
	p_retro_run();
	assert(fastForwardOverrideCalls == fastForwardCalls + 1);
	activeButton = ~0u;
	p_retro_run();
	assert(!fastForwardEnabled && !fastForwardOverride.notification);
	supportFastForwardOverride = false;
	activeButton = RETRO_DEVICE_ID_JOYPAD_R2;
	p_retro_run();
	assert(!fastForwardEnabled);
	activeButton = ~0u;
	p_retro_run();
	assert(!fastForwardEnabled);
	supportFastForwardOverride = true;

	// Mono is a presentation-layer 1:1 downmix and takes effect without reloading content.
	audioOutputOption = "mono";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastAudioChannelsEqual);
	int16_t monoAudio[sizeof(lastAudio) / sizeof(lastAudio[0])];
	size_t monoFrames = lastAudioFrames;
	assert(monoFrames > 0);
	memcpy(monoAudio, lastAudio, monoFrames * 2 * sizeof(*monoAudio));
	audioOutputOption = "speaker";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastAudioChannelsEqual && lastAudioFrames == monoFrames);
	bool speakerFiltered = false;
	for (size_t i = 0; i < monoFrames * 2; i++) speakerFiltered |= lastAudio[i] != monoAudio[i];
	assert(speakerFiltered);
	audioOutputOption = "stereo";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(!lastAudioChannelsEqual);
	assert(optionsDisplayCallback.callback && customOptionsHidden == 15 && customOptionsShown == 0);
	countDualModeReads = false;
	optionsDisplayCallback.callback();
	assert(dualOptionsHidden == 2 && dualOptionsShown == 0);
	dualModeOption = "on";
	assert(optionsDisplayCallback.callback());
	assert(dualOptionsShown == 2);
	dualModeOption = "off";
	assert(optionsDisplayCallback.callback());
	assert(dualOptionsHidden == 4);
	countDualModeReads = true;
	paletteOption = "custom";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0xAD55 && customOptionsShown == 15);
	customColorOptions[1][0] = "31";
	customColorOptions[1][1] = "0";
	customColorOptions[1][2] = "0";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0xF800);
	customColorOptions[4][2] = "31";
	contrastOption = "16";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x001F);
	customColorOptions[1][0] = "99";
	contrastOption = "8";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0xA800); // invalid red falls back to the greyscale default of 21
	customColorOptions[1][0] = "21";
	customColorOptions[1][1] = "42";
	customColorOptions[1][2] = "21";
	customColorOptions[4][2] = "0";
	paletteOption = "accurate";
	sawAccurateBackground = false;
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x6348 && sawAccurateBackground && customOptionsHidden == 30);
	paletteOption = "greyscale";
	optionUpdate = true;
	p_retro_run();
	assert(sawPaletteLight && frameIsGreyscale);
	assert(firstVideoPixel == 0xAD55);
	paletteOption = "yellow_rgb";
	optionUpdate = true;
	ram[4] = 0x80;
	ram[9] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0xEBF1);
	ram[4] = 0;
	ram[9] = 0x80;
	p_retro_run();
	assert(firstVideoPixel == 0x2B47);
	ram[4] = 0x80;
	ram[9] = 0x80;
	p_retro_run();
	assert(firstVideoPixel == 0x5C19);
	ram[4] = 0;
	ram[9] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0xD654);
	ram[4] = 0x80;
	ram[9] = 0;
	contrastOption = "15";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x28A3);
	contrastOption = "16";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x0000);
	contrastOption = "8";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0xEBF1);
	paletteOption = "invalid";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB); // invalid palette falls back to Original

	// Contrast level 8 preserves the selected palette exactly. Level 1 is the minimum, and level 16
	// collapses all three ink shades to a palette-specific dark endpoint while leaving the background
	// unchanged.
	contrastOption = "1";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel != 0xCE93 &&
		colorDistance(firstVideoPixel, 0xCE93) < colorDistance(0x8CEB, 0xCE93));
	activeButton = RETRO_DEVICE_ID_JOYPAD_L3;
	p_retro_run();
	assert(!strcmp(contrastOption, "1"));
	activeButton = ~0u;
	p_retro_run();
	contrastOption = "0"; // removed legacy level is invalid and falls back to the default
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	unsigned defaultContrastDistance = colorDistance(firstVideoPixel, 0xCE93);
	contrastOption = "16";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x0040); // Original retains its green-black ink character
	ram[4] = 0;
	ram[9] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x0040);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x0040);
	paletteOption = "accurate";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x0848); // Gamate LCD converges on blue-black
	paletteOption = "greyscale";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x0000 && frameIsGreyscale); // neutral through absolute black
	paletteOption = "original";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x0040);
	activeButton = RETRO_DEVICE_ID_JOYPAD_R3;
	p_retro_run();
	assert(!strcmp(contrastOption, "16") && firstVideoPixel == 0x0040);
	activeButton = ~0u;
	p_retro_run();
	ram[4] = 0;
	ram[9] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0xCE93); // the background color never changes
	ram[4] = 0xFF;
	contrastOption = "8";
	optionUpdate = true;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	activeButton = RETRO_DEVICE_ID_JOYPAD_L3;
	p_retro_run();
	assert(!strcmp(contrastOption, "7") &&
		colorDistance(firstVideoPixel, 0xCE93) < defaultContrastDistance);
	activeButton = ~0u;
	p_retro_run();
	activeButton = RETRO_DEVICE_ID_JOYPAD_R3;
	p_retro_run();
	assert(!strcmp(contrastOption, "8") && firstVideoPixel == 0x8CEB);
	activeButton = ~0u;

	// With the latch disabled, a press entirely between controller reads is intentionally missed.
	ram[2] = 0;
	activeButton = ~0u;
	p_retro_run();
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	activeButton = ~0u;
	p_retro_run();
	ram[2] = 1;
	p_retro_run();
	assert(ram[0] == 0xFF);

	// Every persistence level must retain progressively more of the previous driven shade.
	paletteOption = "original";
	unsigned previousDistance = 0, previousDarkDistance = 0, firstFilteredDarkDistance = 0;
	static const char* ghostLevels[] = { "off", "1", "2", "3", "4", "5" };
	for (unsigned i = 0; i < sizeof(ghostLevels) / sizeof(*ghostLevels); i++) {
		ghostingOption = ghostLevels[i];
		optionUpdate = true;
		p_retro_reset();
		activeButton = ~0u;
		p_retro_run();
		ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
		ram[4] = 0;
		p_retro_run();
		unsigned distance = colorDistance(firstVideoPixel, 0xCE93);
		if (i == 0) assert(distance == 0);
		else assert(distance > previousDistance);
		previousDistance = distance;
		for (unsigned frame = 0; frame < 32; frame++) p_retro_run();
		assert(firstVideoPixel == 0xCE93); // fading reaches the new endpoint

		ram[4] = 0xFF;
		p_retro_run();
		unsigned darkDistance = colorDistance(firstVideoPixel, 0x8CEB);
		if (i <= 1) assert(darkDistance == 0);
		else assert(darkDistance >= previousDarkDistance);
		if (i == 2) firstFilteredDarkDistance = darkDistance;
		previousDarkDistance = darkDistance;
		for (unsigned frame = 0; frame < 32; frame++) p_retro_run();
		assert(firstVideoPixel == 0x8CEB); // darkening also reaches its endpoint
	}
	assert(previousDarkDistance > firstFilteredDarkDistance); // quantized output remains level-ordered

	// Palette interpolation remains valid while persistence is active.
	paletteOption = "greyscale";
	ghostingOption = "5";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel != 0xFFFF && firstVideoPixel != 0xAD55);

	void* state = malloc(stateSizeBeforeLoad);
	assert(state);
	assert(p_retro_serialize(state, stateSizeBeforeLoad));
	assert(!p_retro_unserialize(state, stateSizeBeforeLoad - 1));
	assert(!p_retro_unserialize(state, stateSizeBeforeLoad + 1));
	p_retro_run();
	assert(firstVideoPixel != 0xFFFF); // failed load did not force the LCD response to snap

	paletteOption = "original";
	ghostingOption = "off";
	optionUpdate = true;
	p_retro_reset();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);

	// The one-frame filter accepts sustained lightening on its second frame and still applies a
	// darker change immediately.
	flickerOption = "1";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0xCE93);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);

	// The two-frame filter also rejects a two-frame light flash, accepting the change only on its
	// third consecutive frame. This covers the longest transient cursor erasure in the Brick
	// Blaster trace without changing the immediate-darkening rule.
	flickerOption = "2";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	p_retro_run();
	assert(firstVideoPixel == 0xCE93);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);

	// The three-frame setting accepts a sustained lightening only on its fourth frame.
	flickerOption = "3";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	ram[4] = 0;
	for (unsigned frame = 0; frame < 3; frame++) {
		p_retro_run();
		assert(firstVideoPixel == 0x8CEB);
	}
	p_retro_run();
	assert(firstVideoPixel == 0xCE93);
	ram[4] = 0xFF;
	p_retro_run();
	assert(firstVideoPixel == 0x8CEB);
	flickerOption = "off";
	optionUpdate = true;
	ram[4] = 0;
	p_retro_run();
	assert(firstVideoPixel == 0xCE93);

	// The convenience latch belongs to the libretro adapter: loading machine state neither restores
	// a latch saved earlier nor clears a press accumulated after the save.
	tapLatchOption = "on";
	optionUpdate = true;
	ram[2] = 0;
	activeButton = ~0u;
	p_retro_run(); // let the test firmware settle into its no-controller-read loop
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	assert(p_retro_serialize(state, stateSizeBeforeLoad));
	activeButton = ~0u;
	ram[2] = 1;
	p_retro_run();
	assert(ram[0] == 0xBF);
	assert(p_retro_unserialize(state, stateSizeBeforeLoad));
	ram[2] = 1;
	p_retro_run();
	assert(ram[0] == 0xFF); // loading did not restore the saved frontend latch

	ram[2] = 0;
	assert(p_retro_serialize(state, stateSizeBeforeLoad));
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	assert(p_retro_unserialize(state, stateSizeBeforeLoad));
	activeButton = ~0u;
	ram[2] = 1;
	p_retro_run();
	assert(ram[0] == 0xBF); // loading did not clear the newer frontend latch

	tapLatchOption = "off";
	optionUpdate = true;
	assert(p_retro_serialize(state, stateSizeBeforeLoad));
	uint8_t savedCounter = ram[1];
	activeButton = RETRO_DEVICE_ID_JOYPAD_A;
	p_retro_run();
	assert(ram[1] != savedCounter);
	assert(p_retro_unserialize(state, stateSizeBeforeLoad) && ram[1] == savedCounter);
	free(state);

	p_retro_reset();
	assert(ram[0] == 0xFF && ram[1] == 0xFF);
	p_retro_run();
	assert(ram[0] == 0xEF);
	activeButton = RETRO_DEVICE_ID_JOYPAD_R2;
	p_retro_run();
	assert(fastForwardEnabled);
	p_retro_unload_game();
	assert(!fastForwardEnabled);

	// BIOS preference selects UMC/Bit files and falls back to the other valid authentic BIOS.
	biosOption = "bit";
	rom[0] = 0xA5;
	assert(p_retro_load_game(&game));
	activeButton = ~0u;
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xAA);
	biosOption = "umc";
	optionUpdate = true;
	ram[3] = 0;
	p_retro_reset();
	p_retro_run();
	assert(ram[3] == 0xAA); // reset retains the BIOS selected when content was loaded
	p_retro_unload_game();
	assert(p_retro_load_game(&game));
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0x55); // content reload applies the changed preference
	p_retro_unload_game();
	biosOption = "bit";
	char bitFirmwarePath[sizeof(systemDirectory) + 24];
	snprintf(bitFirmwarePath, sizeof(bitFirmwarePath), "%s/gamate_bios_bit.bin", systemDirectory);
	assert(removeFile(bitFirmwarePath) == 0);
	assert(p_retro_load_game(&game));
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0x55);
	p_retro_unload_game();
	writeTestFirmware("gamate_bios_bit.bin", 0xAA);

	biosOption = "swk";
	unsigned messagesBeforeSwk = messageCount;
	assert(p_retro_load_game(&game));
	assert(messageCount == messagesBeforeSwk + 1 && strstr(lastMessage, "embedded SWK"));
	assert(!strstr(lastMessage, "experimental"));
	/* A valid external SWK test image is present, but the core must ignore it. */
	biosOption = "bit";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	p_retro_unload_game();
	assert(p_retro_load_game(&game));
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xAA);
	p_retro_unload_game();

	char swkFirmwarePath[sizeof(systemDirectory) + 24];
	char umcFirmwarePath[sizeof(systemDirectory) + 24];
	snprintf(swkFirmwarePath, sizeof(swkFirmwarePath), "%s/gamate_bios_swk.bin", systemDirectory);
	snprintf(umcFirmwarePath, sizeof(umcFirmwarePath), "%s/gamate_bios_umc.bin", systemDirectory);
	biosOption = "swk";
	unsigned messagesBeforeEmbedded = messageCount;
	assert(p_retro_load_game(&game));
	assert(messageCount == messagesBeforeEmbedded + 1 && strstr(lastMessage, "embedded SWK"));
	p_retro_unload_game();
	assert(removeFile(umcFirmwarePath) == 0);
	messagesBeforeEmbedded = messageCount;
	assert(p_retro_load_game(&game));
	assert(messageCount == messagesBeforeEmbedded + 1 && strstr(lastMessage, "embedded SWK"));
	p_retro_unload_game();

	biosOption = "umc";
	assert(p_retro_load_game(&game));
	p_retro_run();
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xAA);
	p_retro_unload_game();
	assert(removeFile(bitFirmwarePath) == 0);
	const char* fallbackPreferences[] = { "umc", "bit", "swk", "invalid" };
	for (unsigned i = 0; i < sizeof(fallbackPreferences) / sizeof(*fallbackPreferences); i++) {
		biosOption = fallbackPreferences[i];
		messagesBeforeSwk = messageCount;
		assert(p_retro_load_game(&game));
		assert(messageCount == messagesBeforeSwk + 1 && strstr(lastMessage, "embedded SWK"));
		p_retro_unload_game();
	}
	assert(removeFile(swkFirmwarePath) == 0);
	biosOption = "umc";
	messagesBeforeEmbedded = messageCount;
	assert(p_retro_load_game(&game));
	assert(messageCount == messagesBeforeEmbedded + 1 && strstr(lastMessage, "embedded SWK"));
	p_retro_unload_game();
	writeTestFirmware("gamate_bios_umc.bin", 0x55);
	writeTestFirmware("gamate_bios_bit.bin", 0xAA);

	// Invalid option values use documented defaults rather than enabling features accidentally.
	biosOption = "invalid";
	paletteOption = "invalid";
	contrastOption = "invalid";
	audioOutputOption = "invalid";
	tapLatchOption = "invalid";
	ghostingOption = "invalid";
	flickerOption = "invalid";
	skipIntroOption = "invalid";
	assert(p_retro_load_game(&game));
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xFF); // invalid skip value falls back to off
	p_retro_run();
	assert(ram && ram[3] == 0x55 && firstVideoPixel == 0x8CEB && !lastAudioChannelsEqual);
	ram[2] = 0;
	activeButton = ~0u;
	p_retro_run();
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	activeButton = ~0u;
	p_retro_run();
	ram[2] = 1;
	p_retro_run();
	assert(ram[0] == 0xFF); // invalid tap-latch value falls back to off
	p_retro_unload_game();

	// A purpose-written BIOS performs the protection handshake and jumps to the authentic cartridge
	// entry, allowing intro skip to be checked synchronously on both load and reset.
	writeIntroFirmware("gamate_bios_umc.bin", 0x55);
	writeIntroFirmware("gamate_bios_bit.bin", 0xAA);
	skipIntroOption = "on";
	const char* introPreferences[] = { "umc", "bit" };
	const uint8_t introMarkers[] = { 0x55, 0xAA };
	for (unsigned i = 0; i < sizeof(introPreferences) / sizeof(*introPreferences); i++) {
		biosOption = introPreferences[i];
		assert(p_retro_load_game(&game));
		ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
		assert(ram && ram[3] == introMarkers[i]);
		ram[3] = 0;
		p_retro_reset();
		assert(ram[3] == introMarkers[i]);
		p_retro_unload_game();
	}

	// A BIOS that never reaches cartridge entry hits the master-clock deadline. Load/reset both
	// report the failure and return to a clean ordinary reset state instead of continuing mid-BIOS.
	writeTestFirmware("gamate_bios_umc.bin", 0x55);
	writeTestFirmware("gamate_bios_bit.bin", 0xAA);
	biosOption = "umc";
	unsigned messagesBeforeTimeout = messageCount;
	assert(p_retro_load_game(&game));
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xFF && messageCount == messagesBeforeTimeout + 1);
	assert(strstr(lastMessage, "timed out") && strstr(lastMessage, "normal boot"));
	ram[3] = 0;
	p_retro_reset();
	assert(ram[3] == 0xFF && messageCount == messagesBeforeTimeout + 2);
	p_retro_unload_game();

	skipIntroOption = "off";
	biosOption = "umc";
	assert(p_retro_load_game(&game));
	ram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(ram && ram[3] == 0xFF); // ordinary boot remains at reset until the frontend runs it
	p_retro_unload_game();
	p_retro_deinit();

	/* The combined core reads dual mode only at initialization; live changes and reset
	 * take effect after the next core restart. */
	dualModeOption = "invalid";
	netpacketRegistered = false;
	p_retro_init();
	assert(dualModeReads == 2 && controllerPortCount == 1 && netpacketRegistered);
	size_t soloStateSize = p_retro_serialize_size();
	assert(soloStateSize == stateSizeBeforeLoad);
	dualModeOption = "on";
	optionUpdate = true;
	assert(p_retro_load_game(&game));
	p_retro_run();
	assert(dualModeReads == 2 && p_retro_serialize_size() == soloStateSize);
	p_retro_reset();
	assert(p_retro_serialize_size() == soloStateSize);
	p_retro_unload_game();
	p_retro_deinit();

	dualModeOption = "on";
	netpacketRegistered = false;
	p_retro_init();
	assert(dualModeReads == 3 && controllerPortCount == 2 && !netpacketRegistered);
	assert(p_retro_load_game(&game));
	size_t dualStateSize = p_retro_serialize_size();
	assert(dualStateSize == soloStateSize * 2);
	uint16_t expectedScreens[2][160 * 150];
	activeButton = secondActiveButton = ~0u;
	p_retro_reset();
	contrastOption = "8";
	dualScreenOption = "side_by_side";
	optionUpdate = true;
	p_retro_run();
	assert(lastVideoWidth == 320 && lastVideoHeight == 150 && geometryUpdates == 3);
	assert(lastGeometry.base_width == 320 && lastGeometry.base_height == 150 &&
		lastGeometry.max_width == 320 && lastGeometry.max_height == 256 &&
		lastGeometry.aspect_ratio == (float) 320 / 150);
	for (unsigned y = 0; y < 150; y++) {
		memcpy(expectedScreens[0] + y * 160, capturedVideo + y * 320, 160 * sizeof(uint16_t));
		memcpy(expectedScreens[1] + y * 160, capturedVideo + y * 320 + 160,
			160 * sizeof(uint16_t));
	}
	dualScreenOption = "2P";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastVideoWidth == 160 && lastVideoHeight == 150 && geometryUpdates == 4);
	assert(!memcmp(capturedVideo, expectedScreens[1], sizeof(expectedScreens[1])));
	dualScreenOption = "1P";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastVideoWidth == 160 && lastVideoHeight == 150 && geometryUpdates == 5);
	assert(!memcmp(capturedVideo, expectedScreens[0], sizeof(expectedScreens[0])));
	dualScreenOption = "head_to_head";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastVideoWidth == 300 && lastVideoHeight == 160 && geometryUpdates == 6);
	assert(lastGeometry.base_width == 300 && lastGeometry.base_height == 160 &&
		lastGeometry.max_width == 320 && lastGeometry.max_height == 256 &&
		lastGeometry.aspect_ratio == (float) 300 / 160);
	for (unsigned y = 0; y < 150; y++) {
		for (unsigned x = 0; x < 160; x++) {
			assert(capturedVideo[x * 300 + 149 - y] == expectedScreens[0][y * 160 + x]);
			assert(capturedVideo[(159 - x) * 300 + 150 + y] ==
				expectedScreens[1][y * 160 + x]);
		}
	}
	dualScreenOption = "side_by_side";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastVideoWidth == 320 && lastVideoHeight == 150 && geometryUpdates == 7);
	assert(sideBySideInputDescriptors);
	uint8_t* primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	assert(primaryRam);
	activeButton = secondActiveButton = ~0u;
	extraActiveButton[0] = extraActiveButton[1] = ~0u;
	activeAnalogX = activeAnalogY = activeRightAnalogX = activeRightAnalogY = 0;
	activeButton = RETRO_DEVICE_ID_JOYPAD_UP;
	p_retro_run();
	assert(primaryRam[0] == 0xFE); /* player 1 D-pad up */
	activeButton = ~0u;
	activeAnalogY = -32767;
	p_retro_run();
	assert(primaryRam[0] == 0xFE); /* player 1 left stick also moves up */
	activeAnalogY = 0;
	static const unsigned p1ButtonIds[] = {
		RETRO_DEVICE_ID_JOYPAD_L, RETRO_DEVICE_ID_JOYPAD_L2,
		RETRO_DEVICE_ID_JOYPAD_L3, RETRO_DEVICE_ID_JOYPAD_SELECT
	};
	static const uint8_t p1ButtonValues[] = { 0xDF, 0xEF, 0xBF, 0x7F };
	for (unsigned i = 0; i < sizeof(p1ButtonIds) / sizeof(*p1ButtonIds); i++) {
		activeButton = p1ButtonIds[i];
		p_retro_run();
		assert(primaryRam[0] == p1ButtonValues[i]);
	}
	assert(!strcmp(contrastOption, "8")); /* L3 is Start, not a contrast shortcut. */
	activeButton = ~0u;
	primaryRam[2] = 0; /* pause primary synthetic firmware's controller read */
	primaryRam[4] = 0;
	uint8_t* stateBeforePad2 = malloc(dualStateSize);
	uint8_t* stateAfterPad2 = malloc(dualStateSize);
	uint8_t* stateRoundTrip = malloc(dualStateSize);
	assert(stateBeforePad2 && stateAfterPad2 && stateRoundTrip);
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	p_retro_run();
	assert(p_retro_serialize(stateBeforePad2, dualStateSize));
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = RETRO_DEVICE_ID_JOYPAD_X;
	p_retro_run();
	assert(p_retro_serialize(stateAfterPad2, dualStateSize));
	assert(!memcmp(stateBeforePad2, stateAfterPad2, soloStateSize));
	assert(memcmp(stateBeforePad2 + soloStateSize, stateAfterPad2 + soloStateSize,
		soloStateSize)); /* player 2's SNES-top X button reaches its machine */
	static const unsigned p2ButtonIds[] = {
		RETRO_DEVICE_ID_JOYPAD_B, RETRO_DEVICE_ID_JOYPAD_Y, RETRO_DEVICE_ID_JOYPAD_A,
		RETRO_DEVICE_ID_JOYPAD_R, RETRO_DEVICE_ID_JOYPAD_R2,
		RETRO_DEVICE_ID_JOYPAD_R3, RETRO_DEVICE_ID_JOYPAD_START
	};
	for (unsigned i = 0; i < sizeof(p2ButtonIds) / sizeof(*p2ButtonIds); i++) {
		p_retro_reset();
		primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
		primaryRam[2] = 0;
		primaryRam[4] = 0;
		activeButton = p2ButtonIds[i];
		p_retro_run();
		assert(p_retro_serialize(stateRoundTrip, dualStateSize));
		assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
		assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
			soloStateSize));
		if (p2ButtonIds[i] == RETRO_DEVICE_ID_JOYPAD_R2)
			assert(!fastForwardEnabled); /* R2 is P2 A in this view. */
	}
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	assert(p_retro_serialize(stateRoundTrip, dualStateSize));
	assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
	assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
		soloStateSize));
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = ~0u;
	activeRightAnalogY = -32767;
	p_retro_run();
	assert(p_retro_serialize(stateRoundTrip, dualStateSize));
	assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
	assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
		soloStateSize)); /* player 2's right stick also reaches its machine */
	activeRightAnalogY = 0;
	assert(p_retro_unserialize(stateAfterPad2, dualStateSize));
	/* A malformed second half must reject the pair without changing either machine. */
	memcpy(stateRoundTrip, stateAfterPad2, dualStateSize);
	stateAfterPad2[soloStateSize] ^= 0xFF;
	assert(!p_retro_unserialize(stateAfterPad2, dualStateSize));
	assert(p_retro_serialize(stateAfterPad2, dualStateSize));
	assert(!memcmp(stateAfterPad2, stateRoundTrip, dualStateSize));
	assert(!p_retro_unserialize(stateRoundTrip, dualStateSize - 1));
	assert(p_retro_unserialize(stateBeforePad2, dualStateSize));
	compositeControlsOption = "standard";
	optionUpdate = true;
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = secondActiveButton = ~0u;
	p_retro_run();
	assert(p_retro_serialize(stateBeforePad2, dualStateSize));
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = RETRO_DEVICE_ID_JOYPAD_UP;
	p_retro_run();
	assert(p_retro_serialize(stateRoundTrip, dualStateSize));
	assert(memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
	assert(!memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
		soloStateSize)); /* Standard P1 controls stay on port 1. */
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = ~0u;
	secondActiveButton = RETRO_DEVICE_ID_JOYPAD_UP;
	p_retro_run();
	assert(p_retro_serialize(stateRoundTrip, dualStateSize));
	assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
	assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
		soloStateSize)); /* Standard P2 controls use port 2. */
	compositeControlsOption = "invalid";
	optionUpdate = true;
	dualScreenOption = "head_to_head";
	optionUpdate = true;
	p_retro_reset();
	p_retro_run();
	assert(lastVideoWidth == 300 && lastVideoHeight == 160 && geometryUpdates == 8);
	assert(headToHeadInputDescriptors);
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	activeButton = secondActiveButton = ~0u;
	extraActiveButton[0] = extraActiveButton[1] = ~0u;
	activeAnalogX = activeAnalogY = activeRightAnalogX = activeRightAnalogY = 0;
	static const unsigned p1PhysicalDirections[] = {
		RETRO_DEVICE_ID_JOYPAD_UP, RETRO_DEVICE_ID_JOYPAD_RIGHT,
		RETRO_DEVICE_ID_JOYPAD_DOWN, RETRO_DEVICE_ID_JOYPAD_LEFT
	};
	static const uint8_t p1LogicalButtons[] = { 0xFB, 0xFE, 0xF7, 0xFD };
	for (unsigned i = 0; i < sizeof(p1PhysicalDirections) / sizeof(*p1PhysicalDirections); i++) {
		activeButton = p1PhysicalDirections[i];
		p_retro_run();
		assert(primaryRam[0] == p1LogicalButtons[i]);
	}
	activeButton = ~0u;
	static const int16_t p1StickAxes[][2] = {
		{ 0, -32767 }, { 0, 32767 }, { -32767, 0 }, { 32767, 0 }
	};
	static const uint8_t p1StickButtons[] = { 0xEF, 0xEF, 0xDF, 0xDF };
	for (unsigned i = 0; i < sizeof(p1StickAxes) / sizeof(*p1StickAxes); i++) {
		activeAnalogX = p1StickAxes[i][0];
		activeAnalogY = p1StickAxes[i][1];
		p_retro_run();
		assert(primaryRam[0] == p1StickButtons[i]);
	}
	activeAnalogX = activeAnalogY = 0;
	static const unsigned p1HeadButtons[] = {
		RETRO_DEVICE_ID_JOYPAD_L3, RETRO_DEVICE_ID_JOYPAD_SELECT
	};
	static const uint8_t p1HeadValues[] = { 0xBF, 0x7F };
	for (unsigned i = 0; i < sizeof(p1HeadButtons) / sizeof(*p1HeadButtons); i++) {
		activeButton = p1HeadButtons[i];
		p_retro_run();
		assert(primaryRam[0] == p1HeadValues[i]);
	}
	assert(!strcmp(contrastOption, "8")); /* L3 remains Start rather than a contrast shortcut. */
	activeButton = ~0u;
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	p_retro_run();
	assert(p_retro_serialize(stateBeforePad2, dualStateSize));
	static const unsigned p2HeadButtons[] = {
		RETRO_DEVICE_ID_JOYPAD_X, RETRO_DEVICE_ID_JOYPAD_A,
		RETRO_DEVICE_ID_JOYPAD_R3, RETRO_DEVICE_ID_JOYPAD_START
	};
	for (unsigned i = 0; i < sizeof(p2HeadButtons) / sizeof(*p2HeadButtons); i++) {
		p_retro_reset();
		primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
		primaryRam[2] = 0;
		primaryRam[4] = 0;
		activeButton = p2HeadButtons[i];
		p_retro_run();
		assert(p_retro_serialize(stateRoundTrip, dualStateSize));
		assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
		assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
			soloStateSize));
	}
	p_retro_reset();
	primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
	primaryRam[2] = 0;
	primaryRam[4] = 0;
	activeButton = RETRO_DEVICE_ID_JOYPAD_START;
	p_retro_run();
	assert(p_retro_serialize(stateRoundTrip, dualStateSize));
	assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
	assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
		soloStateSize));
	static const int16_t p2StickAxes[][2] = {
		{ -32767, 0 }, { 32767, 0 }, { 0, -32767 }, { 0, 32767 }
	};
	activeButton = ~0u;
	for (unsigned i = 0; i < sizeof(p2StickAxes) / sizeof(*p2StickAxes); i++) {
		p_retro_reset();
		primaryRam = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
		primaryRam[2] = 0;
		primaryRam[4] = 0;
		activeRightAnalogX = p2StickAxes[i][0];
		activeRightAnalogY = p2StickAxes[i][1];
		p_retro_run();
		assert(p_retro_serialize(stateRoundTrip, dualStateSize));
		assert(!memcmp(stateBeforePad2, stateRoundTrip, soloStateSize));
		assert(memcmp(stateBeforePad2 + soloStateSize, stateRoundTrip + soloStateSize,
			soloStateSize));
	}
	activeRightAnalogX = activeRightAnalogY = 0;
	dualModeOption = "off";
	optionUpdate = true;
	p_retro_run();
	assert(dualModeReads == 3 && p_retro_serialize_size() == dualStateSize);
	free(stateBeforePad2);
	free(stateAfterPad2);
	free(stateRoundTrip);
	p_retro_unload_game();
	p_retro_deinit();

	dualModeOption = "off";
	netpacketRegistered = false;
	p_retro_init();
	assert(dualModeReads == 4 && controllerPortCount == 1 && netpacketRegistered);
	p_retro_deinit();
	coreClose(core);

	assert(removeFile(umcFirmwarePath) == 0 && removeFile(bitFirmwarePath) == 0 &&
		removeDirectory(systemDirectory) == 0);
	if (reportVideoHash) printf("presentation video hash: %08X (%u frames)\n", videoHash, videoFrames);
	puts("Gamate libretro integration test passed");
	return 0;
}
