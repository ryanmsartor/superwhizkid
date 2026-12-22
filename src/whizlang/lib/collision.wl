; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;       Collision detection library for WhizLang        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;


; `Or` together p0 and p1 of each row of a tile to create
; a collision mask, represented as a glyph.

func glyph get_collision_mask(tile myTile):
    t glyph mask
    t u8 plane_zero
    t u8 plane_one
    t u8 mask_byte
    for i in 0..7:
        plane_zero = myTile[i]
        plane_one = myTile[i+8]
        asm(
            lda plane_one
            ora plane_zero
            sta mask_byte
        )
        mask[i] = mask_byte
    endfor
    return mask
endfunc