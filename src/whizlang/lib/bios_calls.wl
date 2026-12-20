; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;            BIOS calls library for WhizLang            ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u16 IRQ_WAIT_ADDR      = $00B
const u16 IRQ_COUNTER_HI     = $00E ; unused here
const u16 IRQ_COUNTER_HI_MID = $00F ; unused here
const u16 IRQ_COUNTER_LO_MID = $010
const u16 IRQ_COUNTER_LO     = $011
const u16 RANDOM_STATE_LO    = $012
const u16 RANDOM_STATE_HI    = $013

const u8 MAX_TEXT_LENGTH = 32
arr c8 _glyph_descriptor = [0]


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
; $F003, $F006, $F009 - wait_n_irqs()

; 72,900 master clocks per frame / 32,768 clocks per IRQ
; = 2.22473 IRQs per frame

; 32,768 master clocks / 4,433,000 clocks/second
; = ~ 0.007392 seconds per IRQ = ~ 7.392 ms per IRQ
; = ~ 135.3 IRQs per second

; 42 master clocks is approximately 0.00947 ms, 
; or 9.47 microseconds.


; wait for (at least) n IRQs, between 0 and 255.
; max wait time for this version is ~ 2 seconds
func void wait_n_irqs( u8 count ):

    if count == 0:  ; take the 42-clock ready path
        asm(
            lda #$FF
            sta IRQ_WAIT_ADDR
            jsr $F009
        )
        return
    fi

    while count > 0:
        if count > 24:
            asm(
                lda #$00
                sta IRQ_WAIT_ADDR
                jsr $F009
            )
            count -= 24
        else:
            asm(
                sec
                lda #$18
                sbc count
                sta IRQ_WAIT_ADDR
                jsr $F009
            )
            count = 0
        fi
    done
endfunc

; max wait time ~8 minutes lol
func void wait_n_irqs(u16 count):
    while count > 255:
        wait_n_irqs(255)
        count -= 255
    done
    wait_n_irqs(count[lo])
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F00C - clear_scrollable_area()

func void clear_scrollable_area():
    asm(
        lda $015
        and #%10111111 ; clear bit 6
        sta $015
        jsr $F00C
    )
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F00F - clear_background_map()

; F00F clears a fixed rectangle in VRAM plane 0:
; X: byte columns $00-$1E (0-30), corresponding to pixel columns 0-247.
; Y: VRAM rows $E6-$FE (230-254).
; 31 byte columns x 25 rows, or 775 bytes. 
; Byte column $1F and VRAM row $FF are untouched, so it 
; does not initialize every possible F027 background-map cell.

func void clear_background_map():
    asm(
        jsr $F00F
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F012 - display_text()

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
    elif len > MAX_TEXT_LENGTH:
        return
    elif dest_col + len > MAX_TEXT_LENGTH:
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
; F015 - draw_tile(), draw_sprite(), draw_bitmap()

;(
- start_x is in pixels; $F015 uses start_x >> 3 as the
    first byte column. start_y is the starting row.
- width is a pixel extent, converted to byte columns with
    width >> 3; height is a row count. A resulting zero
    column count--or a zero height--means 256 iterations,
    not an empty copy.
- Each plane's source is column-major, with columns x
    height bytes. The call overwrites both VRAM planes
    and uses the cached LCD-control value at $015.
)
func void _two_plane_bitmap_copy( u8 start_x,             ; X
                                  u8 start_y,             ; Y
                                  u8 width,               ; $01C
                                  u8 height,              ; $01D
                                  u16 plane_zero_pointer, ; $000-$001
                                  u16 plane_one_pointer   ; $002-$003
                             ):
    asm(
        ldx start_x
        ldy start_y
        lda width
        sta $01C
        lda height
        sta $01D
        lda plane_zero_pointer[lo]
        sta $000
        lda plane_zero_pointer[hi]
        sta $001
        lda plane_one_pointer[lo]
        sta $002
        lda plane_one_pointer[hi]
        sta $003
        jsr $F015
    )
endfunc

func void draw_tile ( tile graphic,
                        u8 start_x,
                        u8 start_y
                    ):
    _two_plane_bitmap_copy(start_x, 
                           start_y, 
                           8, 8, 
                           @graphic, 
                           @graphic + 8
    )
endfunc

func void draw_sprite( sprite graphic,
                       u8 start_x,
                       u8 start_y
                     ):
    _two_plane_bitmap_copy(start_x,
                           start_y,
                           16, 16,
                           @graphic,
                           @graphic + 32
    )
endfunc

func void draw_bitmap( bitmap graphic, 
                           u8 start_x, 
                           u8 start_y
                    ):
    t u16 plane_bytes = graphic[width][u16] / 8
    plane_bytes *= graphic[height][u16]
    _two_plane_bitmap_copy(start_x, start_y, graphic[width], graphic[height],
                           @graphic + 2, @graphic + 2 + plane_bytes)
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F018 - draw_tiles_from_command_stream()

; $000-$001: pointer to command stream
; $006-$009: tile bank bases (plane-0 and plane-1)

; data stream format:
;(
    row selector - 0 to 31. row is 8px high
    tile selector - 0 to 255. 0 is transparent
    run length - 1 to 32 columns. don't use 0.
    repeat tile selector and run length as needed for the row.
    $FF - end of row marker
    repeat for as many rows as needed
    $FE - end of command stream marker
)

; call set_compositor_bases() (sets bank bases) before using this.

func void draw_tiles_from_command_stream(u16 pointer):
    asm(
        lda pointer[lo]
        sta $000
        lda pointer[hi]
        sta $001
        jsr $F018
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F01B - draw_background_map_from_command_stream()

; likely intended to set up for the compositor.
; completely tears down the current map first, so not
; useful for mere updates of the background map.

; $000-$001: pointer to command stream

; clears rows $E6-$FE in VRAM plane 0 first, then uses 
; pointer to find the data stream.
; data stream format:
;(
    row offset from $E6. takes $00-$FD. row is 1px high.
    byte value - $00-$FE. $00 is NOT transparent
    run length - 1 to 32 columns. don't use 0.
    repeat tile selector and run length as needed for the row.
    $FF - end of row marker
    repeat for as many rows as needed
    $FE - end of command stream marker
)

func void draw_background_map_from_command_stream(u16 pointer):
    asm(
        lda $015
        and #%10111111  ; ensure LCD is in X increment mode
        sta $015
        lda pointer[lo]
        sta $000
        lda pointer[hi]
        sta $001
        jsr $F01B
    )
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F01E draw_tiles_from_literal_stream()

; $000-$001: pointer to literal stream
; $006-$009: tile bank bases (plane-0 and plane-1)

; data stream format:
;(
    row selector - pass 0-31 {=$00-$1F}. row is 8px high.
    tile selector - takes $00-$FE. $00 is transparent. 8px wide.
    repeat tile selectors as needed for the row.
    $FF - end of row marker
    repeat for as many rows as needed
    $FE - end of command stream marker
)

; each row starts at byte column 0 and writes both planes.
; call set_compositor_bases() (sets bank bases) before using this.

func void draw_tiles_from_literal_stream(u16 pointer):
    asm(
        lda pointer[lo]
        sta $000
        lda pointer[hi]
        sta $001
        jsr $F01E
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F021 - draw_background_map_from_literal_stream()

; likely intended to set up for the compositor.
; completely tears down the current map first, so not
; useful for mere updates of the background map.

; $000-$001: pointer to command stream

; clears rows $E6-$FE in VRAM plane 0 first, then uses 
; pointer to find the data stream.
; data stream format:
;(
    row offset from $E6. takes $00-$FF excluding $FE. row 1px high.
    literal byte - $00-$FE. $00 is NOT transparent
    repeat literal byte as needed for the row.
    $FF - end of row marker
    repeat for as many rows as needed
    $FE - end of command stream marker
)


func void draw_background_map_from_literal_stream(u16 pointer):
    asm(
        lda $015
        and #%10111111  ; ensure LCD is in X increment mode
        sta $015
        lda pointer[lo]
        sta $000
        lda pointer[hi]
        sta $001
        jsr $F021
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F024 - disable_all_compositor_records()

;( Sets two fields in each of the 16 F027 records to $FF:
    - record offset +2: current-object graphics selector
        $FF disables object drawing.
    - record offset +7: background-redraw gate
        $FF disables background redraw.
   The other six bytes in each record are left unchanged.
)

func void disable_all_compositor_records():
    asm(
        jsr $F024
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F027 - process_compositor_records()

;( F027 processes 16 records. Each record can independently
    enable a foreground draw {+2} and a background redraw 
    {+7}, so one call can perform up to 16 of each.
- Foreground position is +0/+1; its selector is +2. 
- Background position is +5/+6; its selector or
    selectors come from the plane-0 map at the position-
    derived map cells. The address for a given column/row's
    selector is `address = {row << 5} | column`
- Slots +3 and +4 are read, but do not have any impact on
    the outcome of the record processing. Whizlang has
    therefore reclaimed them as general allocatable RAM.
- Both kinds of selector use the same plane-0 and plane-1
    graphics bases in $0006-$0009, with tile data at 
    base + 8 x selector.
- Large foreground records use four sequential selectors 
    for their 2x2 image; small ones use one. Background 
    redraws use a 3x3 map patch for large records and 
    2x2 for small ones.`
- They are processed in passes: all background redraws 
    first, then all foreground draws.
)

;(                  Record layout for F027
    +-----------------------++-----------------------+
    | # |  Size | Addresses || # |  Size | Addresses |
    |---|-------|-----------||---|-------|-----------|
    | 0 | Large | $021-$028 || 0 | Small | $061-$068 |
    | 1 | Large | $029-$030 || 1 | Small | $069-$070 |
    | 2 | Large | $031-$038 || 2 | Small | $071-$078 |
    | 3 | Large | $039-$040 || 3 | Small | $079-$080 |
    | 4 | Large | $041-$048 || 4 | Small | $081-$088 |
    | 5 | Large | $049-$050 || 5 | Small | $089-$090 |
    | 6 | Large | $051-$058 || 6 | Small | $091-$098 |
    | 7 | Large | $059-$060 || 7 | Small | $099-$0A0 |
    +-----------------------++-----------------------+
)

const u16 COMPOSITOR_BASE_ZERO_LO = $006
const u16 COMPOSITOR_BASE_ZERO_HI = $007
const u16 COMPOSITOR_BASE_ONE_LO = $008
const u16 COMPOSITOR_BASE_ONE_HI = $009

; Set the shared plane bases used by all F027 records.
; pass any asset[p0] and asset[p1] to calibrate the compositor
; for all other assets in the same bank of graphics data.
func void set_compositor_bases( u16 plane_zero, u16 plane_one ):
    asm(
        lda plane_zero[lo]
        sta COMPOSITOR_BASE_ZERO_LO
        lda plane_zero[hi]
        sta COMPOSITOR_BASE_ZERO_HI
        lda plane_one[lo]
        sta COMPOSITOR_BASE_ONE_LO
        lda plane_one[hi]
        sta COMPOSITOR_BASE_ONE_HI
    )
endfunc

; index clamped from 0 to 7 in all the following.


func void composite_small_object( u8 index,
                             tile asset,
                               u8 x_pos,
                               u8 y_pos
                            ):
    if index >= 8:
        index = 7
    fi
    t u8 selector = asset[sel]
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda x_pos
        sta $0061,x
        lda y_pos
        sta $0062,x
        lda selector
        sta $0063,x
    )
endfunc

func void composite_large_object( u8 index,
                           sprite asset,
                               u8 x_pos,
                               u8 y_pos
                            ):
    if index >= 8:
        index = 7
    fi
    t u8 selector = asset[sel]
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda x_pos
        sta $0021,x
        lda y_pos
        sta $0022,x
        lda selector
        sta $0023,x
    )
endfunc

; only move objects once before each process_compositor_records()
; or else risk streaks
func void move_small_object( u8 index,
                             u8 x_pos,
                             u8 y_pos
                            ):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda $0061,x
        sta $0066,x
        lda $0062,x
        sta $0067,x
        lda x_pos
        sta $0061,x
        lda y_pos
        sta $0062,x
    )
endfunc

func void move_large_object( u8 index,
                             u8 x_pos,
                             u8 y_pos
                            ):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda $0021,x
        sta $0026,x
        lda $0022,x
        sta $0027,x
        lda x_pos
        sta $0021,x
        lda y_pos
        sta $0022,x
    )
endfunc

func void enable_small_object_bg_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$80
        sta $0068,x
    )
endfunc

func void enable_large_object_bg_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$80
        sta $0028,x
    )
endfunc

func void disable_small_object_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$FF
        sta $0063,x
    )
endfunc

func void disable_small_object_bg_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$FF
        sta $0068,x
    )
endfunc

func void disable_large_object_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$FF
        sta $0023,x
    )
endfunc

func void disable_large_object_bg_composition(u8 index):
    if index >= 8:
        index = 7
    fi
    asm(
        lda index
        asl
        asl
        asl
        tax
        lda #$FF
        sta $0028,x
    )
endfunc

; Redraw enabled backgrounds, then composite enabled objects.
; Call this to apply all pending compositor changes
func void process_compositor_records():
    asm(
        jsr $F027
    )
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; F02A, F02D - fill_area() & clear_fixed_window()

const u16 RECT_FILL_WIDTH_ADDR  = $01C
const u16 RECT_FILL_HEIGHT_ADDR = $01D

; width is rounded down to the nearest multiple of 8
; width of zero actually = 256 COLUMNS, not pixels
; height of 0 actually = 256 pixels

func void fill_area( f8 pattern,
                     b8 plane,
                     u8 start_x,
                     u8 start_y, 
                     u8 width, 
                     u8 height
                    ):
    asm(
        lda width
        sta RECT_FILL_WIDTH_ADDR
        lda height
        sta RECT_FILL_HEIGHT_ADDR
        ldx start_x
        ldy start_y
        lda plane
        cmp #$00
        bne :+
        lda pattern
        jsr $F02A
        jmp :++
        :
        lda pattern
        jsr $F02D
        :
    )
endfunc

func void clear_fixed_window():
    fill_area( $00, $00, 0, 208, 160, 16 )
    fill_area( $00, $01, 0, 208, 160, 16 )
endfunc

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
