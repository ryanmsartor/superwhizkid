;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;            BIOS calls library for WhizLang            ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

const u16 IRQ_COUNTER_ADDRESS = $00B

const u8 MAX_TEXT_LENGTH = 32
arr u8 _glyph_descriptor = [0]

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F003, $F006, $F009 - wait_n_irqs()

; wait for (at least) n IRQs, between 0 and 255.
func void wait_n_irqs( u8 count ):

    if count == 0:  ; take the 42-clock ready path
        asm(
            lda #$FF
            sta IRQ_COUNTER_ADDRESS
            jsr $F009
        )
        return
    fi

    while count > 0:
        if count > 24:
            asm(
                lda #$00
                sta IRQ_COUNTER_ADDRESS
                jsr $F009
            )
            count -= 24
        else:
            asm(
                sec
                lda #$18
                sbc count
                sta IRQ_COUNTER_ADDRESS
                jsr $F009
            )
            count = 0
        fi
    done
endfunc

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
