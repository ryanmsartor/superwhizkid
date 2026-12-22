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
