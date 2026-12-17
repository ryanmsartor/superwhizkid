; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;          LCD control library for WhizLang             ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;( LCDcon is a write-only 8-bit bitfield. The low nibble
    should be left alone, as its fields are all either 
    undefined or dangerous to use on real hardware.)

;( Various BIOS routines use $015 as a scratch space for
    for LCD control operations, so we do the same.)

const u16 LCD_CON_ADDR = $5001
const u16 LCD_CON_BUFFER_ADDR = $015

const u16 X_SCROLL_ADDR = $5002
const u16 Y_SCROLL_ADDR = $5003

const u16 X_POS_ADDR = $5004
const u16 Y_POS_ADDR = $5005

const u16 R_DAT_ADDR = $5006
const u16 W_DAT_ADDR = $5007

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; toggle LCDcon bit 5 for fixed window enable/disable

func void enable_fixed_window():
    asm(
        lda LCD_CON_BUFFER_ADDR
        ora #%00100000
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

func void disable_fixed_window():
    asm(
        lda LCD_CON_BUFFER_ADDR
        and #%11011111
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; toggle LCDcon bit 4 to swap VRAM planes 0 and 1, 
; inverting the two middle shades in the palette.

func void enable_swap_planes():
    asm(
        lda LCD_CON_BUFFER_ADDR
        ora #%00010000
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

func void disable_swap_planes():
    asm(
        lda LCD_CON_BUFFER_ADDR
        and #%11101111
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; toggle LCDcon bit 7 to blank or enable the display

func void enable_display_blank():
    asm(
        lda LCD_CON_BUFFER_ADDR
        ora #%10000000
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

func void disable_display_blank():
    asm(
        lda LCD_CON_BUFFER_ADDR
        and #%01111111
        sta LCD_CON_BUFFER_ADDR
        sta LCD_CON_ADDR
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; scroll the display by writing to $5002 and $5003

; X scrolling wraps the full width of the framebuffer
func void set_x_scroll(u8 x_scroll_value):
    asm(
        lda x_scroll_value
        sta X_SCROLL_ADDR
    )
endfunc

; Y scrolling wraps at 200 pixels. Callers should ensure
; the value is in range for best results.
func void set_y_scroll(u8 y_scroll_value):
    if y_scroll_value >= 200:
        y_scroll_value -= 200
    fi
    asm(
        lda y_scroll_value
        sta Y_SCROLL_ADDR
    )
endfunc

func void set_x_y_scroll(u8 x_scroll_value, u8 y_scroll_value):
    set_x_scroll(x_scroll_value)
    set_y_scroll(y_scroll_value)
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; read a byte from, or write a byte to, the framebuffer
; x and y pos are in pixels, but x is divided by 8 to get
; the byte offset in the framebuffer

func void _set_fb_x_pos(u8 _x_pos, 
                        b8 _bitplane
                      ):
    asm(
        lda _x_pos
        lsr a
        lsr a
        lsr a
        ldx _bitplane
        cpx #$00
        beq bitplane_is_0
        ora #$80            ; load the high bit for plane 1
    bitplane_is_0:          ; leave high bit empty for plane 0
        sta X_POS_ADDR
    )
endfunc

func void _set_fb_y_pos(u8 _y_pos):
    asm(
        lda _y_pos
        sta Y_POS_ADDR
    )
endfunc

func u8 read_framebuffer_byte( b8 bitplane, 
                               u8 x_pos, 
                               u8 y_pos
                            ):
    t u8 result
    _set_fb_x_pos(x_pos, bitplane)
    _set_fb_y_pos(y_pos)

    asm(
        lda R_DAT_ADDR
        sta result
    )
    return result
endfunc

func void write_framebuffer_byte(b8 bitplane, 
                                 u8 x_pos, 
                                 u8 y_pos, 
                                 u8 value
                                ):
    _set_fb_x_pos(x_pos, bitplane)
    _set_fb_y_pos(y_pos)

    asm(
        lda value
        sta W_DAT_ADDR
    )
endfunc
