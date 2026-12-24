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

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
; lookup tables for square root of 2, multiplied by i

const arr u16 sqrt_two_times_int = [
    0, 1, 3, 4, 6, 7, 8, 10, 11, 13, 14, 16, 17, 18, 20, 21,
    23, 24, 25, 27, 28, 30, 31, 33, 34, 35, 37, 38, 40, 41, 42, 44,
    45, 47, 48, 49, 51, 52, 54, 55, 57, 58, 59, 61, 62, 64, 65, 66,
    68, 69, 71, 72, 74, 75, 76, 78, 79, 81, 82, 83, 85, 86, 88, 89,
    91, 92, 93, 95, 96, 98, 99, 100, 102, 103, 105, 106, 107, 109, 110, 112,
    113, 115, 116, 117, 119, 120, 122, 123, 124, 126, 127, 129, 130, 132, 133, 134,
    136, 137, 139, 140, 141, 143, 144, 146, 147, 148, 150, 151, 153, 154, 156, 157,
    158, 160, 161, 163, 164, 165, 167, 168, 170, 171, 173, 174, 175, 177, 178, 180,
    181, 182, 184, 185, 187, 188, 190, 191, 192, 194, 195, 197, 198, 199, 201, 202,
    204, 205, 206, 208, 209, 211, 212, 214, 215, 216, 218, 219, 221, 222, 223, 225,
    226, 228, 229, 231, 232, 233, 235, 236, 238, 239, 240, 242, 243, 245, 246, 247,
    249, 250, 252, 253, 255, 256, 257, 259, 260, 262, 263, 264, 266, 267, 269, 270,
    272, 273, 274, 276, 277, 279, 280, 281, 283, 284, 286, 287, 288, 290, 291, 293,
    294, 296, 297, 298, 300, 301, 303, 304, 305, 307, 308, 310, 311, 313, 314, 315,
    317, 318, 320, 321, 322, 324, 325, 327, 328, 330, 331, 332, 334, 335, 337, 338,
    339, 341, 342, 344, 345, 346, 348, 349, 351, 352, 354, 355, 356, 358, 359
]

const u16 sqrt_two_times_int_max = 361

; sqrt(2) * i as p16 8.8 fixed point.
; Index 181 is the largest input whose value fits in p16; index 182 would exceed the range.
const arr p16 sqrt_two_times_fixed = [
    0.0, 1.4140625, 2.828125, 4.2421875, 5.65625, 7.0703125, 8.484375, 9.8984375, 11.3125, 12.7265625, 14.140625, 15.5546875, 16.96875, 18.38671875, 19.80078125, 21.21484375,
    22.62890625, 24.04296875, 25.45703125, 26.87109375, 28.28515625, 29.69921875, 31.11328125, 32.52734375, 33.94140625, 35.35546875, 36.76953125, 38.18359375, 39.59765625, 41.01171875, 42.42578125, 43.83984375,
    45.25390625, 46.66796875, 48.08203125, 49.49609375, 50.91015625, 52.32421875, 53.73828125, 55.15625, 56.5703125, 57.984375, 59.3984375, 60.8125, 62.2265625, 63.640625, 65.0546875, 66.46875,
    67.8828125, 69.296875, 70.7109375, 72.125, 73.5390625, 74.953125, 76.3671875, 77.78125, 79.1953125, 80.609375, 82.0234375, 83.4375, 84.8515625, 86.265625, 87.6796875, 89.09375,
    90.5078125, 91.92578125, 93.33984375, 94.75390625, 96.16796875, 97.58203125, 98.99609375, 100.41015625, 101.82421875, 103.23828125, 104.65234375, 106.06640625, 107.48046875, 108.89453125, 110.30859375, 111.72265625,
    113.13671875, 114.55078125, 115.96484375, 117.37890625, 118.79296875, 120.20703125, 121.62109375, 123.03515625, 124.44921875, 125.86328125, 127.27734375, 128.6953125, 130.109375, 131.5234375, 132.9375, 134.3515625,
    135.765625, 137.1796875, 138.59375, 140.0078125, 141.421875, 142.8359375, 144.25, 145.6640625, 147.078125, 148.4921875, 149.90625, 151.3203125, 152.734375, 154.1484375, 155.5625, 156.9765625,
    158.390625, 159.8046875, 161.21875, 162.6328125, 164.046875, 165.46484375, 166.87890625, 168.29296875, 169.70703125, 171.12109375, 172.53515625, 173.94921875, 175.36328125, 176.77734375, 178.19140625, 179.60546875,
    181.01953125, 182.43359375, 183.84765625, 185.26171875, 186.67578125, 188.08984375, 189.50390625, 190.91796875, 192.33203125, 193.74609375, 195.16015625, 196.57421875, 197.98828125, 199.40234375, 200.81640625, 202.234375,
    203.6484375, 205.0625, 206.4765625, 207.890625, 209.3046875, 210.71875, 212.1328125, 213.546875, 214.9609375, 216.375, 217.7890625, 219.203125, 220.6171875, 222.03125, 223.4453125, 224.859375,
    226.2734375, 227.6875, 229.1015625, 230.515625, 231.9296875, 233.34375, 234.7578125, 236.171875, 237.5859375, 239.00390625, 240.41796875, 241.83203125, 243.24609375, 244.66015625, 246.07421875, 247.48828125,
    248.90234375, 250.31640625, 251.73046875, 253.14453125, 254.55859375, 255.97265625
]

const p16 sqrt_two_times_fixed_max = 255.97265625

