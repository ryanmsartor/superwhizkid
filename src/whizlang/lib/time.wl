; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;         Time and IRQ wait library for WhizLang        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;


const u8 IRQ_WAIT_ADDR = $0B

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; $F003, $F006, $F009 - wait_n_irqs()

; only F009 is actually called because it can do the same
; job as the other two, but with more flexibility.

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

