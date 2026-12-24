; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;              Math library for WhizLang                ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;



;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Absolute value functions

; really just another spelling for the built-in absolute value accessor

func u8 abs(s8 value):
    return value[abs]
endfunc

func u16 abs(s16 value):
    return value[abs]
endfunc

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Minimum and maximum functions

func u8 min(u8 a, u8 b):
    if a < b:
        return a
    else:
        return b
    endif
endfunc

func u8 max(u8 a, u8 b):
    if a > b:
        return a
    else:
        return b
    endif
endfunc

func u16 min(u16 a, u16 b):
    if a < b:
        return a
    else:
        return b
    endif
endfunc

func u16 max(u16 a, u16 b):
    if a > b:
        return a
    else:
        return b
    endif
endfunc

func s8 min(s8 a, s8 b):
    if a < b:
        return a
    else:
        return b
    endif
endfunc

func s8 max(s8 a, s8 b):
    if a > b:
        return a
    else:
        return b
    endif
endfunc

func s16 min(s16 a, s16 b):
    if a < b:
        return a
    else:
        return b
    endif
endfunc

func s16 max(s16 a, s16 b):
    if a > b:
        return a
    else:
        return b
    endif
endfunc

func bcd24 min(bcd24 a, bcd24 b):
    if a < b:
        return a
    else:
        return b
    endif
endfunc

func bcd24 max(bcd24 a, bcd24 b):
    if a > b:
        return a
    else:
        return b
    endif
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; Clamping functions

func u8 clamp(u8 value, u8 min_val, u8 max_val):
    if value < min_val:
        return min_val
    elif value > max_val:
        return max_val
    else:
        return value
    endif
endfunc

func u16 clamp(u16 value, u16 min_val, u16 max_val):
    if value < min_val:
        return min_val
    elif value > max_val:
        return max_val
    else:
        return value
    endif
endfunc

func s8 clamp(s8 value, s8 min_val, s8 max_val):
    if value < min_val:
        return min_val
    elif value > max_val:
        return max_val
    else:
        return value
    endif
endfunc

func s16 clamp(s16 value, s16 min_val, s16 max_val):
    if value < min_val:
        return min_val
    elif value > max_val:
        return max_val
    else:
        return value
    endif
endfunc

func bcd24 clamp(bcd24 value, bcd24 min_val, bcd24 max_val):
    if value < min_val:
        return min_val
    elif value > max_val:
        return max_val
    else:
        return value
    endif
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; sign(value)

func s8 sign(s8 value):
    if value < 0:
        return -1
    elif value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func s16 sign(s16 value):
    if value < 0:
        return -1
    elif value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func bcd24 sign(bcd24 value):
    if value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func u8 sign(u8 value):
    if value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func u16 sign(u16 value):
    if value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func p8 sign(p8 value):
    if value > 0:
        return 1
    else:
        return 0
    endif
endfunc

func p16 sign(p16 value):
    if value > 0:
        return 1
    else:
        return 0
    endif
endfunc


;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; distance(a, b)

; returns an absolute difference between a and b

func u8 distance(u8 a, u8 b):
    if a > b:
        return a - b
    else:
        return b - a
    endif
endfunc

func u16 distance(u16 a, u16 b):
    if a > b:
        return a - b
    else:
        return b - a
    endif
endfunc

func u8 distance(s8 a, s8 b):
    if (a < 0 && b >= 0) || (a >= 0 && b < 0):
        return a[abs] + b[abs]
    elif a[abs] > b[abs]:
        return a[abs] - b[abs]
    else:
        return b[abs] - a[abs]
    endif
endfunc

func u16 distance(s16 a, s16 b):
    if (a < 0 && b >= 0) || (a >= 0 && b < 0):
        return a[abs] + b[abs]
    elif a[abs] > b[abs]:
        return a[abs] - b[abs]
    else:
        return b[abs] - a[abs]
    endif
endfunc

func bcd24 distance(bcd24 a, bcd24 b):
    if a > b:
        return a - b
    else:
        return b - a
    endif
endfunc

func p8 distance(p8 a, p8 b):
    if a > b:
        return a - b
    else:
        return b - a
    endif
endfunc

func p16 distance(p16 a, p16 b):
    if a > b:
        return a - b
    else:
        return b - a
    endif
endfunc

func u16 distance(u8 a, u16 b):
    if a[u16] > b:
        return a[u16] - b
    else:
        return b - a[u16]
    endif
endfunc

func u16 distance(u16 a, u8 b):
    if a > b[u16]:
        return a - b[u16]
    else:
        return b[u16] - a
    endif
endfunc

func u16 distance(s8 a, u8 b):
    t u16 result = 0
    if a < 0:
        asm(
            lda a
            eor #$FF
            clc
            adc #$01
            clc
            adc b
            sta result[lo]
            lda #$00
            adc #$00
            sta result[hi]
        )
    else:
        t u16 awidth = a[u16]
        t u16 bwidth = b[u16]
        if awidth > bwidth:
            result = awidth - bwidth
        else:
            result = bwidth - awidth
        endif
    endif
    return result
endfunc

func u16 distance(u8 a, s8 b):
    t u16 result = 0
    if b < 0:
        asm(
            lda b
            eor #$FF
            clc
            adc #$01
            clc
            adc a
            sta result[lo]
            lda #$00
            adc #$00
            sta result[hi]
        )
    else:
        t u16 awidth = a[u16]
        t u16 bwidth = b[u16]
        if awidth > bwidth:
            result = awidth - bwidth
        else:
            result = bwidth - awidth
        endif
    endif
    return result
endfunc

func u16 distance(s8 a, s16 b):
    t u16 result = 0
    if a < 0:
        if b < 0:
            t u16 awidth = 0
            asm(
                lda a
                eor #$FF
                clc
                adc #$01
                sta awidth[lo]
                lda #$00
                adc #$00
                sta awidth[hi]
            )
            t u16 bwidth = 0
            asm(
                sec
                lda #$00
                sbc b[lo]
                sta bwidth[lo]
                lda #$00
                sbc b[hi]
                sta bwidth[hi]
            )
            if awidth > bwidth:
                result = awidth - bwidth
            else:
                result = bwidth - awidth
            endif
        else:
            asm(
                lda a
                eor #$FF
                clc
                adc #$01
                clc
                adc b[lo]
                sta result[lo]
                lda #$00
                adc b[hi]
                sta result[hi]
            )
        endif
    elif b < 0:
        asm(
            sec
            lda #$00
            sbc b[lo]
            sta result[lo]
            lda #$00
            sbc b[hi]
            sta result[hi]
            clc
            lda result[lo]
            adc a
            sta result[lo]
            lda result[hi]
            adc #$00
            sta result[hi]
        )
    elif a[u16] > b[u16]:
        result = a[u16] - b[u16]
    else:
        result = b[u16] - a[u16]
    endif
    return result
endfunc

func u16 distance(s16 a, s8 b):
    t u16 result = 0
    if a < 0:
        if b < 0:
            t u16 awidth = 0
            asm(
                sec
                lda #$00
                sbc a[lo]
                sta awidth[lo]
                lda #$00
                sbc a[hi]
                sta awidth[hi]
            )
            t u16 bwidth = 0
            asm(
                lda b
                eor #$FF
                clc
                adc #$01
                sta bwidth[lo]
                lda #$00
                adc #$00
                sta bwidth[hi]
            )
            if awidth > bwidth:
                result = awidth - bwidth
            else:
                result = bwidth - awidth
            endif
        else:
            asm(
                sec
                lda #$00
                sbc a[lo]
                sta result[lo]
                lda #$00
                sbc a[hi]
                sta result[hi]
                clc
                lda result[lo]
                adc b
                sta result[lo]
                lda result[hi]
                adc #$00
                sta result[hi]
            )
        endif
    elif b < 0:
        asm(
            lda b
            eor #$FF
            clc
            adc #$01
            clc
            adc a[lo]
            sta result[lo]
            lda a[hi]
            adc #$00
            sta result[hi]
        )
    elif a[u16] > b[u16]:
        result = a[u16] - b[u16]
    else:
        result = b[u16] - a[u16]
    endif
    return result
endfunc

func u16 distance(u8 a, s16 b):
    if b < 0:
        t u16 awidth = a[u16]
        t u16 bwidth = b[abs]
        return awidth + bwidth
    elif a[u16] > b[u16]:
        return a[u16] - b[u16]
    else:
        return b[u16] - a[u16]
    endif
endfunc

func u16 distance(s16 a, u8 b):
    if a < 0:
        t u16 awidth = a[abs]
        t u16 bwidth = b[u16]
        return awidth + bwidth
    elif a[u16] > b[u16]:
        return a[u16] - b[u16]
    else:
        return b[u16] - a[u16]
    endif
endfunc

func bcd24 distance(u16 a, s8 b):
    t bcd24 a_bcd = a[bcd24]
    if b < 0:
        t bcd24 b_bcd = b[bcd24]
        return a_bcd + b_bcd
    else:
        t u16 bunsigned = b[u16]
        t bcd24 b_bcd = bunsigned[bcd24]
        if a_bcd > b_bcd:
            return a_bcd - b_bcd
        else:
            return b_bcd - a_bcd
        endif
    endif
endfunc

func bcd24 distance(s8 a, u16 b):
    t bcd24 b_bcd = b[bcd24]
    if a < 0:
        t bcd24 a_bcd = a[bcd24]
        return a_bcd + b_bcd
    else:
        t u16 aunsigned = a[u16]
        t bcd24 a_bcd = aunsigned[bcd24]
        if a_bcd > b_bcd:
            return a_bcd - b_bcd
        else:
            return b_bcd - a_bcd
        endif
    endif
endfunc

func bcd24 distance(u16 a, s16 b):
    t bcd24 a_bcd = a[bcd24]
    if b < 0:
        t bcd24 b_bcd = b[bcd24]
        return a_bcd + b_bcd
    else:
        t u16 bunsigned = b[u16]
        t bcd24 b_bcd = bunsigned[bcd24]
        if a_bcd > b_bcd:
            return a_bcd - b_bcd
        else:
            return b_bcd - a_bcd
        endif
    endif
endfunc

func bcd24 distance(s16 a, u16 b):
    t bcd24 b_bcd = b[bcd24]
    if a < 0:
        t bcd24 a_bcd = a[bcd24]
        return a_bcd + b_bcd
    else:
        t u16 aunsigned = a[u16]
        t bcd24 a_bcd = aunsigned[bcd24]
        if a_bcd > b_bcd:
            return a_bcd - b_bcd
        else:
            return b_bcd - a_bcd
        endif
    endif
endfunc