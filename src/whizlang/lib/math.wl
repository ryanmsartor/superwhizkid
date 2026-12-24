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

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; sqrt_integer[i] and sqrt_fixed_point[i] lookup tables

const arr u8 sqrt_integer = [
    0, 1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3,
    4, 4, 4, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5,
    5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8,
    8, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9,
    9, 9, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10,
    10, 10, 10, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 11, 11, 11,
    11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11,
    12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12,
    12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 13,
    13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13,
    13, 13, 13, 13, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14,
    14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14,
    14, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15,
    15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15
]

const u8 sqrt_integer_max = 15

const arr p8 sqrt_fixed_point = [
    0.0, 1.0, 1.4375, 1.75, 2.0, 2.25, 2.4375, 2.625, 2.8125, 3.0, 3.1875, 3.3125, 3.4375, 3.625, 3.75, 3.875,
    4.0, 4.125, 4.25, 4.375, 4.5, 4.5625, 4.6875, 4.8125, 4.875, 5.0, 5.125, 5.1875, 5.3125, 5.375, 5.5, 5.5625,
    5.6875, 5.75, 5.8125, 5.9375, 6.0, 6.0625, 6.1875, 6.25, 6.3125, 6.375, 6.5, 6.5625, 6.625, 6.6875, 6.8125, 6.875,
    6.9375, 7.0, 7.0625, 7.125, 7.1875, 7.25, 7.375, 7.4375, 7.5, 7.5625, 7.625, 7.6875, 7.75, 7.8125, 7.875, 7.9375,
    8.0, 8.0625, 8.125, 8.1875, 8.25, 8.3125, 8.375, 8.4375, 8.5, 8.5625, 8.625, 8.6875, 8.6875, 8.75, 8.8125, 8.875,
    8.9375, 9.0, 9.0625, 9.125, 9.1875, 9.25, 9.25, 9.3125, 9.375, 9.4375, 9.5, 9.5625, 9.5625, 9.625, 9.6875, 9.75,
    9.8125, 9.875, 9.875, 9.9375, 10.0, 10.0625, 10.125, 10.125, 10.1875, 10.25, 10.3125, 10.375, 10.375, 10.4375, 10.5, 10.5625,
    10.5625, 10.625, 10.6875, 10.75, 10.75, 10.8125, 10.875, 10.9375, 10.9375, 11.0, 11.0625, 11.0625, 11.125, 11.1875, 11.25, 11.25,
    11.3125, 11.375, 11.375, 11.4375, 11.5, 11.5625, 11.5625, 11.625, 11.6875, 11.6875, 11.75, 11.8125, 11.8125, 11.875, 11.9375, 11.9375,
    12.0, 12.0625, 12.0625, 12.125, 12.1875, 12.1875, 12.25, 12.3125, 12.3125, 12.375, 12.4375, 12.4375, 12.5, 12.5, 12.5625, 12.625,
    12.625, 12.6875, 12.75, 12.75, 12.8125, 12.875, 12.875, 12.9375, 12.9375, 13.0, 13.0625, 13.0625, 13.125, 13.125, 13.1875, 13.25,
    13.25, 13.3125, 13.3125, 13.375, 13.4375, 13.4375, 13.5, 13.5, 13.5625, 13.625, 13.625, 13.6875, 13.6875, 13.75, 13.8125, 13.8125,
    13.875, 13.875, 13.9375, 13.9375, 14.0, 14.0625, 14.0625, 14.125, 14.125, 14.1875, 14.1875, 14.25, 14.3125, 14.3125, 14.375, 14.375,
    14.4375, 14.4375, 14.5, 14.5, 14.5625, 14.625, 14.625, 14.6875, 14.6875, 14.75, 14.75, 14.8125, 14.8125, 14.875, 14.875, 14.9375,
    14.9375, 15.0, 15.0625, 15.0625, 15.125, 15.125, 15.1875, 15.1875, 15.25, 15.25, 15.3125, 15.3125, 15.375, 15.375, 15.4375, 15.4375,
    15.5, 15.5, 15.5625, 15.5625, 15.625, 15.625, 15.6875, 15.6875, 15.75, 15.75, 15.8125, 15.8125, 15.875, 15.875, 15.9375
]

const p8 sqrt_fixed_point_max = 15.9375