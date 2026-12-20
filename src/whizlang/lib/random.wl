; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;  Pseudorandom number generator library for WhizLang   ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u8 IRQ_COUNTER_LO_MID = $10
const u8 IRQ_COUNTER_LO     = $11
const u8 RANDOM_STATE_LO    = $12
const u8 RANDOM_STATE_HI    = $13

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F030 - pseudorandom number generator

; these functions advance the pseudorandom state, then
; return the next pseudorandom byte or word. To get those
; values without advancing the state, read RANDOM_STATE_LO
; and RANDOM_STATE_HI directly.

func void seed_pseudorandom_state( u16 seed ):
    asm(
        lda seed[lo]
        sta RANDOM_STATE_LO
        lda seed[hi]
        sta RANDOM_STATE_HI
    )
endfunc

func void seed_pseudorandom_state():
    asm(
        lda IRQ_COUNTER_LO
        sta RANDOM_STATE_LO
        lda IRQ_COUNTER_LO_MID
        sta RANDOM_STATE_HI
    )
endfunc

func u8 get_pseudorandom_byte():
    t u8 pseudorandom
    asm(
        jsr $F030
        sta pseudorandom
    )
    return pseudorandom
endfunc

func u16 get_pseudorandom_word():
    t u16 pseudorandom
    asm(
        jsr $F030
        sta pseudorandom[lo]
        lda RANDOM_STATE_HI
        sta pseudorandom[hi]
    )
    return pseudorandom
endfunc

