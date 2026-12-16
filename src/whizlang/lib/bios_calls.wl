;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;            BIOS calls library for WhizLang            ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u8 MAX_TEXT_LENGTH = 32
arr u8 _glyph_descriptor = [1, 0]

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F012 - display_text()

func void _draw_glyph_run( u16 descriptor_address,
                           u8 dest_x,
                           u8 dest_y
                        ):
    t u8 low = low_byte(descriptor_address)
    t u8 high = high_byte(descriptor_address)

    asm(
        lda low
        sta $000
        lda high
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
    t u8 len = length(text)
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

func void display_text( c8 glyph,
                        u8 dest_x,
                        u8 dest_y
                     ):
    _glyph_descriptor[0] = 1
    _glyph_descriptor[1] = glyph
    _draw_glyph_run(@_glyph_descriptor, dest_x, dest_y)
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
