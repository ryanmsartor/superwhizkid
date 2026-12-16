; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later
; Independently written Gamate cartridge bootstrap.
.setcpu "6502"
.import wl_entry

.segment "HEADER"
.word $0000                     ; Patched after linking.
.byte $01, $00, $00
.byte "COPYRIGHT BIT CORPORATION"
.byte $00, $FF

.segment "ENTRY"
jmp wl_start                    ; $6020: cartridge entry
jmp wl_nmi                      ; $6023: BIOS NMI callback
jmp wl_irq                      ; $6026: BIOS IRQ callback

.segment "RUNTIME"
wl_start:
    cld
    lda #$00
    sta $0015                   ; BIOS LCD control cache
    sta $5002                   ; horizontal scroll
    sta $5003                   ; vertical scroll
    jsr $F00C                   ; clear both display planes
    jsr wl_entry
wl_halt:
    jmp wl_halt

; These callbacks do not alter registers, flags, or game memory.
wl_nmi:
    rts
wl_irq:
    rts
