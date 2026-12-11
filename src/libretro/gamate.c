/* Copyright (c) 2026 Ry
 * Copyright (c) 2026 SundownerSport
 * Copyright (c) 2026 Kolfae
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "libretro.h"
#include "core/gamate.h"
#include "palette.h"
#include "lcd-presentation.h"
#include "audio-presentation.h"
#include "bios-boot.h"
#include "bios-selection.h"
#include "debug-presentation.h"
#include "input-mapping.h"
#include "zip-rom.h"
#include "link-transport.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern const uint8_t embeddedSwkBios[GAMATE_BIOS_SIZE];

static retro_environment_t environCb;
static retro_video_refresh_t videoCb;
static retro_audio_sample_batch_t audioCb;
static retro_input_poll_t inputPollCb;
static struct Gamate gamate;
static struct Gamate secondMachine;
/* Read once during retro_init. The solo emulation path stays a direct call on
 * `gamate`; dual scheduling is selected once per frontend frame. */
static bool dualMode;
static bool specializedCompositeControls = true;
static unsigned viewed;
static int16_t otherAudio[4096 * 2];
static bool loaded;
enum {
	SIDE_BY_SIDE_WIDTH = GAMATE_WIDTH * 2,
	HEAD_TO_HEAD_WIDTH = GAMATE_HEIGHT * 2,
	HEAD_TO_HEAD_HEIGHT = GAMATE_WIDTH
};
static uint16_t video[SIDE_BY_SIDE_WIDTH * SWK_DEBUG_FRAMEBUFFER_HEIGHT];
static uint16_t lcdVideo[2][GAMATE_WIDTH * GAMATE_HEIGHT];
static int16_t audio[2048 * 2];
static bool tapLatch, skipIntro;
static bool fullFramebuffer;
static bool fastForwardRequested;
static enum SwkAudioOutput audioOutput;
static struct SwkAudioPresentation audioPresentation;
static unsigned contrastLevel = 8;
static uint8_t contrastShortcutButtons;
static const uint16_t* selectedPalette;
static uint16_t contrastPalette[4];
static const uint16_t* activePalette = contrastPalette;
static uint16_t customPalette[5] = { 0xFFFF, 0xAD55, 0x52AA, 0x0000, 0x0000 };
static const struct AutoProfile* loadedAutoProfile;
static unsigned selectedPaletteIndex;
static struct SwkLcdPresentation lcdPresentation;

static const char* customColorKeys[5][3] = {
	{ "superwhizkid_custom_shade0_red", "superwhizkid_custom_shade0_green",
		"superwhizkid_custom_shade0_blue" },
	{ "superwhizkid_custom_shade1_red", "superwhizkid_custom_shade1_green",
		"superwhizkid_custom_shade1_blue" },
	{ "superwhizkid_custom_shade2_red", "superwhizkid_custom_shade2_green",
		"superwhizkid_custom_shade2_blue" },
	{ "superwhizkid_custom_shade3_red", "superwhizkid_custom_shade3_green",
		"superwhizkid_custom_shade3_blue" },
	{ "superwhizkid_custom_ink_red", "superwhizkid_custom_ink_green",
		"superwhizkid_custom_ink_blue" }
};
static const char* customColorNames[5] = {
	"Shade 0 (Background)", "Shade 1", "Shade 2", "Shade 3", "Maximum Contrast Ink"
};
static bool customOptionsVisibilityKnown, customOptionsVisible;
static bool dualOptionsVisibilityKnown, dualOptionsVisible;

static void setFastForwardOverride(bool enabled) {
	if (fastForwardRequested == enabled) return;
	struct retro_fastforwarding_override override = {
		.ratio = -1.0f,
		.fastforward = enabled,
		.notification = enabled,
		.inhibit_toggle = false
	};
	environCb(RETRO_ENVIRONMENT_SET_FASTFORWARDING_OVERRIDE, &override);
	fastForwardRequested = enabled;
}

static void resetAudioPresentation(void) {
	swkAudioPresentationReset(&audioPresentation);
}

static void queueLinkBit(void* context, bool bit) {
	(void) context;
	swkLibretroLinkQueueBit(bit, gamate.masterClocks);
}

static void linkStart(uint16_t clientId, retro_netpacket_send_t send,
		retro_netpacket_poll_receive_t pollReceive) {
	(void) pollReceive;
	swkLibretroLinkStart(clientId, send);
}

static void linkReceive(const void* data, size_t size, uint16_t clientId) {
	swkLibretroLinkReceive(data, size, clientId, loaded, gamate.masterClocks);
}

static void linkStop(void) {
	swkLibretroLinkStop();
}

static void linkPoll(void) { swkLibretroLinkPoll(); }

static bool linkConnected(uint16_t clientId) {
	return swkLibretroLinkConnected(clientId);
}

static void linkDisconnected(uint16_t clientId) {
	swkLibretroLinkDisconnected(clientId);
}

/* A bit leaving one Gamate's UART reaches the other's at once: the two run
 * within one instruction of each other, the one behind always next. */
static void dualLinkBit(void* context, bool bit) {
	unsigned from = (unsigned) (uintptr_t) context;
	if (loaded) gamateUartReceiveBit(from ? &gamate : &secondMachine, bit);
}

static void runDualFrame(void) {
	struct Gamate* a = &gamate;
	struct Gamate* b = &secondMachine;
	a->frameDone = b->frameDone = false;
	a->audioCount = b->audioCount = 0;
	while (!a->frameDone || !b->frameDone) {
		struct Gamate* m = a->frameDone ? b : b->frameDone ? a :
			a->masterClocks <= b->masterClocks ? a : b;
		unsigned clocks = gamateCpuStep(m) * 2;
		gamateRunClocks(m, clocks ? clocks : 2);
	}
}

static void runLinkedFrame(void) {
	gamate.frameDone = false;
	gamate.audioCount = 0;
	while (!gamate.frameDone) {
		bool bit;
		uint64_t receiveClock;
		while (swkLibretroLinkPeekReceived(&bit, &receiveClock) &&
			receiveClock <= gamate.masterClocks) {
			swkLibretroLinkPopReceived();
			gamateUartReceiveBit(&gamate, bit);
		}
		unsigned clocks = gamateCpuStep(&gamate) * 2;
		while (swkLibretroLinkPeekReceived(&bit, &receiveClock) &&
			receiveClock < gamate.masterClocks + clocks) {
			unsigned beforeEdge = (unsigned) (receiveClock - gamate.masterClocks);
			if (beforeEdge) {
				gamateRunClocks(&gamate, beforeEdge);
				clocks -= beforeEdge;
			}
			swkLibretroLinkPopReceived();
			gamateUartReceiveBit(&gamate, bit);
		}
		gamateRunClocks(&gamate, clocks);
	}
}

static void message(const char* text) {
	struct retro_message msg = { text, 300 };
	environCb(RETRO_ENVIRONMENT_SET_MESSAGE, &msg);
}

static bool updateCustomPaletteVisibility(void) {
	struct retro_variable palette = { "superwhizkid_palette", NULL };
	bool visible = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &palette) && palette.value &&
		!strcmp(palette.value, "custom");
	bool changed = !customOptionsVisibilityKnown || visible != customOptionsVisible;
	if (changed) {
		for (unsigned color = 0; color < 5; color++) {
			for (unsigned channel = 0; channel < 3; channel++) {
				struct retro_core_option_display display = {
					.key = customColorKeys[color][channel], .visible = visible
				};
				environCb(RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY, &display);
			}
		}
	}
	customOptionsVisibilityKnown = true;
	customOptionsVisible = visible;
	return changed;
}

static bool updateDualOptionVisibility(void) {
	struct retro_variable dualMode = { "superwhizkid_dual_mode", NULL };
	bool dualVisible = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &dualMode) &&
		dualMode.value && !strcmp(dualMode.value, "on");
	bool dualChanged = !dualOptionsVisibilityKnown || dualVisible != dualOptionsVisible;
	if (dualChanged) {
		static const char* dualOptionKeys[] = {
			"superwhizkid_dual_screen", "superwhizkid_composite_controls"
		};
		for (unsigned i = 0; i < sizeof(dualOptionKeys) / sizeof(*dualOptionKeys); i++) {
			struct retro_core_option_display display = {
				.key = dualOptionKeys[i], .visible = dualVisible
			};
			environCb(RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY, &display);
		}
	}
	dualOptionsVisibilityKnown = true;
	dualOptionsVisible = dualVisible;
	return dualChanged;
}

static bool updateCoreOptionVisibility(void) {
	bool paletteChanged = updateCustomPaletteVisibility();
	bool dualChanged = updateDualOptionVisibility();
	return paletteChanged || dualChanged;
}

void retro_set_environment(retro_environment_t cb) {
	environCb = cb;
	static const struct retro_core_option_definition options[] = {
		{
			"superwhizkid_palette", "Palette",
			"Selects colors for the four LCD shades and contrast ink. Auto uses the ROM CRC32; unknown titles use Original. Gamate LCD is an uncalibrated interpretation of real-panel references.",
			{
				{ "original", "Original" },
				{ "auto", "Auto" },
				{ "accurate", "Gamate LCD" },
				{ "greyscale", "Greyscale" },
				{ "yellow_rgb", "RGB" },
				{ "custom", "Custom" },
				{ NULL, NULL }
			},
			"original"
		},
		{ "superwhizkid_contrast", "Contrast", "Adjusts the distance between the three ink shades and the unchanged background color. At 16, all ink shades merge. L3 decreases and R3 increases the level during play.",
			{ { "1", NULL }, { "2", NULL }, { "3", NULL },
				{ "4", NULL }, { "5", NULL }, { "6", NULL }, { "7", NULL },
				{ "8", "8 (default)" }, { "9", NULL }, { "10", NULL }, { "11", NULL },
				{ "12", NULL }, { "13", NULL }, { "14", NULL }, { "15", NULL },
				{ "16", NULL }, { NULL, NULL } }, "8" },
		{ "superwhizkid_audio_output", "Audio Output", "Selects the output mix. Stereo preserves the Gamate's channel panning; Mono combines both sides equally; Built-in Speaker applies an estimated band-limited, softly distorting response based on recordings of real hardware.",
			{ { "stereo", "Stereo" }, { "mono", "Mono" },
				{ "speaker", "Built-in Speaker" }, { NULL, NULL } }, "stereo" },
		{ "superwhizkid_tap_latch", "Catch quick taps", "Not hardware accurate. Holds a press until the game next reads the controller, so taps between its reads aren't lost.",
			{ { "off", NULL }, { "on", NULL }, { NULL, NULL } }, "off" },
		{ "superwhizkid_lcd_ghosting", "LCD Ghosting", "Applies an estimated slow-panel response to reduce redraw flicker. Higher settings retain the previous shade longer; Off shows raw LCD-controller output.",
			{ { "off", "Off" }, { "1", "Very light" }, { "2", "Light" }, { "3", "Medium" }, { "4", "Strong" }, { "5", "Very strong" }, { NULL, NULL } }, "off" },
		{ "superwhizkid_flicker_reduction", "Redraw Flicker Reduction", "Suppresses brief light flashes caused by games clearing and redrawing objects. Auto uses the ROM CRC32; unknown or unconfigured CRCs use 1 Frame. The selected number is the maximum transient duration suppressed; genuine lightening changes are delayed by the same number of frames.",
			{ { "off", "Off" }, { "auto", "Auto" }, { "1", "1 Frame" }, { "2", "2 Frames" },
				{ "3", "3 Frames" }, { NULL, NULL } }, "off" },
		{ "superwhizkid_debug_full_framebuffer", "Debug: Display Full Framebuffer", "Displays the raw 256x256 two-plane bitmap. Red outlines mark the ordinary display region and yellow outlines mark fixed window regions. LCD ghosting and redraw filtering do not alter this debug view.",
			{ { "off", "Off" }, { "on", "On" }, { NULL, NULL } }, "off" },
		{ "superwhizkid_bios", "BIOS Priority", "Selects the preferred BIOS at content load. UMC and Bit fall back to each other, then the built-in SWK BIOS. Selecting SWK always uses the built-in copy. Reload content to apply a change; reset continues using the currently loaded BIOS.",
			{ { "umc", "UMC (gamate_bios_umc.bin)" }, { "bit", "Bit (gamate_bios_bit.bin)" },
				{ "swk", "SWK (built-in)" }, { NULL, NULL } }, "umc" },
		{ "superwhizkid_skip_intro", "Skip BIOS intro", "Runs the BIOS logo sequence instantly at power-on and reset, starting at the cartridge.",
			{ { "off", NULL }, { "on", NULL }, { NULL, NULL } }, "off" },
		{ "superwhizkid_dual_mode", "Local Two-Player Mode", "Runs two synchronized, cable-connected Gamates locally, with pad 1 controlling Gamate 1 and pad 2 controlling Gamate 2. Requires a core restart to apply.",
			{ { "off", "Off" }, { "on", "On" }, { NULL, NULL } }, "off" },
		{
			"superwhizkid_dual_screen", "Screen",
			"Choose Gamate 1, Gamate 2, both LCDs side by side, or a rotated head-to-head view. Composite controller mappings are selected with Composite View Controls. Audio follows Gamate 1; the debug full-framebuffer view remains a single screen.",
			{ { "1P", "Gamate 1" }, { "2P", "Gamate 2" },
				{ "side_by_side", "Side by Side" }, { "head_to_head", "Head to Head" },
				{ NULL, NULL } },
			"1P"
		},
		{ "superwhizkid_composite_controls", "Composite View Controls", "Choose the one-pad specialized mappings or standard controls on separate pads for Side by Side and Head to Head views.",
			{ { "specialized", "One Pad (specialized)" }, { "standard", "Two Pads (standard)" }, { NULL, NULL } }, "specialized" },
		{ NULL, NULL, NULL, { { NULL, NULL } }, NULL }
	};
	static const struct retro_variable baseVariables[] = {
		{ "superwhizkid_palette", "Palette; original|auto|accurate|greyscale|yellow_rgb|custom" },
		{ "superwhizkid_contrast", "Contrast; 8|1|2|3|4|5|6|7|9|10|11|12|13|14|15|16" },
		{ "superwhizkid_audio_output", "Audio Output; stereo|mono|speaker" },
		{ "superwhizkid_tap_latch", "Catch quick taps; off|on" },
		{ "superwhizkid_lcd_ghosting", "LCD Ghosting; off|1|2|3|4|5" },
		{ "superwhizkid_flicker_reduction", "Redraw Flicker Reduction; off|auto|1|2|3" },
		{ "superwhizkid_debug_full_framebuffer", "Debug: Display Full Framebuffer; off|on" },
		{ "superwhizkid_bios", "BIOS Priority (SWK built-in); umc|bit|swk" },
		{ "superwhizkid_skip_intro", "Skip BIOS intro; off|on" },
		{ "superwhizkid_dual_mode", "Local Two-Player Mode (requires core restart); off|on" },
		{ "superwhizkid_dual_screen", "Screen; 1P|2P|side_by_side|head_to_head" },
		{ "superwhizkid_composite_controls", "Composite View Controls; specialized|standard" },
		{ NULL, NULL }
	};
	/* 12 base options, 15 custom-palette channels, terminator. */
	static struct retro_core_option_definition optionsV1[30];
	static struct retro_core_option_v2_definition optionsV2[30];
	static struct retro_variable variables[30];
	static struct retro_core_option_v2_category categories[] = {
		{ "custom_palette", "Custom Palette", "RGB565 channels for the four LCD shades and maximum-contrast ink." },
		{ NULL, NULL, NULL }
	};
	static char numbers[64][3];
	static char greenLabels[64][5];
	static char descriptions[15][64];
	static char legacyValues[15][256];
	static bool initialized;
	if (!initialized) {
		for (unsigned i = 0; i < 64; i++) {
			snprintf(numbers[i], sizeof(numbers[i]), "%u", i);
			snprintf(greenLabels[i], sizeof(greenLabels[i]), "%.1f", i * 0.5);
		}
		unsigned baseCount = 0;
		while (options[baseCount].key) baseCount++;
		for (unsigned base = 0; base < baseCount; base++) {
			unsigned i = base == 0 ? 0 : base + 15;
			optionsV1[i] = options[base];
			optionsV2[i].key = options[base].key;
			optionsV2[i].desc = options[base].desc;
			optionsV2[i].info = options[base].info;
			optionsV2[i].default_value = options[base].default_value;
			memcpy(optionsV2[i].values, options[base].values,
				sizeof(options[base].values));
			variables[i] = baseVariables[base];
		}
		static const char* channelNames[] = { "Red", "Green", "Blue" };
		static const unsigned defaults[5][3] = {
			{ 31, 63, 31 }, { 21, 42, 21 }, { 10, 21, 10 }, { 0, 0, 0 }, { 0, 0, 0 }
		};
		for (unsigned color = 0; color < 5; color++) {
			for (unsigned channel = 0; channel < 3; channel++) {
				unsigned i = 1 + color * 3 + channel;
				unsigned limit = channel == 1 ? 64 : 32;
				snprintf(descriptions[color * 3 + channel], sizeof(descriptions[0]), "%s %s",
					customColorNames[color], channelNames[channel]);
				optionsV2[i].key = customColorKeys[color][channel];
				optionsV2[i].desc = descriptions[color * 3 + channel];
				optionsV2[i].desc_categorized = descriptions[color * 3 + channel];
				optionsV2[i].info = "Sets this RGB565 color channel. Changes apply immediately.";
				optionsV2[i].category_key = "custom_palette";
				optionsV2[i].default_value = numbers[defaults[color][channel]];
				for (unsigned value = 0; value < limit; value++) {
					optionsV2[i].values[value].value = numbers[value];
					optionsV2[i].values[value].label = channel == 1 ? greenLabels[value] : NULL;
				}
				optionsV1[i].key = optionsV2[i].key;
				optionsV1[i].desc = optionsV2[i].desc;
				optionsV1[i].info = optionsV2[i].info;
				optionsV1[i].default_value = optionsV2[i].default_value;
				memcpy(optionsV1[i].values, optionsV2[i].values, sizeof(optionsV1[i].values));
				size_t used = (size_t) snprintf(legacyValues[color * 3 + channel],
					sizeof(legacyValues[0]), "%s; %u", descriptions[color * 3 + channel],
					defaults[color][channel]);
				for (unsigned value = 0; value < limit && used < sizeof(legacyValues[0]); value++) {
					if (value == defaults[color][channel]) continue;
					used += (size_t) snprintf(legacyValues[color * 3 + channel] + used,
						sizeof(legacyValues[0]) - used, "|%u", value);
				}
				variables[i].key = customColorKeys[color][channel];
				variables[i].value = legacyValues[color * 3 + channel];
			}
		}
		initialized = true;
	}
	unsigned version = 0;
	if (environCb(RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION, &version) && version >= 2) {
		struct retro_core_options_v2 optionsSet = { categories, optionsV2 };
		environCb(RETRO_ENVIRONMENT_SET_CORE_OPTIONS_V2, &optionsSet);
	} else if (version >= 1) {
		environCb(RETRO_ENVIRONMENT_SET_CORE_OPTIONS, optionsV1);
	} else {
		environCb(RETRO_ENVIRONMENT_SET_VARIABLES, variables);
	}
	static const struct retro_core_options_update_display_callback displayCallback = {
		updateCoreOptionVisibility
	};
	environCb(RETRO_ENVIRONMENT_SET_CORE_OPTIONS_UPDATE_DISPLAY_CALLBACK,
		(void*) &displayCallback);
}

static void buildShades(void) {
	swkLcdPresentationBuildShades(&lcdPresentation, activePalette);
}

static unsigned readCustomChannel(const char* key, unsigned maximum, unsigned fallback) {
	struct retro_variable var = { key, NULL };
	if (!environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) || !var.value) return fallback;
	char* end;
	unsigned value = (unsigned) strtoul(var.value, &end, 10);
	return *var.value && !*end && value <= maximum ? value : fallback;
}

static unsigned currentVideoWidth(void) {
	if (fullFramebuffer) return SWK_DEBUG_FRAMEBUFFER_WIDTH;
	if (dualMode && viewed == 2) return SIDE_BY_SIDE_WIDTH;
	if (dualMode && viewed == 3) return HEAD_TO_HEAD_WIDTH;
	return GAMATE_WIDTH;
}

static unsigned currentVideoHeight(void) {
	if (fullFramebuffer) return SWK_DEBUG_FRAMEBUFFER_HEIGHT;
	return dualMode && viewed == 3 ? HEAD_TO_HEAD_HEIGHT : GAMATE_HEIGHT;
}

static float currentAspectRatio(void) {
	if (fullFramebuffer) return 1.0f;
	if (dualMode && viewed == 2) return (float) SIDE_BY_SIDE_WIDTH / GAMATE_HEIGHT;
	if (dualMode && viewed == 3) return (float) HEAD_TO_HEAD_WIDTH / HEAD_TO_HEAD_HEIGHT;
	return 160.0f / 150.0f;
}

static void setVideoGeometry(void) {
	struct retro_game_geometry geometry = {
		.base_width = currentVideoWidth(),
		.base_height = currentVideoHeight(),
		.max_width = SIDE_BY_SIDE_WIDTH,
		.max_height = SWK_DEBUG_FRAMEBUFFER_HEIGHT,
		.aspect_ratio = currentAspectRatio()
	};
	environCb(RETRO_ENVIRONMENT_SET_GEOMETRY, &geometry);
}

static void readOptions(void) {
	bool wasRawPresentation = swkLcdPresentationIsRaw(&lcdPresentation);
	struct retro_variable var = { "superwhizkid_palette", NULL };
	const char* palette = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "original";
	selectedPaletteIndex = !strcmp(palette, "accurate") ? SWK_PALETTE_ACCURATE :
		!strcmp(palette, "greyscale") ? SWK_PALETTE_GREYSCALE :
		!strcmp(palette, "yellow_rgb") ? SWK_PALETTE_YELLOW_RGB :
		!strcmp(palette, "custom") ? SWK_PALETTE_CUSTOM :
		!strcmp(palette, "auto") ? SWK_PALETTE_AUTO : SWK_PALETTE_ORIGINAL;
	updateCustomPaletteVisibility();
	static const unsigned defaults[5][3] = {
		{ 31, 63, 31 }, { 21, 42, 21 }, { 10, 21, 10 }, { 0, 0, 0 }, { 0, 0, 0 }
	};
	if (selectedPaletteIndex == SWK_PALETTE_CUSTOM) {
		for (unsigned color = 0; color < 5; color++) {
			unsigned red = readCustomChannel(customColorKeys[color][0], 31, defaults[color][0]);
			unsigned green = readCustomChannel(customColorKeys[color][1], 63, defaults[color][1]);
			unsigned blue = readCustomChannel(customColorKeys[color][2], 31, defaults[color][2]);
			uint16_t value = (uint16_t) (red << 11 | green << 5 | blue);
			customPalette[color] = value;
		}
	}
	selectedPalette = swkSelectPalette(selectedPaletteIndex, customPalette,
		loadedAutoProfile ? loadedAutoProfile->crc32 : 0, NULL);

	var.key = "superwhizkid_contrast";
	var.value = NULL;
	const char* contrastValue = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "8";
	char* contrastEnd;
	unsigned newContrast = (unsigned) strtoul(contrastValue, &contrastEnd, 10);
	contrastLevel = *contrastValue && !*contrastEnd && newContrast >= 1 && newContrast <= 16 ?
		newContrast : 8;
	swkBuildContrastPalette(selectedPalette, contrastLevel, contrastPalette);
	buildShades();

	var.key = "superwhizkid_audio_output";
	var.value = NULL;
	const char* audioValue = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "stereo";
	enum SwkAudioOutput newAudioOutput = !strcmp(audioValue, "mono") ? SWK_AUDIO_OUTPUT_MONO :
		!strcmp(audioValue, "speaker") ? SWK_AUDIO_OUTPUT_SPEAKER : SWK_AUDIO_OUTPUT_STEREO;
	if (newAudioOutput != audioOutput) resetAudioPresentation();
	audioOutput = newAudioOutput;

	var.key = "superwhizkid_tap_latch";
	var.value = NULL;
	tapLatch = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value && !strcmp(var.value, "on");

	var.key = "superwhizkid_skip_intro";
	var.value = NULL;
	skipIntro = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value && !strcmp(var.value, "on");
	/* Both consoles boot alike on every device; the intro skip and the tap
	 * latch act on one console and would set them apart. */
	if (dualMode) {
		skipIntro = false;
		tapLatch = false;
	}
	var.key = "superwhizkid_dual_screen";
	var.value = NULL;
	const char* screen = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "1P";
	unsigned newViewed = !strcmp(screen, "head_to_head") ? 3 :
		!strcmp(screen, "side_by_side") ? 2 : !strcmp(screen, "2P") ? 1 : 0;
	var.key = "superwhizkid_composite_controls";
	var.value = NULL;
	const char* compositeControls = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "specialized";
	bool newSpecializedCompositeControls = strcmp(compositeControls, "standard") != 0;
	bool compositeControlsChanged = newSpecializedCompositeControls != specializedCompositeControls;
	specializedCompositeControls = newSpecializedCompositeControls;
	if (newViewed != viewed) {
		viewed = newViewed;
		swkLcdPresentationSnap(&lcdPresentation, 0);
		swkLcdPresentationSnap(&lcdPresentation, 1);
		resetAudioPresentation();
		setVideoGeometry();
		swkLibretroInputSetDescriptors(environCb, dualMode,
			specializedCompositeControls, viewed);
	}
	else if (compositeControlsChanged)
		swkLibretroInputSetDescriptors(environCb, dualMode,
			specializedCompositeControls, viewed);
	var.key = "superwhizkid_lcd_ghosting";
	var.value = NULL;
	const char* value = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ? var.value : "off";
	// darken = going from light to dark; fade = going from dark to light.
	// lower values result in longer transition times.
	static const unsigned darken[] = { 256, 256, 248, 240, 224, 208 };
	static const unsigned fade[] = { 256, 220, 184, 148, 112, 76 };
	int level = value[0] >= '1' && value[0] <= '5' && !value[1] ? value[0] - '0' : 0;

	var.key = "superwhizkid_flicker_reduction";
	var.value = NULL;
	const char* flickerValue = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ?
		var.value : "off";
	unsigned reduceFlicker;
	if (!strcmp(flickerValue, "auto"))
		reduceFlicker = loadedAutoProfile ? loadedAutoProfile->flickerReduction : 1;
	else
		reduceFlicker = !strcmp(flickerValue, "on") ? 1 :
			flickerValue[0] >= '1' && flickerValue[0] <= '3' && !flickerValue[1] ?
			(unsigned) (flickerValue[0] - '0') : 0;
	swkLcdPresentationSetFilters(&lcdPresentation, reduceFlicker, darken[level], fade[level]);

	var.key = "superwhizkid_debug_full_framebuffer";
	var.value = NULL;
	bool showFullFramebuffer = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value &&
		!strcmp(var.value, "on");
	if (showFullFramebuffer != fullFramebuffer) {
		fullFramebuffer = showFullFramebuffer;
		setVideoGeometry();
	}
	if (loaded && wasRawPresentation && !swkLcdPresentationIsRaw(&lcdPresentation)) {
		unsigned firstMachine = dualMode && viewed >= 2 ? 0 : dualMode ? viewed : 0;
		unsigned endMachine = dualMode && viewed >= 2 ? 2 : firstMachine + 1;
		for (unsigned machine = firstMachine; machine < endMachine; machine++) {
			const uint16_t* frameBuffer = machine ? secondMachine.frameBuffer : gamate.frameBuffer;
			swkLcdPresentationSeedRaw(&lcdPresentation, machine, frameBuffer);
		}
	}
}

static void renderLcd(const uint16_t* frameBuffer, unsigned machine, uint16_t* output) {
	swkLcdPresentationRender(&lcdPresentation, frameBuffer, machine, output, activePalette);
}

static void renderHeadToHead(void) {
	renderLcd(gamate.frameBuffer, 0, lcdVideo[0]);
	renderLcd(secondMachine.frameBuffer, 1, lcdVideo[1]);
	for (unsigned y = 0; y < GAMATE_HEIGHT; y++) {
		for (unsigned x = 0; x < GAMATE_WIDTH; x++) {
			/* Player 1 rotates clockwise: the source bottom becomes the outer left edge. */
			unsigned leftX = GAMATE_HEIGHT - 1 - y;
			unsigned leftY = x;
			video[leftY * HEAD_TO_HEAD_WIDTH + leftX] =
				lcdVideo[0][y * GAMATE_WIDTH + x];

			/* Player 2 rotates counterclockwise: its bottom faces the outer right edge. */
			unsigned rightX = GAMATE_HEIGHT - 1 - leftX;
			unsigned rightY = GAMATE_WIDTH - 1 - x;
			video[rightY * HEAD_TO_HEAD_WIDTH + GAMATE_HEIGHT + rightX] =
				lcdVideo[1][y * GAMATE_WIDTH + x];
		}
	}
}

void retro_set_video_refresh(retro_video_refresh_t cb) { videoCb = cb; }
void retro_set_audio_sample(retro_audio_sample_t cb) { (void) cb; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb) { audioCb = cb; }
void retro_set_input_poll(retro_input_poll_t cb) { inputPollCb = cb; }
void retro_set_input_state(retro_input_state_t cb) { swkLibretroInputSetStateCallback(cb); }

void retro_init(void) {
	swkLibretroLinkReset();
	swkAudioPresentationInit(&audioPresentation);
	swkLibretroInputResetTapLatch();
	struct retro_variable mode = { "superwhizkid_dual_mode", NULL };
	dualMode = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &mode) && mode.value &&
		!strcmp(mode.value, "on");
	viewed = 0;
	gamateInit(&gamate);
	if (dualMode) {
		gamateInit(&secondMachine);
		gamateSetLink(&gamate, dualLinkBit, (void*) (uintptr_t) 0);
		gamateSetLink(&secondMachine, dualLinkBit, (void*) (uintptr_t) 1);
	} else {
		gamateSetLink(&gamate, queueLinkBit, NULL);
	}
	swkLcdPresentationInit(&lcdPresentation);
	selectedPalette = swkSelectPalette(SWK_PALETTE_ORIGINAL, NULL, 0, NULL);
	contrastLevel = 8;
	swkBuildContrastPalette(selectedPalette, contrastLevel, contrastPalette);
	buildShades();
	enum retro_pixel_format format = RETRO_PIXEL_FORMAT_RGB565;
	environCb(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &format);
	static const struct retro_controller_description ports[] = { { "Gamate", RETRO_DEVICE_JOYPAD } };
	static const struct retro_controller_info soloControllers[] = { { ports, 1 }, { NULL, 0 } };
	static const struct retro_controller_info dualControllers[] = {
		{ ports, 1 }, { ports, 1 }, { NULL, 0 }
	};
	environCb(RETRO_ENVIRONMENT_SET_CONTROLLER_INFO,
		(void*) (dualMode ? dualControllers : soloControllers));
	swkLibretroInputSetDescriptors(environCb, dualMode,
		specializedCompositeControls, viewed);
	static const struct retro_netpacket_callback netpacket = {
		linkStart, linkReceive, linkStop, linkPoll, linkConnected, linkDisconnected,
		"superwhizkid-gamate-link-1"
	};
	if (!dualMode) environCb(RETRO_ENVIRONMENT_SET_NETPACKET_INTERFACE, (void*) &netpacket);
}

void retro_deinit(void) {
	setFastForwardOverride(false);
	linkStop();
	gamateFree(&gamate);
	if (dualMode) gamateFree(&secondMachine);
}
unsigned retro_api_version(void) { return RETRO_API_VERSION; }

void retro_get_system_info(struct retro_system_info* info) {
	memset(info, 0, sizeof(*info));
	info->library_name = "superwhizkid";
	info->library_version = SUPERWHIZKID_VERSION;
	info->valid_extensions = "bin|gam|zip";
	info->need_fullpath = false;
	info->block_extract = false;
}

void retro_get_system_av_info(struct retro_system_av_info* info) {
	memset(info, 0, sizeof(*info));
	info->geometry.base_width = currentVideoWidth();
	info->geometry.base_height = currentVideoHeight();
	info->geometry.max_width = SIDE_BY_SIDE_WIDTH;
	info->geometry.max_height = SWK_DEBUG_FRAMEBUFFER_HEIGHT;
	info->geometry.aspect_ratio = currentAspectRatio();
	info->timing.fps = 4433000.0 / 72900.0;
	info->timing.sample_rate = 48000.0;
}

void retro_set_controller_port_device(unsigned port, unsigned device) {
	(void) port;
	(void) device;
}

// Runs the real BIOS boot unseen until it jumps to the cartridge entry.
static void skipIntroOrReset(void) {
	if (swkBiosSkipIntro(&gamate, audio, sizeof(audio) / sizeof(audio[0]) / 2, 48000)) return;
	gamateReset(&gamate);
	message("superwhizkid: BIOS intro skip timed out; using normal boot");
}

void retro_reset(void) {
	if (!loaded) return;
	swkLibretroInputResetTapLatch();
	contrastShortcutButtons = 0;
	swkLibretroLinkClearReceived();
	gamateReset(&gamate);
	if (dualMode) gamateReset(&secondMachine);
	resetAudioPresentation();
	if (skipIntro) skipIntroOrReset();
	swkLcdPresentationSnap(&lcdPresentation, 0);
	swkLcdPresentationSnap(&lcdPresentation, 1);
}

static void readInput(void) {
	inputPollCb();
	struct SwkLibretroInputResult input = swkLibretroInputRead(dualMode,
		specializedCompositeControls, viewed, tapLatch);
	setFastForwardOverride(!swkLibretroLinkIsActive() && input.fastForward);
	unsigned shortcuts = input.contrastShortcuts;
	unsigned oldContrast = contrastLevel;
	if ((shortcuts & 1) && !(contrastShortcutButtons & 1) && contrastLevel > 1) contrastLevel--;
	if ((shortcuts & 2) && !(contrastShortcutButtons & 2) && contrastLevel < 16) contrastLevel++;
	if (contrastLevel != oldContrast) {
		static const char* values[] = { NULL, "1", "2", "3", "4", "5", "6", "7",
			"8", "9", "10", "11", "12", "13", "14", "15", "16" };
		struct retro_variable contrast = { "superwhizkid_contrast", values[contrastLevel] };
		swkBuildContrastPalette(selectedPalette, contrastLevel, contrastPalette);
		buildShades();
		environCb(RETRO_ENVIRONMENT_SET_VARIABLE, &contrast);
	}
	contrastShortcutButtons = (uint8_t) shortcuts;
	gamate.buttons = input.buttons[0];
	if (dualMode) secondMachine.buttons = input.buttons[1];
}

void retro_run(void) {
	if (!loaded) return;
	bool updated = false;
	if (environCb(RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE, &updated) && updated) readOptions();
	readInput();
	uint64_t controllerReads = gamate.diagnostics.controllerReads;
	struct Gamate* display = &gamate;
	unsigned displayMachine = viewed == 1 ? 1 : 0;
	if (dualMode) {
		display = displayMachine ? &secondMachine : &gamate;
		gamateSetAudio(display, audio, sizeof(audio) / sizeof(audio[0]) / 2, 48000);
		gamateSetAudio(displayMachine ? &gamate : &secondMachine, otherAudio,
			sizeof(otherAudio) / sizeof(otherAudio[0]) / 2, 48000);
		runDualFrame();
	} else {
		gamateSetAudio(&gamate, audio, sizeof(audio) / sizeof(audio[0]) / 2, 48000);
		swkLibretroLinkSetCanSend(true);
		bool hasReceivedBits = swkLibretroLinkPeekReceived(NULL, NULL);
		if (hasReceivedBits) runLinkedFrame();
		else gamateRunFrame(&gamate);
		swkLibretroLinkFlush();
		swkLibretroLinkSetCanSend(false);
		if (gamate.diagnostics.controllerReads != controllerReads) swkLibretroInputResetTapLatch();
	}
	if (fullFramebuffer) {
		swkDebugRenderFullFramebuffer(display, activePalette, video);
	} else if (dualMode && viewed == 2) {
		renderLcd(gamate.frameBuffer, 0, lcdVideo[0]);
		renderLcd(secondMachine.frameBuffer, 1, lcdVideo[1]);
		for (unsigned y = 0; y < GAMATE_HEIGHT; y++) {
			uint16_t* row = video + y * SIDE_BY_SIDE_WIDTH;
			memcpy(row, lcdVideo[0] + y * GAMATE_WIDTH, GAMATE_WIDTH * sizeof(*row));
			memcpy(row + GAMATE_WIDTH, lcdVideo[1] + y * GAMATE_WIDTH,
				GAMATE_WIDTH * sizeof(*row));
		}
	} else if (dualMode && viewed == 3) {
		renderHeadToHead();
	} else {
		renderLcd(display->frameBuffer, displayMachine, video);
	}
	unsigned videoWidth = currentVideoWidth();
	unsigned videoHeight = currentVideoHeight();
	videoCb(video, videoWidth, videoHeight, videoWidth * sizeof(*video));
	size_t frames = display->audioCount < display->audioCapacity ?
		display->audioCount : display->audioCapacity;
	swkAudioPresentationRender(&audioPresentation, audio, frames, audioOutput);
	audioCb(audio, frames);
}

static void readBios(uint8_t* out) {
	const char* system = NULL;
	bool haveSystem = environCb(RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY, &system) && system;
	struct retro_variable var = { "superwhizkid_bios", NULL };
	const char* value = environCb(RETRO_ENVIRONMENT_GET_VARIABLE, &var) && var.value ? var.value : "umc";
	enum SwkBiosSource order[3];
	size_t count = swkBiosPreferenceOrder(swkBiosParsePreference(value), order);
	char path[4096];
	for (size_t i = 0; i < count; i++) {
		if (order[i] == SWK_BIOS_SOURCE_SWK) {
			memcpy(out, embeddedSwkBios, GAMATE_BIOS_SIZE);
			message("superwhizkid: using embedded SWK replacement BIOS (experimental)");
			return;
		}
		const char* name = order[i] == SWK_BIOS_SOURCE_UMC ?
			"gamate_bios_umc.bin" : "gamate_bios_bit.bin";
		int pathLength = haveSystem ? snprintf(path, sizeof(path), "%s/%s", system, name) : -1;
		if (pathLength >= 0 && pathLength < (int) sizeof(path)) {
			FILE* file = fopen(path, "rb");
			if (file) {
				size_t got = fread(out, 1, GAMATE_BIOS_SIZE, file);
				int extra = fgetc(file);
				fclose(file);
				if (got == GAMATE_BIOS_SIZE && extra == EOF) {
					return;
				}
			}
		}
	}
	/* Every preference order ends with the embedded replacement BIOS. */
	memcpy(out, embeddedSwkBios, GAMATE_BIOS_SIZE);
}

bool retro_load_game(const struct retro_game_info* game) {
	if (!game || !game->data || !game->size) return false;
	const uint8_t* rom = game->data;
	size_t romSize = game->size;
	uint8_t* extractedRom = NULL;
	if (swkZipLooksLikeArchive(rom, romSize)) {
		if (!swkZipExtractRom(rom, romSize, &extractedRom, &romSize)) {
			message("superwhizkid: ZIP archive has no supported ROM");
			return false;
		}
		rom = extractedRom;
	}
	uint8_t bios[GAMATE_BIOS_SIZE];
	readBios(bios);
	if (!gamateLoad(&gamate, rom, romSize, bios, sizeof(bios))) {
		free(extractedRom);
		message("superwhizkid: unsupported cartridge size");
		return false;
	}
	if (dualMode && !gamateLoad(&secondMachine, rom, romSize, bios, sizeof(bios))) {
		free(extractedRom);
		gamateFree(&gamate);
		gamateFree(&secondMachine);
		message("superwhizkid: unsupported cartridge size");
		return false;
	}
	loadedAutoProfile = swkFindAutoProfile(swkCartridgeCrc32(rom, romSize));
	free(extractedRom);
	readOptions();
	swkLibretroInputResetTapLatch();
	contrastShortcutButtons = 0;
	swkLibretroLinkClearReceived();
	if (skipIntro) skipIntroOrReset();
	swkLcdPresentationSnap(&lcdPresentation, 0);
	swkLcdPresentationSnap(&lcdPresentation, 1);
	resetAudioPresentation();
	loaded = true;
	return true;
}

bool retro_load_game_special(unsigned type, const struct retro_game_info* info, size_t count) {
	(void) type; (void) info; (void) count;
	return false;
}

void retro_unload_game(void) {
	setFastForwardOverride(false);
	swkLibretroInputResetTapLatch();
	contrastShortcutButtons = 0;
	swkLibretroLinkClearOutgoing();
	swkLibretroLinkClearReceived();
	resetAudioPresentation();
	gamateFree(&gamate);
	if (dualMode) gamateFree(&secondMachine);
	loaded = false;
	loadedAutoProfile = NULL;
}

unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }
size_t retro_serialize_size(void) {
	size_t one = gamateStateSize(&gamate);
	return dualMode ? one * 2 : one;
}
bool retro_serialize(void* data, size_t size) {
	if (!loaded) return false;
	size_t one = gamateStateSize(&gamate);
	if (!dualMode) return gamateSaveState(&gamate, data, size);
	return size == one * 2 && gamateSaveState(&gamate, data, one) &&
		gamateSaveState(&secondMachine, (uint8_t*) data + one, one);
}
bool retro_unserialize(const void* data, size_t size) {
	if (!loaded) return false;
	if (!dualMode) {
		if (!gamateLoadState(&gamate, data, size)) return false;
	} else {
		size_t one = gamateStateSize(&gamate);
		if (!data || size != one * 2) return false;
		struct Gamate* validation = malloc(sizeof(*validation) * 2);
		if (!validation) return false;
		memcpy(&validation[0], &gamate, sizeof(*validation));
		memcpy(&validation[1], &secondMachine, sizeof(*validation));
		bool valid = gamateLoadState(&validation[0], data, one) &&
			gamateLoadState(&validation[1], (const uint8_t*) data + one, one);
		free(validation);
		if (!valid || !gamateLoadState(&gamate, data, one) ||
				!gamateLoadState(&secondMachine, (const uint8_t*) data + one, one)) return false;
	}
	swkLibretroLinkClearReceived();
	contrastShortcutButtons = 0;
	swkLcdPresentationSnap(&lcdPresentation, 0);
	swkLcdPresentationSnap(&lcdPresentation, 1);
	resetAudioPresentation();
	return true;
}
void retro_cheat_reset(void) { }
void retro_cheat_set(unsigned index, bool enabled, const char* code) { (void) index; (void) enabled; (void) code; }

void* retro_get_memory_data(unsigned id) {
	return loaded && id == RETRO_MEMORY_SYSTEM_RAM ? gamate.ram : NULL;
}
size_t retro_get_memory_size(unsigned id) {
	return loaded && id == RETRO_MEMORY_SYSTEM_RAM ? sizeof(gamate.ram) : 0;
}
