; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;          Text drawing library for WhizLang            ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F000 - draw_bios_logo()

;( This is used on some title screens, and writes a
    32x8-pixel area of the framebuffer, starting at pixel
    column 64 and framebuffer row 140, on both display
    planes. The artwork stamped comes from inside the BIOS
    itself, and for UMC and Bit BIOSes, it says {c}BIT. On
    the SWK BIOS, it says SWK*.
)

func void draw_bios_logo():
    asm(
        jsr $F000
    )
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F012 - display_text()

arr c8 _glyph_descriptor = [0]

func void _draw_glyph_run( u16 descriptor_address,
                           u8 dest_x,
                           u8 dest_y
                        ):
    asm(
        lda descriptor_address[lo]
        sta $000
        lda descriptor_address[hi]
        sta $001
        ldx dest_x
        ldy dest_y
        jsr $F012
    )
endfunc

; string version

func void display_text( str text,
                         u8 dest_x,
                         u8 dest_y
                     ):
    ; The length-prefixed str already has the F012 descriptor layout.
    t u8 len = text[len]
    t u8 dest_col = dest_x / 8

    if len == 0:
        return
    elif len > 32:
        return
    elif dest_col + len > 32:
        return
    fi

    _draw_glyph_run(@text, dest_x, dest_y)
endfunc

; single character version

func void display_text( c8 character,
                        u8 dest_x,
                        u8 dest_y
                     ):
    _glyph_descriptor[0] = character
    _draw_glyph_run(@_glyph_descriptor, dest_x, dest_y)
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F033 _format_score_for_display()


; This BIOS call outputs a 6-digit string with descriptor
; at RAM address $0A1, ready for consumption by $F012.
; Pass $FF for score_lo for 4 digit scores with spaces at
; the end. Leading zeroes are suppressed with spaces.

func void _format_score_for_display( u8 score_hi, u8 score_mid, u8 score_lo):
    asm(
        lda score_hi
        ldx score_mid
        ldy score_lo
        jsr $F033
    )
endfunc

func void _format_score_for_display( bcd24 score ):
    asm(
        lda score[hi]
        ldx score[mid]
        ldy score[lo]
        jsr $F033
    )
endfunc

const u16 SCORE_STR_ADDR = $0A1
func void display_score( bcd24 score, u8 dest_x, u8 dest_y ):
    _format_score_for_display( score )
    _draw_glyph_run( SCORE_STR_ADDR, dest_x, dest_y )
endfunc
