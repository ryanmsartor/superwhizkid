; Copyright (c) 2026 Ry
; Independently authored experimental Gamate firmware.
; SPDX-License-Identifier: GPL-2.0-or-later

.setcpu "6502"

; Hardware and cartridge addresses, as seen by the CPU (see docs/MEMORY_MAP.md).
AY_REGISTERS         = $4000 ; write-only; address bits 0-3 select the AY register
UART_RX_DATA         = $4800 ; completed link receive byte, read by the NMI wrapper

LCD_CONTROL          = $5001 ; bit 7 blank, 6 row increment, 5 window, 4 swap planes, 0 stop
LCD_SCROLL_X         = $5002
LCD_SCROLL_Y         = $5003
LCD_VRAM_ADDR_LO     = $5004 ; bit 7 selects the plane, bits 0-4 are VRAM address bits 0-4
LCD_VRAM_ADDR_HI     = $5005 ; VRAM address bits 5-12
LCD_VRAM_READ        = $5006 ; auto-increments the VRAM address
LCD_VRAM_WRITE       = $5007 ; auto-increments the VRAM address

CART_PROTECTION_PORT = $6000 ; bit-serial handshake; reads as cartridge ROM once unlocked
CART_CHECKSUM_LO     = $6000 ; cartridge header, ROM offset 0
CART_CHECKSUM_HI     = $6001
CART_IDENTITY        = $6005 ; "COPYRIGHT BIT CORPORATION" string
CART_ENTRY           = $6020 ; cartridge start vector
CART_NMI_CALLBACK    = $6023 ; called from the NMI wrapper while CALLBACK_ENABLE is nonzero
CART_IRQ_CALLBACK    = $6026 ; called from the IRQ wrapper while CALLBACK_ENABLE is nonzero

; Cartridge-visible low RAM and persistent BIOS state (see docs/MEMORY_MAP.md).
PROTECTION_REPLY     = $004 ; accepted serial protection reply ($47)
UART_RX_BYTE         = $00A ; completed UART byte copied by the NMI wrapper
WAIT_COUNTER         = $00B ; incremented by IRQ; consumed by the wait services
CALLBACK_ENABLE      = $00C ; zero suppresses cartridge NMI/IRQ callbacks
IRQ_COUNTER_31_24    = $00E ; big-endian 32-bit periodic-IRQ counter
IRQ_COUNTER_23_16    = $00F
IRQ_COUNTER_15_8     = $010
IRQ_COUNTER_7_0      = $011

RANDOM_STATE_LO      = $012 ; little-endian 16-bit pseudorandom state
RANDOM_STATE_HI      = $013
RANDOM_FEEDBACK      = $014 ; temporary feedback bit in bit 7

LCD_CONTROL_BASE     = $015 ; caller-owned base value used by BIOS drawing services

CHECKSUM_WORK_LO     = $0E0 ; cartridge checksum retained from successful validation
CHECKSUM_WORK_HI     = $0E1
CHECKSUM_COPY_LO     = $0E5
CHECKSUM_COPY_HI     = $0E6

.segment "TABLE"
	jmp draw_startup_art        ; $F000
	jmp wait_8_irqs             ; $F003
	jmp wait_counter            ; $F006
	jmp wait_24_irqs            ; $F009
	jmp clear_display           ; $F00C
	jmp clear_fixed_rectangle   ; $F00F
	jmp draw_glyph_run          ; $F012
	jmp copy_bitmap             ; $F015
	jmp draw_pair_stream        ; $F018
	jmp draw_row_runs           ; $F01B
	jmp draw_tile_stream        ; $F01E
	jmp draw_row_literals       ; $F021
	jmp initialize_records      ; $F024
	jmp composite_objects       ; $F027
	jmp fill_rectangle          ; $F02A
	jmp fill_rectangle_plane1   ; $F02D
	jmp next_random             ; $F030
	jmp format_digits           ; $F033

.segment "TRAPS"
unsupported:
	jmp unsupported
bad_protection:
	jmp bad_protection
bad_identity:
	jmp bad_identity
bad_checksum:
	jmp bad_checksum

.segment "CODE"
reset:
	sei
	cld
	ldx #$FF
	txs

	lda #$FF
	ldx #$00
@fill_ram:
	sta $0000,x
	sta $0100,x
	sta $0200,x
	sta $0300,x
	inx
	bne @fill_ram
	lda #$00
	ldx #$1F
@clear_low_ram:
	sta $0000,x
	dex
	bpl @clear_low_ram

	ldx #$00
@send_byte:
	lda protection_identifier,x
	sta $00
	ldy #$08
@send_bit:
	asl $00
	lda #$00
	rol a
	asl a
	asl a
	sta CART_PROTECTION_PORT
	dey
	bne @send_bit
	sta CART_PROTECTION_PORT
	inx
	cpx #$0F
	bne @send_byte

	lda #$00
	sta $04
	ldy #$08
@receive_bit:
	lda CART_PROTECTION_PORT
	lsr a
	lsr a
	rol $04
	dey
	bne @receive_bit
	lda $04
	cmp #$47
	beq :+
	jmp bad_protection
:
	ldx #$18
@check_identity:
	lda CART_IDENTITY,x
	cmp cartridge_identity,x
	beq :+
	jmp bad_identity
:
	dex
	bpl @check_identity

	lda #$00
	sta $00
	sta $01
	; $02 is still zero from the low-RAM clear.
	lda #$70
	sta $03
	ldy #$00
@checksum_byte:
	lda ($02),y
	clc
	adc $00
	sta $00
	; Propagate carry without a cartridge-dependent branch.
	lda $01
	adc #$00
	sta $01
	iny
	bne @checksum_byte
	inc $03
	lda $03
	cmp #$80
	bne @checksum_byte
	lda $00
	cmp CART_CHECKSUM_LO
	beq :+
	jmp bad_checksum
:
	lda $01
	cmp CART_CHECKSUM_HI
	beq :+
	jmp bad_checksum
:
	lda CART_CHECKSUM_LO
	sta CHECKSUM_WORK_LO
	sta CHECKSUM_COPY_LO
	lda CART_CHECKSUM_HI
	sta CHECKSUM_WORK_HI
	sta CHECKSUM_COPY_HI

	lda #$00
	sta CALLBACK_ENABLE
	sta WAIT_COUNTER
	ldx #$0F
@clear_ay:
	sta AY_REGISTERS,x
	dex
	bpl @clear_ay
	lda #$5F
	sta LCD_SCROLL_Y
	jsr draw_startup_art
	cli
	jsr animate_logo

	lda #$00
	sta WAIT_COUNTER
	jsr wait_24_irqs

	lda #$00
	sta LCD_CONTROL
	jsr clear_plane
	lda #$80
	sei
	jsr clear_plane
	jsr draw_startup_art

	lda #$00
	ldx #$1F
@initialize_low_ram:
	sta $0000,x
	dex
	bpl @initialize_low_ram
	sta $21
	lda #$FF
	sta $20
	lda #$00
	sta LCD_SCROLL_X
	lda #$47
	sta PROTECTION_REPLY
	lda #$FF
	ldx #$05
@initialize_sentinels:
	sta $0000,x
	inx
	cpx #$0B
	bne @initialize_sentinels
	lda #$03
	sta IRQ_COUNTER_15_8
	lda #$94
	sta IRQ_COUNTER_7_0
	lda #$8A
	sta RANDOM_STATE_LO
	lda #$35
	sta RANDOM_STATE_HI
	lda #$40
	sta LCD_CONTROL
	lda #$8E
	sta LCD_VRAM_ADDR_LO
	lda #$C6
	sta LCD_VRAM_ADDR_HI
	jmp finalize_boot

animate_logo:
	ldx #$24
@wait_block:
	jsr wait_24_irqs
	dex
	bne @wait_block
	jsr wait_19_irqs
	rts

clear_plane:
	sta LCD_VRAM_ADDR_LO
	lda #$00
	sta LCD_VRAM_ADDR_HI
	ldx #$20
	ldy #$00
@byte:
	sta LCD_VRAM_WRITE
	iny
	bne @byte
	dex
	bne @byte
	rts

; Use the reserved gaps without moving calibrated service addresses.
f018_column_middle:
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	nop
	lda ($02),y
	cmp $1B
	sta LCD_VRAM_WRITE
	iny
	nop
	cmp $1B
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	nop
	jmp f018_column_tail
copy_object_record_last:
	lda a:$0021,x
	sta $0307
	inx
	rts
	.res $24 - (* - f018_column_middle), $EA

nmi:
	pha
	lda UART_RX_DATA
	sta UART_RX_BYTE
	lda CALLBACK_ENABLE
	beq :+
	jsr CART_NMI_CALLBACK
:
	pla
	rti

wait_8_irqs:
	lda WAIT_COUNTER
	cmp #$08
	bcc wait_8_irqs
	lda #$00
	sta WAIT_COUNTER
	rts

wait_24_irqs:
	lda WAIT_COUNTER
	cmp #$18
	bcc wait_24_irqs
	lda #$00
	sta WAIT_COUNTER
	rts

wait_19_irqs:
	lda WAIT_COUNTER
	cmp #$13
	bcc wait_19_irqs
	lda #$00
	sta WAIT_COUNTER
	sec
	rts

wait_counter:
	lda WAIT_COUNTER
	cmp #$05
	bcc wait_counter
	lda #$00
	sta WAIT_COUNTER
	rts

; Advances RANDOM_STATE_HI:RANDOM_STATE_LO; zero is repaired to $FFFF before the transition.
next_random:
	lda RANDOM_STATE_LO
	ora RANDOM_STATE_HI
	bne @nonzero
	lda #$FF
	sta RANDOM_STATE_LO
	sta RANDOM_STATE_HI
	lda #$00
	sta RANDOM_FEEDBACK
	lda RANDOM_STATE_HI
	and #$04
	beq @zero_finish
	lda #$80
	sta RANDOM_FEEDBACK
@zero_finish:
	.repeat 10
	nop
	.endrepeat
	bne @calculated
@nonzero:
	lda #$00
	sta RANDOM_FEEDBACK
	lda RANDOM_STATE_HI
	and #$04
	bne @bit4
	.repeat 12
	nop
	.endrepeat
	beq @calculated
@bit4:
	lda #$80
	sta RANDOM_FEEDBACK
	.repeat 9
	nop
	.endrepeat
	bne @calculated
@calculated:
	lda RANDOM_STATE_LO
	asl a
	asl a
	asl a
	eor RANDOM_FEEDBACK
	asl a
	rol RANDOM_STATE_LO
	rol RANDOM_STATE_HI
	lda RANDOM_STATE_LO
	nop                         ; match the measured uninterrupted service duration
	rts

; Formats six packed nibbles from A, X and Y as a length-prefixed string at $A1-$A7.
format_digits:
	pha
	lsr a
	lsr a
	lsr a
	lsr a
	ora #$30
	sta $A2
	pla
	and #$0F
	ora #$30
	sta $A3
	txa
	lsr a
	lsr a
	lsr a
	lsr a
	ora #$30
	sta $A4
	txa
	and #$0F
	ora #$30
	sta $A5
	cpy #$FF
	bne @digits
	lda #$20
	sta $A6
	sta $A7
	.repeat 2
	nop
	.endrepeat
	bne @blank
@digits:
	tya
	lsr a
	lsr a
	lsr a
	lsr a
	ora #$30
	sta $A6
	tya
	and #$0F
	ora #$30
	sta $A7
	.repeat 3
	nop
	.endrepeat
@blank:
	ldy #$00
@scan:
	lda $00A2,y
	cmp #$30
	bne @done
	lda #$20
	sta $00A2,y
	iny
	cpy #$05
	bne @scan
@done:
	lda #$06
	sta $A1
	rts

initialize_records:
	ldx #$00
@record:
	lda #$FF
	sta $23,x
	sta $28,x
	txa
	clc
	adc #$08
	tax
	cpx #$80
	bne @record
	ldx #$00
	ldy #$80
	lda #$80
	bit overflow_flag
	clc
	.repeat 11
	nop
	.endrepeat
	rts

clear_display:
	lda LCD_CONTROL_BASE
	ora #$80
	sta LCD_CONTROL
	lda #$00
	sta $1E
	jsr clear_display_plane
	lda #$80
	sta $1E
	jsr clear_display_plane
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	rts

clear_display_plane:
	ldy #$00
@row:
	lda $1E
	sta LCD_VRAM_ADDR_LO
	sty LCD_VRAM_ADDR_HI
	ldx #$20
	lda #$00
@column:
	sta LCD_VRAM_WRITE
	dex
	bne @column
	iny
	cpy #$C8
	bne @row
	rts

	; Unexecuted padding places the whole copy routine inside one page so taken branches stay short.
	.repeat 4
	nop
	.endrepeat
; Copies a rectangle into both planes. A, N/Z/C, `$00`-`$01` and the `$18`-`$1F` scratch bytes are
; not part of the retained return contract; X, Y, V, I and D are exact. Nothing here executes ADC,
; SBC or BIT, so V, I and D pass through unchanged. Entry X is kept in `$1E`.
;
; One loop serves both planes. Y runs continuously over each plane's source (`$00`-`$01` is the
; base, with the page byte advanced when Y wraps), which gives the observed indexed page-crossing
; reads and returns Y = columns*rows modulo 256. Bit 7 of `$18` (the running destination column)
; is clear after the first pass (at most 62) and set after the second.
copy_bitmap:
	nop
	nop
	stx $01E
	txa
	lsr a
	lsr a
	lsr a
	sta $01F
	sta $018
	sty $019
	lda $01E
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	ldy #$02
@control_delay:
	dey
	bne @control_delay
	lda a:$001C
	lsr a
	lsr a
	lsr a
	sta $01C
	sta $01A
	; Carry marks the first plane; the transition clears it for the final return.
	sec
copy_bitmap_column:
	lda $018
	sta LCD_VRAM_ADDR_LO
	lda $019
	sta LCD_VRAM_ADDR_HI
	ldx a:$001D
	beq copy_bitmap_256_dispatch
@row:
	lda ($00),y
	sta LCD_VRAM_WRITE
	iny
	bne :+
	inc $001
:
	dex
	bne @row
	inc a:$0018
	dec $01A
	bne copy_bitmap_column
	bcs copy_bitmap_second_plane
copy_bitmap_finish:
	ldx $01E
	rts
copy_bitmap_second_plane:
	clc
	nop
	nop
	lda $002
	sta $000
	lda $003
	sta $001
	lda $01F
	ora #$80
	sta $018
	lda $01C
	sta $01A
	ldy #$00
	bpl copy_bitmap_column
copy_bitmap_256_dispatch:
	jmp copy_bitmap_256
object_record_delay:
	; Called cost: 49 CPU cycles; active records spend this fixed work after capture.
	ldy #$06
@loop:
	dey
	bne @loop
	bit $00
object_short_delay:
	bit $00
object_delay_return:
	rts
small_source_entry:
	jsr object_record_delay
	nop
	jmp prepare_small_object_source
; Keep the page loop and its exit branch in the same page.
large_tile_finish_jump:
	jmp large_tile_finish
	.res 20 - (* - object_record_delay), $EA

clear_fixed_rectangle:
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda #$00
	sta a:$00A8
	sta $1A
	lda #$1F
	sta $18
	lda #$E6
	sta $19
	lda #$FF
	sta $1C
	lda #$19
	sta $1D
	ldx #$00
	; Move fixed delay ahead of the clear while keeping its total duration.
	jsr object_scan_delay
@column:
	lda #$E6
	sta LCD_VRAM_ADDR_HI
	txa
	sta LCD_VRAM_ADDR_LO
	ldy #25
	lda #$00
@row:
	dey
	sta LCD_VRAM_WRITE
	bne @row
	inx
	; Match the measured cost between successive columns.
	pha
	pla
	cpx #31
	bne @column
	jmp fixed_rectangle_after_pad
; Y holds the source page and X holds selector >> 5. Each group adds 16 CPU cycles.
large_tile_page_loop:
	beq @done
@increment:
	iny
	pha
	pla
	nop
	dex
	bne @increment
	nop
@done:
	beq large_tile_finish_jump  ; X is zero on either exit.
fixed_rectangle_after_pad:
fixed_rectangle_space:
	; Keep the measured duration and V while matching the row/column port sequence.
	ldy #$02
@delay:
	dey
	bne @delay
	lda #$00
	tax
	tay
	sec
	rts

copy_object_record:
	; Split the unrolled copy across reserved gaps without moving calibrated services.
	bit $00
	.repeat 4, byte
	lda a:$0021,x
	sta $0300 + byte
	inx
	.endrepeat
	jmp copy_object_record_middle
object_scan_delay:
	pha
	pla
	nop
	rts
	.res 37 - (* - copy_object_record), $EA

.macro BACKGROUND_COLUMN name, large
.proc name
; The final-row comparison leaves carry set for column and plane arithmetic.
row:
	sty LCD_VRAM_ADDR_HI
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $0308,x
	inx
	iny
	.if large
	; Place the existing padding before the stack pair to align capture IRQ phase.
	nop
	pha
	pla
	.else
	bit $00
	nop
	.endif
	cpy $18
	beq last
	lda $02
	jmp row
last:
	lda $02
	nop
	sty LCD_VRAM_ADDR_HI
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $0308,x
	inx
	iny
	.if large
	nop
	nop
	.endif
	lda $02
	rts
.endproc
.endmacro

BACKGROUND_COLUMN capture_large_column, 1
BACKGROUND_COLUMN capture_small_column, 0

capture_small_plane:
	jsr capture_small_column
	inc $02
	ldy $19
	lda $02
	jsr capture_small_column
	lda $00
	bne @done
	inc $00
	lda $02
	sbc #$01
	ora #$80
	sta $02
	ldx #$30
	ldy $19
	pha
	pla
	nop
	jmp capture_small_plane
@done:
	rts

finish_composite_timing:
	; Large objects spend their remaining fixed source cost before the LCD row loop.
	ldx #$12
	lda $1C
	cmp #$10
	bne @small
	nop
	nop
	lda $1B
	beq @loop
	ldx #$0B
	bne @loop
@small:
	ldx #$0D
	nop
	nop
@loop:
	dex
	bne @loop
	rts
large_tile_group_end:
	lsr a
	tax
	jmp large_tile_page_loop
	.res 211 - (* - fixed_rectangle_space), $EA

draw_startup_art:
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	ldx #$F8
@column:
	txa
	and #$03
	bne :+
	tay
:
	ora #$08
	cpx #$FC
	bcc :+
	ora #$80
:
	sta LCD_VRAM_ADDR_LO
	lda #$8C
	sta LCD_VRAM_ADDR_HI
@row:
	lda startup_art,y
	sta LCD_VRAM_WRITE
	iny
	tya
	and #$07
	bne @row
	inx
	bne @column
	jsr startup_art_delay
	lda #$38
	ldx #$40
	ldy #$20
	bit zero_flag
	clc
	rts

draw_glyph_run:
	txa
	lsr a
	lsr a
	lsr a
	ora #$80
	sta $1A
	sty $1B
	ldy #$00
	lda ($00),y
	pha
	iny
@tile:
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $1A
	sta LCD_VRAM_ADDR_LO
	lda $1B
	sta LCD_VRAM_ADDR_HI
	lda ($00),y
	tax
	tya
	pha
	cpx #$41
	bcs @later_group
	lda #$21
	sta $18
	lda #$60
	sta $19
	cpx #$21
	bcs @first_group_index
	; Selector-specific delays match the measured uninterrupted tile costs.
	cpx #$20
	beq @space
	lda $18
	nop
	nop
@space:
	jsr @delay
	nop
	nop
	lda #$08
	bne @glyph_index
@first_group_index:
	clv
	jsr @delay
	.repeat 5
	nop
	.endrepeat
	txa
	sec
	sbc #$2E
	jmp @scale_index
@later_group:
	cpx #$61
	bcs @last_group
	lda #$79
	sta $18
	lda #$60
	; Preserve the selector-family duration while advancing its first data write.
	sta a:$0019
	txa
	asl a
	asl a
	asl a
	tay
	bne :+
	inc $19
	nop
	nop
:
	; Pair the first four rows to approach the measured 30/32-clock cadence.
	ldx #$02
@middle_rows:
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	bit $18
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	dex
	bne @middle_rows
	nop
	nop
	clv
	jmp @last_four

@last_group:
	; In binary mode, adding -97 overflows exactly for selectors $80-$E0.
	txa
	clc
	adc #$9F
	cmp $18
	nop
	nop
	nop
@last_overflow_done:
	lda #$49
	sta $18
	lda #$61
	sta $19
@indexed_group:
	txa
@scale_index:
	asl a
	asl a
	asl a
@glyph_index:
	tay
	bne :+
	inc $19
	nop
	nop
:
	nop
	nop
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
@last_four:
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	iny
	lda ($18),y
	sta LCD_VRAM_WRITE
	tya
	and #$F8
	sta $18
	pla
	tay
	inc $1A
	tsx
	inx
	tya
	cmp $0100,x
	bne @continue
	ldx $18
	pla
@delay:
	rts
@continue:
	nop
	nop
	iny
	jmp @tile

	.res $F0 - (* - draw_glyph_run), $EA
tile_stream_start:
copy_object_record_penultimate:
	lda a:$0021,x
	sta $0306
	inx
	jmp copy_object_record_last
f01e_return:
	rts
f01e_skip_advance:
	; Preserve the selector-read clock while spanning the measured IRQ edge.
	iny
	jmp (f01e_skip_vector)
	.res 15 - (* - copy_object_record_penultimate), $EA
draw_tile_stream:
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $01
	sta $1E
	ldy #$00
	sty $1F
@row:
	lda ($00),y
	cmp #$FE
@terminator_branch:
	bne @row_body
	cmp $1F
@return_branch:
	beq f01e_return
	.assert .hibyte(@return_branch + 2) = .hibyte(f01e_return), lderror, "F01E return branch must stay within a page"
	sta $1F
	lda $1E
	sta $01
	ldy #$00
	jmp @row
@row_body:
	.assert .hibyte(@terminator_branch + 2) = .hibyte(@row_body), lderror, "F01E row branch must stay within a page"
	.assert .hibyte(@terminator_branch + 2) = .hibyte(tile_stream_start), lderror, "F01E wrapper space must stay on the branch page"
	.assert .hibyte(tile_stream_start) = .hibyte(tile_stream_start + 14), lderror, "F01E wrapper space must not cross a page"
	sta $19
	lda $1F
	; Convert marker 0/$FE to column 0/$80 with equal timing for both passes.
	asl a
	lda #$00
	ror a
	sta $18
@next_tile:
	iny
@next_tile_test:
	bne @tile
	inc $01
@tile:
	lda ($00),y
	cmp #$FF
	beq @end_row
	sta $1A
	tya
	pha
	lda $1F
	and #$02
	tay
	lda $06,y
	sta $02
	lda $07,y
	sta $03
	lda $1A
	lsr a
	lsr a
	lsr a
	lsr a
	lsr a
	tay
	beq :+
	clv
@page:
	; Keep the measured group duration and expose the earlier IRQ boundaries.
	.repeat 3
	nop
	.endrepeat
	inc $03
	dey
	bne @page
:
	lda $1A
	beq @skip_tile
	asl a
	asl a
	asl a
	sta $1A
	; The absolute load balances the shorter scratch store after the writes.
	lda a:$0018
	sta LCD_VRAM_ADDR_LO
	lda $19
	asl a
	asl a
	asl a
	sta LCD_VRAM_ADDR_HI
	ldy $1A
	ldx #$08
@tile_row:
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	dex
	bne @tile_row
	; The opaque row loop leaves X zero.
	stx $1B
	pla
	tay
	ldx #$FF
	inc $18
	; Opaque tiles retain the former selector cadence after restoring stream Y.
	cmp $00
	nop
	pha
	pla
	nop
@tile_done:
	nop
	jmp @next_tile
@skip_tile:
	nop
	lda #$01
	sta $1B
	lda $18
	clc
	adc #$01
	sta $18
	pla
	tay
	jmp f01e_skip_advance
@end_row:
	; Pay back row setup cycles after the last selector.
	pha
	pla
	nop
	nop
	iny
	bne :+
	inc $01
:
	.repeat 3
	nop
	.endrepeat
	jmp @row
	.assert @next_tile_test - @row = $20, error, "F01E selector test offset changed"
tile_stream_row = @row
f01e_next_tile_test = tile_stream_row + $20

	.res $C4 - (* - tile_stream_start), $EA
; Two-pass row stream of (tile, count) pairs; tile zero advances the column by count.
f018_return:
	ldx $1E
	rts
draw_pair_stream:
	; Save caller state before setting LCD control.
	stx $1E
	lda $01
	pha
	ldx #$00
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	ldy #$00
f018_row_first:
	lda ($00),y
	cmp #$FE
	bne f018_first_ordinary
	; Restore the stream page and pay the first pass's deferred entry delay.
	pla
	sta a:$0001
	ldx #$02
	ldy #$00
	.repeat 2
	nop
	.endrepeat
	jmp f018_row_second
	.res 1, $EA
f018_first_ordinary:
	; First-plane dispatch is two cycles shorter per row.
	bne f018_row_body
f018_row_second:
	lda ($00),y
	cmp #$FE
	beq f018_return
	; Return those two cycles per row on the second plane.
	nop
f018_row_body:
	sta $19
	txa
	; X is 0 or 2. Move its plane bit into the high bit of the LCD column.
	lsr a
	lsr a
	ror a
	sta $18
f018_pair:
	iny
	bne :+
	inc $01
:
	lda ($00),y
	cmp #$FF
	bne @pair_body
	; Match the row duration after emitting its columns.
	.repeat 7
	nop
	.endrepeat
	iny
	bne :+
	inc $01
:
	txa
	beq f018_row_first
	jmp f018_row_second
@pair_body:
	sta $1A
	iny
	bne :+
	inc $01
:
	lda ($00),y
	sta $1B
	lda $1A
	bne f018_opaque_pointer
	jsr point_tile_ready
	.repeat 10
	nop
	.endrepeat
	cmp a:$001B
	lda $18
	clc
	adc $1B
	sta $18
	jmp f018_pair
f018_opaque_pointer:
	jmp f018_opaque_setup
	.repeat 4
	nop
	.endrepeat
f018_opaque_tile_ready:
	sta $1A
	tya
	pha
f018_repeat:
	lda $18
	sta LCD_VRAM_ADDR_LO
	lda $19
	asl a
	asl a
	asl a
	sta LCD_VRAM_ADDR_HI
	ldy $1A
	; Advance the fifth row's fetch, retaining all eight LCD write phases and the other fetch phases.
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	.repeat 2
	nop
	cmp $1B
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	.endrepeat
	nop
	jmp f018_column_middle
f018_column_tail:
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	; Match the measured IRQ boundary between the seventh and eighth writes.
	; The comparison and padding retain their combined cost and the next fetch phase.
	cmp $1B
	nop
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	nop
	nop
	; Clear X after the writes for this column.
	ldx #$00
	inc $18
	dec $1B
	bne f018_repeat
	stx $1B
	; Keep the count read and result bookkeeping after the tile's final column.
	ldx $1B
	pla
	tay
	lda #$FF
	sta $1E
	ldx $1F
	jmp f018_pair

; Clears plane-0 rows $E6-$FE, then decodes (value, count) runs on rows relative to $E6.
draw_row_runs:
	; Align the port-write timeline with the authentic service; the epilogue needs no register setup.
	nop
	lda LCD_CONTROL_BASE
	sta LCD_CONTROL
	ldy #$E6
@clear_row:
	sty LCD_VRAM_ADDR_HI
	lda #$00
	ldx #$20
	sta LCD_VRAM_ADDR_LO
@clear:
	sta LCD_VRAM_WRITE
	dex
	bne @clear
	iny
	cpy #$FF
	bne @clear_row
	ldy #$00
@offset:
	lda ($00),y
	cmp #$FE
	beq @end
	clc
	adc #$E6
	sta LCD_VRAM_ADDR_HI
	lda #$00
	sta LCD_VRAM_ADDR_LO
@value:
	; Every row and every completed pair passes here once.
	jsr f01b_pair_delay
	iny
	bne :+
	inc $01
:
	lda ($00),y
	cmp #$FF
	beq @escape
	sta $1A
	iny
	bne :+
	inc $01
:
	lda ($00),y
	tax
	lda $1A
@run:
	sta LCD_VRAM_WRITE
	dex
	bne @run
	jmp @value
@escape:
	iny
	bne :+
	inc $01
:
	jmp @offset
@end:
	; The terminator compare already leaves A=$FE with Z/C set, and every loop exits with X=0.
	rts
	; Unexecuted padding keeps the following services at fixed addresses.
	nop
	nop

; Clears plane-0 rows $E6-$FE, then writes literal stream bytes on absolute row offsets.
draw_row_literals:
	; Keep the clear-loop entry timing while avoiding a saved status byte.
	nop
	lda a:LCD_CONTROL_BASE
	sta LCD_CONTROL
	ldy #$E6
@clear_row:
	sty LCD_VRAM_ADDR_HI
	lda #$00
	sta LCD_VRAM_ADDR_LO
	ldx #$20
@clear:
	sta LCD_VRAM_WRITE
	dex
	bne @clear
	iny
	cpy #$FF
	bne @clear_row
	ldy #$00
@offset:
	lda ($00),y
	cmp #$FE
	bne @row
	; The clear loop leaves X zero unless an interrupt callback changes it afterward.
	rts
@row:
	; Balance the taken row branch without delaying the terminator.
	.repeat 4
	nop
	.endrepeat
	jmp :+
:
	clc
	adc #$E6
	sta LCD_VRAM_ADDR_HI
	lda #$00
	sta LCD_VRAM_ADDR_LO
@next_index:
	iny
	bne :+
	inc $01
:
@value:
	lda ($00),y
	.repeat 6
	nop
	.endrepeat
	cmp #$FF
	beq @escape
	sta LCD_VRAM_WRITE
	jmp @next_index
@escape:
	iny
	bne :+
	inc $01
:
	jmp @offset
	.res $5B - (* - draw_row_literals), $EA

; Independently drawn, column-major 32x8 SWK mark, used for both LCD planes.
startup_art:
	.byte $3C, $42, $40, $3C, $02, $42, $3C, $00
	.byte $42, $42, $42, $5A, $5A, $66, $42, $00
	.byte $42, $44, $48, $70, $48, $44, $42, $00
	.byte $00, $18, $5A, $3C, $3C, $5A, $18, $00
f01e_skip_vector:
	.word f01e_next_tile_test
	.assert .lobyte(f01e_skip_vector) <> $FF, lderror, "F01E jump vector must stay within a page"

; Use the gap before the compositor's page alignment for the object fetch entry.
large_tile_high:
	ldy $07,x
	lda $1A
	jmp large_tile_group

.segment "BITMAP_256"

; The zero row count copies one complete 256-byte source page per destination byte column.
copy_bitmap_256:
	lda ($00),y
	sta LCD_VRAM_WRITE
	iny
	bne copy_bitmap_256_count
	inc $001
copy_bitmap_256_tail:
	inc $018
	dec $01A
	bne copy_bitmap_256_column
	; The ordinary entry establishes the same first/final-plane marker for this helper.
	bcs copy_bitmap_256_second
	ldx a:$001E
	rts
copy_bitmap_256_second:
	clc
	lda $002
	sta $000
	lda $003
	sta $001
	lda $01F
	ora #$80
	sta $018
	lda $01C
	sta $01A
	ldy #$00
	bpl copy_bitmap_256_column
copy_bitmap_256_column:
	lda $018
	sta LCD_VRAM_ADDR_LO
	lda $019
	sta LCD_VRAM_ADDR_HI
	ldx #$00
	ldy #$00
	jmp copy_bitmap_256
copy_bitmap_256_count:
	dex
	bne copy_bitmap_256
	jmp copy_bitmap_256_tail
startup_art_delay:
	ldy #$37
@timing:
	dey
	bne @timing
	nop
	rts

.segment "COMPOSITOR"

; Selects graphics tile A from the base at $06,X; returns its low index and sets $02-$03 and $1A.
; Uses INC rather than ADC so V, D and the stored B bit are untouched; C is changed.
point_tile:
	sta $1A
point_tile_ready:
	lda $06,x
	sta $02
	lda $07,x
	sta $03
	lda $1A
	asl a
	bcc :+
	inc $03
	inc $03
	inc $03
	inc $03
:
	asl a
	bcc :+
	inc $03
	inc $03
:
	asl a
	bcc :+
	inc $03
:
	rts

; Redraws enabled background records, then composites enabled objects, in record order.
composite_objects:
	pha
	txa
	pha
	tya
	pha
	php
	cld
	ldx #$00
@redraw:
	lda $28,x
	cmp #$FF
	beq @redraw_next
	lda $26,x
	sta $0305
	lda $27,x
	sta $0306
	txa
	pha
	cpx #$40
	bcs @small_redraw
	jsr redraw_record
	; The final selector-index comparison sets carry through the redraw return.
	bcs @redraw_return
@small_redraw:
	jsr redraw_small_record
@redraw_return:
	pla
	tax
@redraw_next:
	txa
	clc
	adc #$08
	tax
	cpx #$80
	bne @redraw
	jsr object_scan_delay
	ldx #$00
@object:
	jsr copy_object_record
	lda $0302
	cmp #$FF
	beq @inactive_object
	txa
	pha
	ldy #$10
	cpx #$48
	bcc :+
	ldy #$08
:
	sty $1C
	jsr draw_object
	pla
	tax
@object_next:
	cpx #$80
	bne @object
	.repeat 7
	nop
	.endrepeat
	bit $00
	plp
	pla
	tay
	pla
	tax
	sec
	clv
	pla
	rts

@inactive_object:
	jsr object_record_delay
	jmp @object_next
	; The pointer helper uses reserved gaps to keep redraw and later entry addresses.
large_tile_pointer:
	lda $06,x
	sta $02
	jmp large_tile_high

; Redraws a 3x3 tile area from selectors captured in the plane-0 map rows.
redraw_record:
	; The indexed stores cover $0308-$0310 and wrap X to zero.
	lda $0305
	lsr a
	lsr a
	lsr a
	sta $1E
	ldx #$F7
	lda a:LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $0306
	lsr a
	lsr a
	lsr a
	clc
	adc #$E6
	sta $1F
	tay
	bit $00
@capture_column:
	; Drive the LCD address ports eight master clocks apart. The three stores
	; are 50 clocks apart within a column and 80 across columns.
	.repeat 3, row
	lda a:$001E
	sty LCD_VRAM_ADDR_HI
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $0211,x
	.if row < 2
	inx
	iny
	.endif
	.endrepeat
	inx
	beq @capture_done
	dey
	dey
	inc $1E
	bit $00
	jmp @capture_column
@capture_done:
	lda $0306
	and #$F8
	sta $19
	stx $1D
	; Restore the starting column after stepping across the map.
	dec $1E
	dec $1E
@plane:
	ldy #$00
	lda $1E
	ldx $1D
	beq @column
	ora #$80
@column:
	sta $18
	sta LCD_VRAM_ADDR_LO
	lda $19
	sta LCD_VRAM_ADDR_HI
	lda #$03
	sta $1C
@tile:
	; Each selector group adds 32 clocks on each plane. Enter the shared
	; page step directly to keep the redraw's fixed setup out of that cost.
	sty $1B
	lda $0308,y
	sta $1A
	ldx $1D
	ldy $07,x
	lda $06,x
	sta $02
	lda $1A
	.repeat 5
	lsr a
	.endrepeat
	tax
	jsr large_tile_page_loop
	tay
	ldx #$08
@tile_row:
	; A single write per iteration gives the 32-clock cadence, plus any
	; source page crossing on the indexed load.
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	dex
	bne @tile_row
	ldy $1B
	iny
	dec $1C
	bne @tile
	inc $18
	lda $18
	cpy #$09
	bne @column
	lda $1D
	bne :+
	lda #$02
	sta $1D
	bne @plane
:
	jmp finish_large_redraw
	.res $15F - (* - point_tile), $EA

.segment "SMALL_REDRAW"

finish_large_redraw:
	; Balance the fixed scan and traversal cost after both planes.
	ldy #$04
@timing:
	dey
	bne @timing
	jmp finish_redraw

; Fixed 2x2 redraw path for records 8-15. It preserves the generic path's column-major capture,
; ordered LCD activity, scratch results and plane order while using the selector-timed object lookup.
redraw_small_record:
	ldy #$02
	sty $1C
	; Preserve the small record's entry phase after selecting the path above.
	pha
	pla
	nop
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $0305
	lsr a
	lsr a
	lsr a
	sta $1E
	lda $0306
	lsr a
	lsr a
	lsr a
	clc
	adc #$E6
	sta $1F
	lda $0306
	and #$F8
	sta $19
	; Capture the fixed 2x2 selector block directly in column-major order.
	lda $1F
	sta LCD_VRAM_ADDR_HI
	lda $1E
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $0308
	lda $1F
	clc
	adc #$01
	sta LCD_VRAM_ADDR_HI
	lda $1E
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $0309
	lda $1F
	sta LCD_VRAM_ADDR_HI
	lda $1E
	clc
	adc #$01
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $030A
	lda $1F
	clc
	adc #$01
	sta LCD_VRAM_ADDR_HI
	lda $1E
	clc
	adc #$01
	sta LCD_VRAM_ADDR_LO
	lda LCD_VRAM_READ
	sta $030B
	lda #$00
	sta $1D
@plane:
	ldy #$00
	sty $18
@column:
	lda $1E
	clc
	adc $18
	ldx $1D
	beq :+
	ora #$80
:
	sta LCD_VRAM_ADDR_LO
	lda $19
	sta LCD_VRAM_ADDR_HI
@tile:
	tya
	pha
	lda $0308,y
	ldx $1D
	jsr point_object_tile
	tay
	ldx #$08
@tile_row:
	lda ($02),y
	sta LCD_VRAM_WRITE
	iny
	dex
	bne @tile_row
	pla
	tay
	iny
	tya
	and #$01
	bne @tile
	inc $18
	lda $18
	cmp #$02
	bne @column
	lda $1D
	bne :+
	; Move 19 of the 33 fixed traversal cycles ahead of the second-plane writes.
	jsr object_short_delay
	nop
	nop
	lda #$02
	sta $1D
	jmp @plane
:
	nop
finish_redraw:
	lda $1E
	ora #$80
	sta $18
	; Complete the fixed traversal cost with X already zero.
	jsr object_delay_return
	nop
	stx $1B
	stx $1C
	stx $1D
	rts

.segment "COMPOSITOR"

; Draws a $1C-row object whose source is shifted right by X & 7 and composited over VRAM.
; Pre-draw bytes go to $308 + 48*plane + $1C*column + row; composited bytes go to $368 + ...
draw_object:
	bcc @capture_start
	jsr small_object_delay
@capture_start:
	dey
	tya
	clc
	adc $0301
	sta $18
	lda $0301
	sta $19
	ldx #$00
	stx $00
	bit $00
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	jsr @read_background
	lda $0300
	and #$07
	sta $1B
	bit $00
	cpx #$40
	bne @generic_source
	jsr small_source_entry
	jmp @source_ready
@generic_source:
	jsr begin_large_source
@source_plane:
	lda #$00
	sta $01
@source_row:
	; A retains the low four bits of the destination index between rows.
	and #$07
	bne @source_pointer_ready
@source_column:
	txa
	and #$08
	lsr a
	lsr a
	clc
	adc $01
	clc
	adc $0302
	sta $1A
	txa
	pha
	ldx $00
	lda $1A
	jsr large_tile_pointer
	tay
	pla
	tax
@source_pointer_ready:
	lda ($02),y
	iny
	sta $0368,x
	inx
	txa
	and #$0F
	bne @source_row
	inc $01
	lda $01
	; There are exactly two source columns.
	lsr a
	bcs @source_column
	lda $00
	bne @clear_spill
	lda #$02
	sta $00
	ldx #$30
	bne @source_plane
@clear_spill:
	; Fill both spill columns after the second plane has fetched its source.
	ldx #$0F
	lda #$00
@clear_spill_row:
	sta $0388,x
	sta $03B8,x
	dex
	bpl @clear_spill_row
@source_ready:
	ldy $1B
	bne @shift_nonzero
	lda $1C
	cmp #$10
	beq @large_zero_shift
	jmp @shifted
@large_zero_shift:
	ldx #$2F
	nop
	jmp @composite
@shift_nonzero:
	; The nonzero-shift paths need one extra cycle without changing the shift slope.
	lda a:$001C
	cmp #$10
	beq @shift_large
@shift_small:
	.repeat 8, row
	lsr $0368 + row
	ror $0370 + row
	lsr $0398 + row
	ror $03A0 + row
	.endrepeat
	; The specialized source loader removes the generic traversal's excess fixed work. Restore the
	; authentic 72-cycle cost for each applied horizontal shift without changing object state.
	ldx #$0D
@small_shift_timing:
	dex
	bne @small_shift_timing
	.repeat 3
	nop
	.endrepeat
	dey
	bne @shift_small
	beq @shifted
@shift_large:
	; Keep this fixed delay outside the repeated per-shift body.
	bit $00
@shift_large_again:
	nop
	ldx #$10
@shift_large_row:
	dex
	lsr $0368,x
	ror $0378,x
	ror $0388,x
	lsr $0398,x
	ror $03A8,x
	ror $03B8,x
	dex
	lsr $0368,x
	ror $0378,x
	ror $0388,x
	lsr $0398,x
	ror $03A8,x
	ror $03B8,x
	txa
	bne @shift_large_row
	; Pairing rows retains the measured shift slope; fixed work follows the paired loop.
	bit a:$0000
	nop
	dey
	bne @shift_large_again
	ldx #$03
@large_shift_timing:
	dex
	bne @large_shift_timing
	bit $00
@shifted:
	jmp @composite_object
@read_background:
	lda $0300
	lsr a
	lsr a
	lsr a
	sta $02
	cpy #$07
	beq @small_background
	pha
	pla
	nop
	ldy $19
	lda $02
@large_background_plane:
	jsr capture_large_column
	inc $02
	ldy $19
	lda $02
	jsr capture_large_column
	adc #$00
	sta $02
	ldy $19
	jsr capture_large_column
	lda $00
	bne @background_done
	inc $00
	lda $02
	sbc #$02
	ora #$80
	sta $02
	ldx #$30
	ldy $19
	bit $00
	nop
	jmp @large_background_plane
@background_done:
	rts
@small_background:
	nop
	nop
	ldy a:$0019
	lda $02
	jmp capture_small_plane
	; Keep the following composite loop within one page.
@composite_object:
	ldx #$2F
	ldy $1C
	cpy #$10
	beq :+
	ldx #$0F
:
@composite:
	lda $0368,x
	ora $0398,x
	eor #$FF
	tay
	and $0308,x
	ora $0368,x
	sta $0368,x
	tya
	and $0338,x
	ora $0398,x
	sta $0398,x
	dex
	bpl @composite
	.assert .hibyte(@composite) = .hibyte(*), lderror, "F027 composite loop must stay within one page"
	jsr finish_composite_timing
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $1C
	cmp #$10
	beq :+
	jmp write_small_object
:
	; Y holds the LCD column and plane. X steps through both 48-byte buffers.
	lda $0300
	lsr a
	lsr a
	lsr a
	tay
	ora #$80
	sta $18
	lda #$B0
	sta $00
	lda #$03
	sta $01
	lda $08
	sta $02
	; $00 holds $B0, so clear V directly and reach the first write a cycle sooner.
	clv
	nop
	ldx #$00
	beq @write_column
@column_done:
	cpx #$60
	beq @write_done
	iny
	cpx #$30
	bne @write_column
	ldy $18
@write_column:
	lda $19
	sta LCD_VRAM_ADDR_HI
	sty LCD_VRAM_ADDR_LO
@write_row:
	lda $0368,x
	sta LCD_VRAM_WRITE
	inx
	txa
	and #$0F
	beq @column_done
	; The continuing row path takes 23 CPU cycles between LCD data writes.
	bit a:$0000
	jmp @write_row
@write_done:
	sta $1C                      ; A is zero at the end of each column.
	lda #$01
	sta a:$001B                   ; Spend the saved cycle after the last write.
	rts
finish_small_object_state:
	ldy $1C
	lda #$A0
	; Preserve the small writer entry phase after splitting large finalization.
	cpy #$10
	bne :+
:
	sta $00
	lda #$03
	sta $01
	lda $0300
	lsr a
	lsr a
	lsr a
	ora #$80
	sta $18
	lda #$01
	sta $1B
	lda #$00
	sta $1C
	lda $08
	sta $02
	rts

large_tile_finish:
	sty $03
	lda $1A
	asl a
	asl a
	asl a
	rts

	.segment "SMALL_OBJECT"
write_small_object:
	; Scratch finalization precedes the measured 38-clock row writes, not their return.
	jsr finish_small_object_state
	lda $18
	eor #$80
	tay
	nop
	nop
	ldx #$00
	beq @column
@plane_done:
	cpx #$40
	beq @done
	ldy a:$0018
	ldx #$30
@column:
	lda $19
	sta LCD_VRAM_ADDR_HI
	sty LCD_VRAM_ADDR_LO
	.repeat 8, row
	lda $0368,x
	sta LCD_VRAM_WRITE
	inx
	.if row < 7
	pha
	pla
	nop
	.endif
	.endrepeat
	txa
	and #$0F
	beq @plane_done
	iny
	nop
	bne @column
@done:
	rts

	.segment "COMPOSITOR"
; The eight-pixel object needs one eight-row source tile and one cleared spill column per plane.
; Keep this fixed-size path separate from the large object's variable two-tile traversal.
prepare_small_object_source:
	lda $0302
	ldx #$00
	jsr point_object_tile
	tay
	ldx #$00
@plane0_row:
	lda ($02),y
	sta $0368,x
	lda #$00
	sta $0370,x
	iny
	inx
	cpx #$08
	bne @plane0_row
	lda $0302
	ldx #$02
	jsr point_object_tile
	tay
	ldx #$00
@plane1_row:
	lda ($02),y
	sta $0398,x
	lda #$00
	sta $03A0,x
	iny
	inx
	cpx #$08
	bne @plane1_row
	; Keep the fixed work ahead of the progressively sampled output.
	ldx #$2A
@small_fixed_timing:
	dex
	bne @small_fixed_timing
	bit $00
	rts

; Object and redraw fetches apply selector-dependent timing once across the two planes.
point_object_tile:
	cpx #$00
	beq :+
	jmp point_tile
:
	sta $1A
	lda $06,x
	sta $02
	lda $07,x
	sta $03
	lda $1A
	asl a
	bcc :+
	inc $03
	inc $03
	inc $03
	inc $03
	ldx #$11
@selector_bit7_timing:
	dex
	bne @selector_bit7_timing
	; ASL set carry on this path; the taken branch adds one cycle without changing state.
	bcs @selector_bit7_delay_done
@selector_bit7_delay_done:
	nop
:
	asl a
	bcc :+
	inc $03
	inc $03
	ldx #$09
@selector_bit6_timing:
	dex
	bne @selector_bit6_timing
:
	asl a
	bcc :+
	inc $03
	ldx #$03
@selector_bit5_timing:
	dex
	bne @selector_bit5_timing
	.repeat 4
	nop
	.endrepeat
:
	rts

.segment "CODE"

fill_rectangle:
	; Absolute scratch writes preserve the measured entry timing in both plane paths.
	sta a:$001A
	lda #$00
	beq fill_rectangle_common
fill_rectangle_plane1:
	sta a:$001A
	lda #$80
fill_rectangle_common:
	sta $A8
	txa
	lsr a
	lsr a
	lsr a
	ora $A8
	sta $18
	sty $19
	; Place the address and data writes at the measured rectangle-fill phase.
	nop
	nop
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	lda $1C
	lsr a
	lsr a
	lsr a
	tax
	clc
@column:
	lda $19
	sta LCD_VRAM_ADDR_HI
	lda $18
	sta LCD_VRAM_ADDR_LO
	ldy $1D
	lda $1A
@row:
	sta LCD_VRAM_WRITE
	dey
	bne @row
	inc $18
	dex
	bne @column
	; The completed row and column loops already leave Y and X at zero.
	rts
	.res 2, $EA

finalize_boot:
	; Balance the constant-time checksum and startup-art draws before the final IRQ.
	lda #$00
	sta WAIT_COUNTER
	ldx #$04
@final_irq_delay_outer:
	ldy #$00
@final_irq_delay_inner:
	dey
	bne @final_irq_delay_inner
	dex
	bne @final_irq_delay_outer
	ldy #$3A
@final_irq_delay_tail:
	dey
	bne @final_irq_delay_tail
	nop
	nop
	; X is zero; the indexed load keeps A zero and provides four-cycle padding.
	lda $00,x
	sta IRQ_COUNTER_31_24
	sta IRQ_COUNTER_23_16
	lda #$03
	sta IRQ_COUNTER_15_8
	lda #$93
	sta IRQ_COUNTER_7_0
	cli
@final_boot_irq:
	lda WAIT_COUNTER
	beq @final_boot_irq
	; Complete the measured 218-master-clock interval from IRQ acceptance to cartridge entry.
	bne :+
:
	nop
	lda #$00
	sta WAIT_COUNTER
	lda #$01
	sta CALLBACK_ENABLE
	ldx #$28
	ldy #$FF
	lda #$FF
	clv
	cld
	sec
	jmp CART_ENTRY

f01b_pair_delay:
	; JSR + body + RTS contributes the 24 CPU cycles missing from each $F01B row or pair.
	.repeat 6
	nop
	.endrepeat
	rts
	; Unexecuted padding preserves the following helper addresses.
	nop
	nop

f018_tile_low:
	asl a
	asl a
	asl a
	sta a:$001A
	lda $06,x
	sta a:$0002
	lda $07,x
	sta a:$0003
	lda a:$001A
	bcs :+
:
	jmp f018_opaque_tile_ready

	; Leave the pointer paths at their calibrated addresses.
	.res 4, $EA
f018_opaque_setup:
	stx $1F
	lda a:$001A
	cmp #$20
	bcc f018_tile_low
f018_point_tile:
	; Equivalent pointer arithmetic for the opaque path, with the measured 32-master-clock cost per
	; high tile-index group restored by bit-weighted delays.
	lda $06,x
	sta $02
	lda $07,x
	sta $03
	lda $1A
	asl a
	bcc f018_bit7_clear
	jmp f018_add_four
f018_bit7_done = *
	bcs @bit7_delay_done
@bit7_delay_done:
	.repeat 19
	nop
	.endrepeat
@bit7_high:
	asl a
	bcc @bit6_clear_high
	inc $03
	inc $03
	.repeat 11
	nop
	.endrepeat
	asl a
	bcc @bit5_clear
	inc $03
	bit $1A
	bvs :+
:
	cmp $1A
	clv
	cpx $1A
	jmp f018_opaque_tile_ready
@bit5_clear:
	clv
	jmp f018_opaque_tile_ready
@bit6_clear_high:
	asl a
	bcs @bit5_set_high
	clv
	jmp f018_opaque_tile_ready
@bit5_set_high:
	inc $03
	bit $1A
	bvs :+
:
	nop
	clv
	cpx $1A
	jmp f018_opaque_tile_ready
f018_bit7_clear:
	asl a
	bcc :+
	inc $03
	inc $03
	.repeat 11
	nop
	.endrepeat
:
	asl a
	bcc @low_bit5_clear
	inc $03
	bit $1A
	bvs :+
:
	cmp $1A
	clv
	cpx $1A
	jmp f018_opaque_tile_ready
@low_bit5_clear:
	clv
	jmp f018_opaque_tile_ready
large_tile_group:
	lsr a
	lsr a
	lsr a
	lsr a
	jmp large_tile_group_end
	.res $B3 - (* - f018_tile_low), $EA

overflow_flag:
	.byte $40
zero_flag:
	.byte $00
f018_add_four:
	nop
	nop
	ldx $03
	inx
	inx
	inx
	inx
	stx $03
	jmp f018_bit7_done
	.res 15 - (* - f018_add_four), $EA
cartridge_identity:
	.byte "COPYRIGHT "
protection_identifier:
	.byte "BIT CORPORATION"
	.assert .hibyte(protection_identifier) = .hibyte(protection_identifier + 14), lderror, "protection identifier must not cross a page"

.segment "SMALL_REDRAW"
copy_object_record_middle:
	.repeat 2, byte
	lda a:$0021,x
	sta $0304 + byte
	inx
	.endrepeat
	jmp copy_object_record_penultimate
	.res 2, $EA

.segment "IRQ"
irq:
	; Each propagated carry adds 13 CPU cycles of padding; full wrap adds three more.
	; The other padding matches observed callback dispatch and disabled-wrapper timing.
	pha
	tya
	pha
	inc WAIT_COUNTER
	inc IRQ_COUNTER_7_0
	bne @callback
	jmp :+
:
	.repeat 5
	nop
	.endrepeat
	inc IRQ_COUNTER_15_8
	bne @callback
	jmp :+
:
	.repeat 5
	nop
	.endrepeat
	inc IRQ_COUNTER_23_16
	bne @callback
	jmp :+
:
	.repeat 5
	nop
	.endrepeat
	inc IRQ_COUNTER_31_24
	bne @callback
	nop
	nop
@callback:
	lda CALLBACK_ENABLE
	bne @enabled
	jmp :+
:
	.repeat 8
	nop
	.endrepeat
	jmp @return
@enabled:
	pha
	pla
	pha
	pla
	jsr CART_IRQ_CALLBACK
	.repeat 3
	nop
	.endrepeat
@return:
	pla
	tay
	pla
	rti

.segment "SMALL_OBJECT"
small_object_delay:
	pha
	pla
	bit $00
	rts

begin_large_source:
	pha
	pla
	bit $00
	nop
	lda LCD_CONTROL_BASE
	ora #$40
	sta LCD_CONTROL
	ldx #$00
	stx $00
	bit a:$0000
	nop
	rts

.segment "VECTORS"
	.word nmi
	.word reset
	.word irq
