; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;             Audio library for WhizLang                ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; AY-3-8910 register addresses

const u16 CHANNEL_A_TONE_FINE_ADDR = 0x4000
const u16 CHANNEL_A_TONE_COARSE_ADDR = 0x4001
const u16 CHANNEL_A_ENV_VOL_ADDR = 0x4008

const u16 CHANNEL_B_TONE_FINE_ADDR = 0x4002
const u16 CHANNEL_B_TONE_COARSE_ADDR = 0x4003
const u16 CHANNEL_B_ENV_VOL_ADDR = 0x4009

const u16 CHANNEL_C_TONE_FINE_ADDR = 0x4004
const u16 CHANNEL_C_TONE_COARSE_ADDR = 0x4005
const u16 CHANNEL_C_ENV_VOL_ADDR = 0x400A

const u16 NOISE_PERIOD_ADDR = 0x4006

const u16 MIXER_ADDR = 0x4007

const u16 ENV_PERIOD_FINE_ADDR = 0x400B
const u16 ENV_PERIOD_COARSE_ADDR = 0x400C
const u16 ENV_SHAPE_ADDR = 0x400D

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Persistent mixer state and envelope shape

; all disabled by default.
f8 mixer = [
    tone_a = 1,
    tone_b = 1,
    tone_c = 1,
    noise_a = 1,
    noise_b = 1,
    noise_c = 1,
]

const f8 ENV_FALL_SAW = $08
const f8 ENV_FALL_LO  = $09
const f8 ENV_FALL_TRI = $0A
const f8 ENV_FALL_HI  = $0B
const f8 ENV_RISE_SAW = $0C
const f8 ENV_RISE_HI  = $0D
const f8 ENV_RISE_TRI = $0E
const f8 ENV_RISE_LO  = $0F

f8 current_envelope = ENV_FALL_TRI

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Period lookup table for notes

; C0 and notes in the 8th octave are inaccurate.
                  ; octave = [   0,    1,    2,   3,   4,   5,  6,  7,  8]
const arr u16 NOTE_C       = [4095, 2118, 1059, 530, 265, 132, 66, 33, 17]
const arr u16 NOTE_C_SHARP = [3998, 1999, 1000, 500, 250, 125, 62, 31, 16]
const arr u16 NOTE_D       = [3774, 1887,  943, 472, 236, 118, 59, 29, 15]
const arr u16 NOTE_D_SHARP = [3562, 1781,  891, 445, 223, 111, 56, 28, 14]
const arr u16 NOTE_E       = [3362, 1681,  841, 420, 210, 105, 53, 26, 13]
const arr u16 NOTE_F       = [3173, 1587,  793, 397, 198,  99, 50, 25, 12]
const arr u16 NOTE_F_SHARP = [2995, 1498,  749, 374, 187,  94, 47, 23, 12]
const arr u16 NOTE_G       = [2827, 1414,  707, 353, 177,  88, 44, 22, 11]
const arr u16 NOTE_G_SHARP = [2669, 1334,  667, 334, 167,  83, 42, 21, 10]
const arr u16 NOTE_A       = [2519, 1259,  630, 315, 157,  79, 39, 20, 10]
const arr u16 NOTE_A_SHARP = [2377, 1189,  594, 297, 149,  74, 37, 19,  9]
const arr u16 NOTE_B       = [2244, 1122,  561, 280, 140,  70, 35, 18,  9]



;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Per-channel pitch (period) functions

; internally, the AY controls pitch by writing a period
; split across 8-bit fine and 4-bit coarse registers.
; the noise register only uses 5 bits for the period.

; Expects values from 0 to 4095 ($000 to $FFF).
; You can pass these bracketed note names, 
; such as NOTE_C[4] for middle C.
func void set_channel_a_pitch(u16 period):
    asm(
        lda period[hi]
        cmp #$10
        bcc :+
        lda #$0F
        sta CHANNEL_A_TONE_COARSE_ADDR
        lda #$FF
        sta CHANNEL_A_TONE_FINE_ADDR
        jmp :++
        :
        sta CHANNEL_A_TONE_COARSE_ADDR
        lda period[lo]
        sta CHANNEL_A_TONE_FINE_ADDR
        :
    )
endfunc

func void set_channel_b_pitch(u16 period):
    asm(
        lda period[hi]
        cmp #$10
        bcc :+
        lda #$0F
        sta CHANNEL_B_TONE_COARSE_ADDR
        lda #$FF
        sta CHANNEL_B_TONE_FINE_ADDR
        jmp :++
        :
        sta CHANNEL_B_TONE_COARSE_ADDR
        lda period[lo]
        sta CHANNEL_B_TONE_FINE_ADDR
        :
    )
endfunc

func void set_channel_c_pitch(u16 period):
    asm(
        lda period[hi]
        cmp #$10
        bcc :+
        lda #$0F
        sta CHANNEL_C_TONE_COARSE_ADDR
        lda #$FF
        sta CHANNEL_C_TONE_FINE_ADDR
        jmp :++
        :
        sta CHANNEL_C_TONE_COARSE_ADDR
        lda period[lo]
        sta CHANNEL_C_TONE_FINE_ADDR
        :
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Per-channel envelope/volume functions


; These expect values from 0 to 15 ($00 to $0F) for volume control.
; Arbitrary values could set bit 4, which disables manual volume
; control, so we clamp the value for safety.
func void set_channel_a_volume(u8 volume):
    asm(
        lda volume
        cmp #$0F
        bcc :+
        lda #$0F
        :
        sta CHANNEL_A_ENV_VOL_ADDR
    )
endfunc

func void set_channel_b_volume(u8 volume):
    asm(
        lda volume
        cmp #$0F
        bcc :+
        lda #$0F
        :
        sta CHANNEL_B_ENV_VOL_ADDR
    )
endfunc

func void set_channel_c_volume(u8 volume):
    asm(
        lda volume
        cmp #$0F
        bcc :+
        lda #$0F
        :
        sta CHANNEL_C_ENV_VOL_ADDR
    )
endfunc


func void set_channel_a_env_mode():
    asm(
        lda #$10 ; enable envelope mode for channel A
        sta CHANNEL_A_ENV_VOL_ADDR
    )
endfunc

func void set_channel_b_env_mode():
    asm(
        lda #$10 ; enable envelope mode for channel B
        sta CHANNEL_B_ENV_VOL_ADDR
    )
endfunc

func void set_channel_c_env_mode():
    asm(
        lda #$10 ; enable envelope mode for channel C
        sta CHANNEL_C_ENV_VOL_ADDR
    )
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Noise period control function

; expects values from 0 to 31 ($00 to $1F). We clamp the
; max value to prevent unintuitive wrapping behavior.
; lower period = brighter noise
func void set_noise_period(u8 period):
    asm(
        lda period
        cmp #$1F
        bcc :+
        lda #$1F
        :
        sta NOISE_PERIOD_ADDR
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Mixer control functions

; low-active mixer configuration. only the low 6 bits 
; matter for our implementation. %xx000000 = all enabled
;     noise|tone
;    xx CBA|CBA
func void _configure_mixer():
    asm(
        lda mixer
        sta MIXER_ADDR
    )
endfunc

func void enable_channel_a_tone():
    mixer[tone_a] = 0
    _configure_mixer()
endfunc

func void enable_channel_b_tone():
    mixer[tone_b] = 0
    _configure_mixer()
endfunc

func void enable_channel_c_tone():
    mixer[tone_c] = 0
    _configure_mixer()
endfunc

func void enable_channel_a_noise():
    mixer[noise_a] = 0
    _configure_mixer()
endfunc

func void enable_channel_b_noise():
    mixer[noise_b] = 0
    _configure_mixer()
endfunc

func void enable_channel_c_noise():
    mixer[noise_c] = 0
    _configure_mixer()
endfunc

func void disable_channel_a_tone():
    mixer[tone_a] = 1
    _configure_mixer()
endfunc

func void disable_channel_b_tone():
    mixer[tone_b] = 1
    _configure_mixer()
endfunc

func void disable_channel_c_tone():
    mixer[tone_c] = 1
    _configure_mixer()
endfunc

func void disable_channel_a_noise():
    mixer[noise_a] = 1
    _configure_mixer()
endfunc

func void disable_channel_b_noise():
    mixer[noise_b] = 1
    _configure_mixer()
endfunc

func void disable_channel_c_noise():
    mixer[noise_c] = 1
    _configure_mixer()
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Envelope control functions

; actually a 16-bit value for once.
; runs 1/16th the frequency of the tone channels.
func void set_envelope_period(u16 period):
    asm(
        lda period[lo]
        sta ENV_PERIOD_FINE_ADDR
        lda period[hi]
        sta ENV_PERIOD_COARSE_ADDR
    )
endfunc

func u16 _convert_ms_to_period(u16 ms):
    if ms >= 15124:
        return $FFFF ; maximum AY period
    elif ms == 0:
        return 1
    else:
        return (4 * ms) + (ms / 3)
    fi
endfunc

func void set_envelope_ramp_ms(u16 ms):
    t u16 period = _convert_ms_to_period(ms)
    set_envelope_period(period)
endfunc


; 4-bit shape control for the envelope.
; expects values from 0 to 15 ($0 to $F).
; only values 8-15 are unique though.
; b0 = hold ; b1 = alternate
; b2 = attack ; b3 = continue
; writing the shape also restarts the envelope.

func void trigger_envelope():
    asm(
        lda current_envelope
        sta ENV_SHAPE_ADDR
    )
endfunc

func void set_envelope_shape(f8 env_shape):
    current_envelope = env_shape
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Exclusive simple sound playback

; The play_only_* functions play a note with a configured
; envelope, overriding any other mixer settings, meaning
; they can only be used one at a time. Really intended for
; simple sound effects.

func play_only_note_left(u16 period, 
                          f8 env_shape, 
                         u16 env_ramp_ms):
    mixer = %00111110
    _configure_mixer()
    set_channel_a_pitch(period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_note_left(u16 period, 
                          u8 volume):
    mixer = %00111110
    _configure_mixer()
    set_channel_a_pitch(period)
    set_channel_a_volume(volume)
endfunc


func play_only_note_right(u16 period, 
                           f8 env_shape, 
                          u16 env_ramp_ms):
    mixer = %00111101
    _configure_mixer()
    set_channel_a_pitch(period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_note_right(u16 period, 
                           u8 volume):
    mixer = %00111101
    _configure_mixer()
    set_channel_a_pitch(period)
    set_channel_a_volume(volume)
endfunc


func play_only_note_center(u16 period, 
                            f8 env_shape, 
                           u16 env_ramp_ms):
    mixer = %00111011
    _configure_mixer()
    set_channel_a_pitch(period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_note_center(u16 period, 
                            u8 volume):
    mixer = %00111011
    _configure_mixer()
    set_channel_a_pitch(period)
    set_channel_a_volume(volume)
endfunc


func play_only_noise_left(u8 noise_period, 
                          f8 env_shape, 
                         u16 env_ramp_ms):
    mixer = %00110111
    _configure_mixer()
    set_noise_period(noise_period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_noise_left(u8 noise_period, 
                          u8 volume):
    mixer = %00110111
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_a_volume(volume)
endfunc

func play_only_noise_right(u8 noise_period, 
                           f8 env_shape, 
                          u16 env_ramp_ms):
    mixer = %00101111
    _configure_mixer()
    set_noise_period(noise_period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_noise_right(u8 noise_period, 
                           u8 volume):
    mixer = %00101111
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_a_volume(volume)
endfunc

func play_only_noise_center(u8 noise_period, 
                            f8 env_shape, 
                           u16 env_ramp_ms):
    mixer = %00011111
    _configure_mixer()
    set_noise_period(noise_period)
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_only_noise_center(u8 noise_period, 
                            u8 volume):
    mixer = %00011111
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_a_volume(volume)
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Mixable simple sound playback

; The following functions start a sustained note or noise,
; without turning off any other mixer channels, meaning
; they can be layered on top of each other.

func play_note_left(u16 period,
                    f8 env_shape,
                    u16 env_ramp_ms):
    mixer[tone_a] = 0
    _configure_mixer()
    set_channel_a_pitch(period)
    set_channel_a_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_note_left(u16 period, 
                     u8 volume):
    mixer[tone_a] = 0
    _configure_mixer()
    set_channel_a_pitch(period)
    set_channel_a_volume(volume)
endfunc


func play_note_right(u16 period,
                     f8 env_shape,
                     u16 env_ramp_ms):
    mixer[tone_b] = 0
    _configure_mixer()
    set_channel_b_pitch(period)
    set_channel_b_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_note_right(u16 period, 
                      u8 volume):
    mixer[tone_b] = 0
    _configure_mixer()
    set_channel_b_pitch(period)
    set_channel_b_volume(volume)
endfunc


func play_note_center(u16 period,
                      f8 env_shape,
                      u16 env_ramp_ms):
    mixer[tone_c] = 0
    _configure_mixer()
    set_channel_c_pitch(period)
    set_channel_c_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_note_center(u16 period, 
                       u8 volume):
    mixer[tone_c] = 0
    _configure_mixer()
    set_channel_c_pitch(period)
    set_channel_c_volume(volume)
endfunc

func play_noise_left(u8 noise_period,
                     f8 env_shape,
                     u16 env_ramp_ms):
    mixer[noise_a] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_a_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_noise_left(u8 noise_period, 
                     u8 volume):
    mixer[noise_a] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_a_volume(volume)
endfunc

func play_noise_right(u8 noise_period,
                      f8 env_shape,
                      u16 env_ramp_ms):
    mixer[noise_b] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_b_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_noise_right(u8 noise_period, 
                      u8 volume):
    mixer[noise_b] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_b_volume(volume)
endfunc


func play_noise_center(u8 noise_period,
                       f8 env_shape,
                       u16 env_ramp_ms):
    mixer[noise_c] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_c_env_mode()
    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_noise_center(u8 noise_period, 
                       u8 volume):
    mixer[noise_c] = 0
    _configure_mixer()
    set_noise_period(noise_period)
    set_channel_c_volume(volume)
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Complex sound playback

func play_complex_sound(f8 mixer_state, 
                        f8 env_shape,
                        u16 env_ramp_ms,
                        u16 period_a,
                        u16 period_b,
                        u16 period_c,
                        u8  period_noise
                        ):
    mixer = mixer_state
    _configure_mixer()

    set_channel_a_env_mode()
    set_channel_b_env_mode()
    set_channel_c_env_mode()

    set_channel_a_pitch(period_a)
    set_channel_b_pitch(period_b)
    set_channel_c_pitch(period_c)
    set_noise_period(period_noise)

    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Musical intervals and chords

func u16 get_major_third(u16 period):
    return (period / 5 ) * 4
endfunc

func u16 get_minor_third(u16 period):
    return (period / 4) * 3
endfunc

func u16 get_perfect_fifth(u16 period):
    return (period / 4) * 2
endfunc


func play_major_chord(u16 root_note,
                      f8 env_shape,
                      u16 env_ramp_ms):
    mixer = %00111000
    _configure_mixer()

    set_channel_c_pitch(root_note)
    set_channel_b_pitch(get_major_third(root_note))
    set_channel_a_pitch(get_perfect_fifth(root_note))

    set_channel_c_env_mode()
    set_channel_b_env_mode()
    set_channel_a_env_mode()

    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_major_chord(u16 root_note,
                       u8 volume):
    mixer = %00111000
    _configure_mixer()

    set_channel_c_pitch(root_note)
    set_channel_b_pitch(get_major_third(root_note))
    set_channel_a_pitch(get_perfect_fifth(root_note))

    set_channel_c_volume(volume)
    set_channel_b_volume(volume)
    set_channel_a_volume(volume)
endfunc

func play_minor_chord(u16 root_note,
                      f8 env_shape,
                      u16 env_ramp_ms):
    mixer = %00111000
    _configure_mixer()

    set_channel_c_pitch(root_note)
    set_channel_b_pitch(get_minor_third(root_note))
    set_channel_a_pitch(get_perfect_fifth(root_note))

    set_channel_c_env_mode()
    set_channel_b_env_mode()
    set_channel_a_env_mode()

    set_envelope_ramp_ms(env_ramp_ms)
    set_envelope_shape(env_shape)
    trigger_envelope()
endfunc

func play_minor_chord(u16 root_note,
                      u8 volume):
    mixer = %00111000
    _configure_mixer()

    set_channel_c_pitch(root_note)
    set_channel_b_pitch(get_minor_third(root_note))
    set_channel_a_pitch(get_perfect_fifth(root_note))

    set_channel_c_volume(volume)
    set_channel_b_volume(volume)
    set_channel_a_volume(volume)
endfunc