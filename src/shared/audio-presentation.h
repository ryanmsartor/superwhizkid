/* Copyright (c) 2026 Ry
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef SUPERWHIZKID_AUDIO_PRESENTATION_H
#define SUPERWHIZKID_AUDIO_PRESENTATION_H

#include <stddef.h>
#include <stdint.h>

enum SwkAudioOutput {
	SWK_AUDIO_OUTPUT_STEREO,
	SWK_AUDIO_OUTPUT_MONO,
	SWK_AUDIO_OUTPUT_SPEAKER
};

struct SwkAudioPresentation {
	int32_t speakerBass, speakerTreble[2];
};

void swkAudioPresentationInit(struct SwkAudioPresentation* presentation);
void swkAudioPresentationReset(struct SwkAudioPresentation* presentation);
void swkAudioPresentationRender(struct SwkAudioPresentation* presentation,
	int16_t* stereoSamples, size_t frames, enum SwkAudioOutput output);

#endif
