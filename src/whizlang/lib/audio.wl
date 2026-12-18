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

f8 current_envelope = $00

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; internal channel period ( = pitch control) functions

; internally, the AY controls pitch by writing a period
; split across 8-bit fine and 4-bit coarse registers.
; the noise register only uses 5 bits for the period.

; expects values from 0 to 4095 ($000 to $FFF)
func void _set_channel_a_period(u16 period):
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

func void _set_channel_b_period(u16 period):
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

func void _set_channel_c_period(u16 period):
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
func void _set_envelope_period(u16 period):
    asm(
        lda period[lo]
        sta ENV_PERIOD_FINE_ADDR
        lda period[hi]
        sta ENV_PERIOD_COARSE_ADDR
    )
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
