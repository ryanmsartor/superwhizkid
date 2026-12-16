; BIOS calls library for WhizLang


; $F012

func void _draw_glyph_run( u16 descriptor_address,
                           u8 destination_x_px,
                           u8 first_row,
                           u8 lcd_control
                        ):
    asm{
        lda low_byte(descriptor_address)
        sta $000
        lda high_byte(descriptor_address)
        sta $001
        ldx destination_x_px
        ldy first_row
        lda lcd_control
        sta $015
        jsr $F012
    }
endfunc

func void draw_glyph_run( arr u8 glyph_selectors,
                              u8 destination_x_px,
                              u8 first_row,
                              u8 lcd_control
                        ):
    alias u8 tile_count = length(glyph_selectors)
    asm{
        lda tile_count
        sta $200
        ldx #$00
        :
        lda glyph_selectors, x
        sta $201, x
        inx
        cpx $200
        bne :
    }
    _draw_glyph_run($200, destination_x_px, first_row, lcd_control)
endfunc

func void draw_repeated_glyph(
    u8 tile_count,
    u8 glyph_selector,
    u8 destination_x_px,
    u8 first_row,
    u8 lcd_control
):
    asm{
        lda #$01
        sta $200
        lda glyph_selector
        sta $201
    }
    for i in 0..tile_count:
        new_dest_x_px = destination_x_px + (i * 8)
        _draw_glyph_run($200, new_dest_x_px, first_row, lcd_control)
    done
endfunc