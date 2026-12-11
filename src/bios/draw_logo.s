; Copyright (c) 2026 Ry
; Logo-drawing routine for the superwhizkid bios.
; SPDX-License-Identifier: GPL-2.0-or-later

init_registers:
    lda #$00
    tax
    tay

init_lcd:
    sta $5001   ; control register
    sta $5002   ; x scroll
    sta $5003   ; y scroll
    sta $5004   ; x pos and plane select
    sta $5005   ; y pos
    jmp rows_0_and_1

outer_loop_1:
    ldy #$00
    sty $5005           ; y -> 0
    inx

rows_0_and_1:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_0011       ; x -> 4
    jsr draw_1100       ; x -> 5
    jsr next_row        ; x -> 0, y -> 1 or 2
    cpy #$01
    beq rows_0_and_1    ; if y == 1, repeat rows 0 and 1

rows_2_and_3:
    jsr pad_3_bytes     ; x -> 3    
    jsr draw_0111       ; x -> 4
    jsr draw_1110       ; x -> 5
    sta $5007           ; x -> 6
    jsr draw_0011       ; x -> 7
    jsr draw_1011       ; x -> 8
    jsr draw_1100       ; x -> 9
    jsr draw_0111       ; x -> 10
    jsr draw_1111       ; x -> 11
    jsr draw_0111       ; x -> 12
    jsr draw_1000       ; x -> 13
    jsr next_row        ; x -> 0, y -> 3 or 4
    cpy #$03
    beq rows_2_and_3    ; if y == 3, repeat rows 2 and 3

rows_4_and_5:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_1100       ; x -> 4
    jsr draw_0010       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    jsr draw_1111       ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_1111       ; x -> 11
    jsr draw_0111       ; x -> 12
    jsr draw_1110       ; x -> 13
    jsr next_row        ; x -> 0, y -> 5 or 6
    cpy #$05
    beq rows_4_and_5    ; if y == 5, repeat rows 4 and 5

rows_6_and_7:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_1100       ; x -> 4
    jsr draw_0000       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    sta $5007           ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_0001       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_0111       ; x -> 13
    jsr next_row        ; x -> 0, y -> 7 or 8
    cpy #$07
    beq rows_6_and_7    ; if y == 7, repeat rows 6 and 7

swap_to_plane_1:
    lda #$80
    sta $5004           ; x -> 0, swap to plane 1
    cpx #$00
    beq outer_loop_1

; rows 8-15 are plane 1 only

rows_8_and_9:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_1110       ; x -> 4
    jsr draw_0000       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    jsr draw_0001       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_0000       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_0011       ; x -> 13
    jsr next_row        ; x -> 0, y -> 9 or 10
    cpy #$09
    beq rows_8_and_9    ; if y == 9, repeat rows 8 and 9

rows_10_and_11:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_0111       ; x -> 4
    jsr draw_1000       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    jsr draw_0001       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_1100       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_0011       ; x -> 13
    jsr next_row        ; x -> 0, y -> 11 or 12
    cpy #$0B
    beq rows_10_and_11  ; if y == 11, repeat rows 10 and 11

rows_12_and_13:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_0011       ; x -> 4
    jsr draw_1100       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    jsr draw_1111       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_1100       ; x -> 11
    jsr draw_0111       ; x -> 12
    jsr draw_1111       ; x -> 13
    jsr next_row        ; x -> 0, y -> 13 or 14
    cpy #$0D
    beq rows_12_and_13  ; if y == 13, repeat rows 12 and 13

rows_14_and_15:
    jsr pad_3_bytes     ; x -> 3
    sta $5007           ; x -> 4 (a was already #$00)
    jsr draw_1110       ; x -> 5
    jsr draw_mid_u_and_p_segment ; x -> 8
    jsr draw_1111       ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_0100       ; x -> 11
    jsr draw_0111       ; x -> 12
    jsr draw_1110       ; x -> 13
    jsr next_row        ; x -> 0, y -> 15 or 16
    cpy #$0F
    beq rows_14_and_15  ; if y == 15, repeat rows 14 and 15


; rows 16-23 are plane 0 only

swap_to_plane_0:
    dex
    stx $5004   ; x->0; switch to plane 0

rows_16_and_17:
    jsr pad_3_bytes     ; x -> 3
    sta $5007           ; x -> 4 (a was already #$00)
    jsr draw_0110       ; x -> 5
    sta $5007           ; x -> 6
    jsr draw_0011       ; x -> 7
    sta $5007           ; x -> 8
    jsr draw_0000       ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_0000       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_1100       ; x -> 13
    jsr next_row        ; x -> 0, y -> 17 or 18
    cpy #$11
    beq rows_16_and_17  ; if y == 17, repeat rows 16 and 17

rows_18_and_19:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_1000       ; x -> 4
    jsr draw_0110       ; x -> 5
    jsr draw_0111       ; x -> 6
    sta $5007           ; x -> 7
    jsr draw_0011       ; x -> 8
    jsr draw_0000       ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_0001       ; x -> 11
    jsr draw_0110       ; x -> 12
    sta $5007           ; x -> 13
    jsr next_row        ; x -> 0, y -> 19 or 20
    cpy #$13
    beq rows_18_and_19  ; if y == 19, repeat rows 18 and 19
    
rows_20_and_21:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_1111       ; x -> 4
    jsr draw_1100       ; x -> 5
    jsr draw_0011       ; x -> 6
    jsr draw_1110       ; x -> 7
    jsr draw_0011       ; x -> 8
    jsr draw_0000       ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_1111       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_0111       ; x -> 13
    jsr next_row        ; x -> 0, y -> 21 or 22
    cpy #$15
    beq rows_20_and_21  ; if y == 21, repeat rows 20 and 21

rows_22_and_23:
    jsr pad_3_bytes     ; x -> 3
    jsr draw_0111       ; x -> 4
    jsr draw_1000       ; x -> 5
    jsr draw_0001       ; x -> 6
    jsr draw_1100       ; x -> 7
    jsr draw_0011       ; x -> 8
    jsr draw_0000       ; x -> 9
    jsr draw_0111       ; x -> 10
    jsr draw_1111       ; x -> 11
    jsr draw_0110       ; x -> 12
    jsr draw_0011       ; x -> 13
    jsr next_row        ; x -> 0, y -> 23 or 24
    cpy #$17
    beq rows_22_and_23  ; if y == 23, repeat rows 22 and 23
    jmp move_to_row_30

; rows 24-29 are blank
; we ares still on plane 0 till we loop around

outer_loop_2:
    inx

move_to_row_30:
    ldy #$1D        ; set y to 29; next_row will increment to 30
    jsr next_row

rows_30_and_31:
    jsr draw_top_w_segment ; x -> 3
    jsr pad_3_bytes     ; x -> 6
    jsr pad_3_bytes     ; x -> 9
    jsr draw_0011       ; x -> 10
    jsr draw_0000       ; x -> 11
    jsr draw_1100       ; x -> 12
    jsr next_row        ; x -> 0, y -> 31 or 32
    cpy #$1F
    beq rows_30_and_31  ; if y == 31, repeat rows 30 and 31

rows_32_and_33:
    jsr draw_top_w_segment ; x -> 3
    jsr draw_1100       ; x -> 4
    jsr draw_0110       ; x -> 5
    jsr draw_1111       ; x -> 6
    sta $5007           ; x -> 7
    jsr draw_0111       ; x -> 8
    jsr draw_1111       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_0000       ; x -> 11
    jsr draw_1101       ; x -> 12
    jsr draw_1111       ; x -> 13
    jsr draw_1110       ; x -> 14
    jsr draw_1111       ; x -> 15
    jsr draw_1000       ; x -> 16
    jsr next_row        ; x -> 0, y -> 33 or 34
    cpy #$21
    beq rows_32_and_33  ; if y == 33, repeat rows 32 and 33

rows_34_and_35:
    jsr draw_top_w_segment ; x -> 3
    jsr draw_1100       ; x -> 4
    jsr draw_0110       ; x -> 5
    jsr draw_0111       ; x -> 6
    jsr draw_1110       ; x -> 7
    jsr draw_0111       ; x -> 8
    jsr draw_1111       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_0001       ; x -> 11
    jsr draw_1000       ; x -> 12
    jsr draw_1111       ; x -> 13
    jsr draw_1100       ; x -> 14
    jsr draw_1111       ; x -> 15
    jsr draw_1100       ; x -> 16
    jsr next_row        ; x -> 0, y -> 35 or 36
    cpy #$23
    beq rows_34_and_35  ; if y == 35, repeat rows 34 and 35

rows_36_and_37:
    jsr draw_top_w_segment ; x -> 3
    jsr draw_1100       ; x -> 4
    jsr draw_0110       ; x -> 5
    jsr draw_0001       ; x -> 6
    jsr draw_1000       ; x -> 7
    jsr draw_0000       ; x -> 8
    jsr draw_0011       ; x -> 9
    jsr draw_1011       ; x -> 10
    jsr draw_0011       ; x -> 11
    jsr draw_1000       ; x -> 12
    jsr draw_0011       ; x -> 13
    jsr draw_0000       ; x -> 14
    jsr draw_1100       ; x -> 15
    jsr draw_1110       ; x -> 16
    jsr next_row        ; x -> 0, y -> 37 or 38
    cpy #$25
    beq rows_36_and_37  ; if y == 37, repeat rows 36 and 37

back_to_plane_1:
    lda #$80
    sta $5004           ; x -> 0, swap to plane 1
    cpx #$00
    beq outer_loop_2

; rows 38-45 are plane 1 only

rows_38_and_39:
    jsr draw_0110       ; x -> 1
    jsr draw_0000       ; x -> 2
    jsr draw_1100       ; x -> 3
    sta $5007           ; x -> 4
    jsr draw_0110       ; x -> 5
    jsr draw_0001       ; x -> 6
    jsr draw_1000       ; x -> 7
    jsr draw_0000       ; x -> 8
    jsr draw_0111       ; x -> 9
    jsr draw_0011       ; x -> 10
    sta $5007           ; x -> 11
    jsr draw_0000       ; x -> 12
    jsr draw_0011       ; x -> 13
    jsr draw_0000       ; x -> 14
    jsr draw_1100       ; x -> 15
    jsr draw_0111       ; x -> 16
    jsr next_row        ; x -> 0, y -> 39 or 40
    cpy #$27
    beq rows_38_and_39  ; if y == 39, repeat rows 38 and 39



prevent_fallthrough:
    jmp prevent_fallthrough


next_row:
    iny
    lda #$00    
    cpx #$01
    bne next_row_continued
    lda #$80

next_row_continued:
    sta $5004   ; x goes to 0
    sty $5005   ; y goes to next row
    rts


pad_3_bytes:
    lda #$00
    sta $5007
    sta $5007
    sta $5007
    rts

draw_mid_u_and_p_segment:
    jsr draw_0110
    jsr draw_0011
    sta $5007
    rts

draw_top_w_segment:
    jsr draw_1100
    jsr draw_0000
    jsr draw_0110
    rts


draw_0000:
    lda #%00000000
    sta $5007
    rts

draw_0001:
    lda #%00000011
    sta $5007
    rts

draw_0010:
    lda #%00001100
    sta $5007
    rts

draw_0011:
    lda #%00001111
    sta $5007
    rts

draw_0100:
    lda #%00110000
    sta $5007
    rts

draw_0101:
    lda #%00110011
    sta $5007
    rts

draw_0110:
    lda #%00111100
    sta $5007
    rts

draw_0111:
    lda #%00111111
    sta $5007
    rts

draw_1000:
    lda #%11000000
    sta $5007
    rts

draw_1001:
    lda #%11000011
    sta $5007
    rts

draw_1010:
    lda #%11001100
    sta $5007
    rts

draw_1011:
    lda #%11001111
    sta $5007
    rts

draw_1100:
    lda #%11110000
    sta $5007
    rts

draw_1101:
    lda #%11110011
    sta $5007
    rts

draw_1110:
    lda #%11111100
    sta $5007
    rts

draw_1111:
    lda #%11111111
    sta $5007
    rts
