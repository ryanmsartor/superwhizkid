/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#include "audio-presentation.h"

static int32_t distortSpeaker(int32_t sample) {
	/* A moderate drive into a continuous soft knee approximates audible overload without
	 * the discontinuity and excessive high harmonics of hard clipping. */
	int32_t driven = sample * 13 / 8;
	int32_t sign = driven < 0 ? -1 : 1;
	int32_t magnitude = driven < 0 ? -driven : driven;
	if (magnitude > 15360) {
		int32_t excess = magnitude - 15360;
		magnitude = 15360 + excess * 15360 / (excess + 15360);
	}
	return magnitude * sign;
}

void swkAudioPresentationInit(struct SwkAudioPresentation* presentation) {
	swkAudioPresentationReset(presentation);
}

void swkAudioPresentationReset(struct SwkAudioPresentation* presentation) {
	presentation->speakerBass = 0;
	presentation->speakerTreble[0] = presentation->speakerTreble[1] = 0;
}

void swkAudioPresentationRender(struct SwkAudioPresentation* presentation,
	int16_t* stereoSamples, size_t frames, enum SwkAudioOutput output) {
	if (output == SWK_AUDIO_OUTPUT_STEREO) return;
	for (size_t i = 0; i < frames; ++i) {
		int32_t mixed = ((int32_t) stereoSamples[i * 2] + stereoSamples[i * 2 + 1]) / 2;
		if (output == SWK_AUDIO_OUTPUT_SPEAKER) {
			/* Estimated small-speaker response at 48 kHz: a roughly 300 Hz high-pass
			 * followed by two roughly 6 kHz low-pass stages. */
			presentation->speakerBass += (mixed - presentation->speakerBass) * 1262 / 32768;
			mixed -= presentation->speakerBass;
			for (unsigned stage = 0; stage < 2; ++stage) {
				presentation->speakerTreble[stage] +=
					(mixed - presentation->speakerTreble[stage]) * 17828 / 32768;
				mixed = presentation->speakerTreble[stage];
			}
			mixed = distortSpeaker(mixed);
		}
		if (mixed > 32767) mixed = 32767;
		if (mixed < -32768) mixed = -32768;
		stereoSamples[i * 2] = stereoSamples[i * 2 + 1] = (int16_t) mixed;
	}
}
