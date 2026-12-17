; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;             Audio library for WhizLang                ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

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
const u16 ENV_SHAPE_CYCLE_ADDR = 0x400D

; internally, the AY controls pitch by writing a period
; split across 8-bit fine and 4-bit coarse registers.
; the noise register only uses 5 bits for the period.

; expects values from 0 to 4095 ($000 to $FFF)
func void _set_channel_a_period(u16 period):
    asm(
        lda period[lo]
        sta CHANNEL_A_TONE_FINE_ADDR
        lda period[hi]
        sta CHANNEL_A_TONE_COARSE_ADDR
    )
endfunc

func void _set_channel_b_period(u16 period):
    asm(
        lda period[lo]
        sta CHANNEL_B_TONE_FINE_ADDR
        lda period[hi]
        sta CHANNEL_B_TONE_COARSE_ADDR
    )
endfunc

func void _set_channel_c_period(u16 period):
    asm(
        lda period[lo]
        sta CHANNEL_C_TONE_FINE_ADDR
        lda period[hi]
        sta CHANNEL_C_TONE_COARSE_ADDR
    )
endfunc

; these expect values from 0 to 15 ($0 to $F) for the envelope/volume control.
func void _set_channel_a_volume(u8 volume):
    asm(
        lda volume
        sta CHANNEL_A_ENV_VOL_ADDR
    )
endfunc

func void _set_channel_b_volume(u8 volume):
    asm(
        lda volume
        sta CHANNEL_B_ENV_VOL_ADDR
    )
endfunc

func void _set_channel_c_volume(u8 volume):
    asm(
        lda volume
        sta CHANNEL_C_ENV_VOL_ADDR
    )
endfunc



; expects values from 0 to 31 ($00 to $1F)
func void _set_noise_period(u8 period):
    asm(
        lda period
        sta NOISE_PERIOD_ADDR
    )
endfunc

; low-active mixer configuration. only the low 6 bits 
; matter for our implementation. %00000000 = all enabled
;     noise|tone
;    xx CBA|CBA
func void _configure_mixer(f8 mixer_field):
    asm(
        lda mixer_field
        sta MIXER_ADDR
    )
endfunc