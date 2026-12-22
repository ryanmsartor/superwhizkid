; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;              Math library for WhizLang                ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

func u8 abs(s8 value):
    if value < 0:
        return -value[u8]
    else:
        return value[u8]
    endif
endfunc

func u16 abs(s16 value):
    if value < 0:
        return -value[u16]
    else:
        return value[u16]
    endif
endfunc

