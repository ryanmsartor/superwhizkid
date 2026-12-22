; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;       Collision detection library for WhizLang        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;


; `Or` together p0 and p1 of each row of a tile to create
; a collision mask, represented as a glyph.

func glyph get_collision_mask(tile myTile):
    t glyph mask
    for i in 0..7:
        mask[i] = myTile[i] | myTile[i + 8]
    endfor
    return mask
endfunc