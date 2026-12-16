;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;            BIOS calls library for WhizLang            ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u8 MAX_TEXT_LENGTH = 32
; Reserve $200-$220 for one descriptor width byte and 32 selector bytes.
const u16 STRING_BUFFER_WIDTH_ADDR = $200
const u16 STRING_BUFFER_START_ADDR = $201

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F012 - display_text()

func void _draw_glyph_run( u16 descriptor_address,
                           u8 dest_x,
                           u8 dest_y
                        ):
    u8 low = low_byte(descriptor_address)
    u8 high = high_byte(descriptor_address)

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
    ; Copy the length-prefixed str into the reserved F012 descriptor buffer.
    u8 len = length(text)
    u8 dest_col = dest_x / 8

    if len > MAX_TEXT_LENGTH:
        return
    elif len == 0:
        return
    elif dest_col + len > MAX_TEXT_LENGTH:
        return
    fi

    asm(
        lda len
        sta STRING_BUFFER_WIDTH_ADDR
    )
    for i in 0..len:
        c8 glyph = text[i]
        asm(
            lda glyph
            ldx i
            sta STRING_BUFFER_START_ADDR, x
        )
    done
    _draw_glyph_run(STRING_BUFFER_WIDTH_ADDR, dest_x, dest_y)
endfunc

; single character version

func void display_text( c8 glyph,
                        u8 dest_x,
                        u8 dest_y
                     ):
    asm(
        lda #$01
        sta STRING_BUFFER_WIDTH_ADDR
        lda glyph
        sta STRING_BUFFER_START_ADDR
    )
    _draw_glyph_run(STRING_BUFFER_WIDTH_ADDR, dest_x, dest_y)
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
