; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;;       Collision detection library for WhizLang        ;;
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

import math


; `Or` together p0 and p1 of each row of a tile to create
; a collision mask, represented as a glyph.

func glyph get_collision_mask(tile myTile):
    t glyph mask
    for i in 0..7:
        mask[i] = myTile[i] | myTile[i + 8]
    endfor
    return mask
endfunc


; Return true if two 8x8 tiles are directly adjacent or overlapping.
; Intended to give an early out if the tiles are clearly not colliding.

func b8 might_collide(u8 x_one, u8 y_one, u8 x_two, u8 y_two):
    t f8 flags = [
        x_one_greater = x_one > x_two
        y_one_greater = y_one > y_two
        x_in_range = 0
        y_in_range = 0
        result = 0
    ]
    
    if flags[x_one_greater]:
        flags[x_in_range] = (x_one - x_two) <= 8
    else
        flags[x_in_range] = (x_two - x_one) <= 8
    endif

    if flags[y_one_greater]:
        flags[y_in_range] = (y_one - y_two) <= 8
    else
        flags[y_in_range] = (y_two - y_one) <= 8
    endif

    flags[result] = flags[x_in_range] && flags[y_in_range]
    return flags[result][b8]

endfunc

func glyph get_shifted_glyph(glyph myGlyph, u8 shift_x, u8 shift_y):

    t glyph shifted = myGlyph

    shift_y = min(shift_y, 8)
    shift_x = min(shift_x, 8)

    while shift_y > 0:
        for i in 0..7:
            shifted[i] = shifted[i + 1]
        endfor
        shifted[7] = 0
        shift_y -= 1
    endwhile

    while shift_x > 0:
        for i in 0..7:
            shifted[i] = shifted[i] << 1
        endfor
        shift_x -= 1
    endwhile

    return shifted

endfunc