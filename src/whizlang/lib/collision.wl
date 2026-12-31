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



func glyph shift_glyph_left(glyph myGlyph, u8 shift):
    t glyph shifted = myGlyph
    shift = min(shift, 8)

    for i in 0..7:
        shifted[i] = shifted[i] << shift
    endfor

    return shifted
endfunc

func glyph shift_glyph_right(glyph myGlyph, u8 shift):
    t glyph shifted = myGlyph
    shift = min(shift, 8)

    for i in 0..7:
        shifted[i] = shifted[i] >> shift
    endfor

    return shifted
endfunc

func glyph shift_glyph_up(glyph myGlyph, u8 shift):
    t glyph shifted = myGlyph
    shift = min(shift, 8)

    for i in 0..7:
        if i + shift < 8:
            shifted[i] = shifted[i + shift]
        else:
            shifted[i] = 0
        endif
    endfor

    return shifted
endfunc

func glyph shift_glyph_down(glyph myGlyph, u8 shift):
    t glyph shifted = myGlyph
    shift = min(shift, 8)

    for i in 0..7:
        if i < shift:
            shifted[i] = 0
        else:
            shifted[i] = shifted[i - shift]
        endif
    endfor

    return shifted
endfunc


func glyph get_shifted_glyph(glyph myGlyph, s8 shift_x, s8 shift_y):

    t glyph shifted = myGlyph

    if shift_x > 0:
        shifted = shift_glyph_right(shifted, shift_x[abs])
    elif shift_x < 0:
        shifted = shift_glyph_left(shifted, shift_x[abs])
    endif

    if shift_y > 0:
        shifted = shift_glyph_down(shifted, shift_y[abs])
    elif shift_y < 0:
        shifted = shift_glyph_up(shifted, shift_y[abs])
    endif

    return shifted
endfunc



; Return 0 for no contact, 1 for cardinal pixel contact, or 2 for overlap.
; Overlap takes precedence; diagonal-only contact returns 0.
;
; The glyph inputs are read-only references. Compare corresponding rows and
; their vertical neighbours without modifying either input.
func u8 _are_colliding_glyphs(glyph g_one, u8 x_one, u8 y_one,
                              glyph g_two, u8 x_two, u8 y_two):
    t glyph aligned_right
    t b8 second_is_right = x_two >= x_one
    t u8 x_distance
    t s8 y_offset = 0
    t u8 distance
    t s8 row_two_index
    t s8 adjacent_row_index
    t u8 left_row
    t u8 right_row
    t u8 aligned_row
    t u8 result = 0

    if x_two > x_one:
        x_distance = x_two - x_one
    elif x_one > x_two:
        x_distance = x_one - x_two
    else
        x_distance = 0
    endif

    if y_two > y_one:
        distance = y_two - y_one
        y_offset = distance[s8]
    elif y_one > y_two:
        distance = y_one - y_two
        y_offset = -(distance[s8])
    endif

    ; Align just the glyph whose origin is farther right. This one 8-byte
    ; scratch mask is reused for all overlap and contact checks.
    for i in 0..7:
        if second_is_right:
            if x_distance == 0:
                aligned_right[i] = g_two[i]
            elif x_distance >= 8:
                aligned_right[i] = 0
            else
                aligned_right[i] = g_two[i] >> x_distance
            endif
        else
            if x_distance >= 8:
                aligned_right[i] = 0
            else
                aligned_right[i] = g_one[i] >> x_distance
            endif
        endif
    endfor

    for i in 0..7:
        row_two_index = i[s8] - y_offset

        if row_two_index >= 0 && row_two_index < 8:
            if second_is_right:
                left_row = g_one[i]
                right_row = g_two[row_two_index[u8]]
                aligned_row = aligned_right[row_two_index[u8]]
            else
                left_row = g_two[row_two_index[u8]]
                right_row = g_one[i]
                aligned_row = aligned_right[i]
            endif

            if (left_row & aligned_row) > 0:
                return 2
            endif

            if (((left_row << 1) & aligned_row) > 0 ||
                    ((left_row >> 1) & aligned_row) > 0):
                result = 1
            endif

            if x_distance > 0 && (left_row & 1) > 0 &&
                    ((right_row >> (x_distance - 1)) & 1) > 0:
                result = 1
            endif
        endif

        adjacent_row_index = row_two_index - 1
        if adjacent_row_index >= 0 && adjacent_row_index < 8:
            if second_is_right:
                left_row = g_one[i]
                aligned_row = aligned_right[adjacent_row_index[u8]]
            else
                left_row = g_two[adjacent_row_index[u8]]
                aligned_row = aligned_right[i]
            endif
            if (left_row & aligned_row) > 0:
                result = 1
            endif
        endif

        adjacent_row_index = row_two_index + 1
        if adjacent_row_index >= 0 && adjacent_row_index < 8:
            if second_is_right:
                left_row = g_one[i]
                aligned_row = aligned_right[adjacent_row_index[u8]]
            else
                left_row = g_two[adjacent_row_index[u8]]
                aligned_row = aligned_right[i]
            endif
            if (left_row & aligned_row) > 0:
                result = 1
            endif
        endif
    endfor

    return result
endfunc


func u8 are_colliding(glyph g_one, u8 x_one, u8 y_one,
                      glyph g_two, u8 x_two, u8 y_two):
    if ! might_collide(x_one, y_one, x_two, y_two):
        return 0
    endif

    return _are_colliding_glyphs(g_one, x_one, y_one, g_two, x_two, y_two)
endfunc


func u8 are_colliding(tile t_one, u8 x_one, u8 y_one,
                      tile t_two, u8 x_two, u8 y_two):
    if ! might_collide(x_one, y_one, x_two, y_two):
        return 0
    endif

    t glyph g_one = get_collision_mask(t_one)
    t glyph g_two = get_collision_mask(t_two)
    return _are_colliding_glyphs(g_one, x_one, y_one, g_two, x_two, y_two)
endfunc


func b8 rectangles_overlap(u8 x_one, u8 y_one, u8 width_one, u8 height_one,
                           u8 x_two, u8 y_two, u8 width_two, u8 height_two):
    if x_one + width_one <= x_two || x_two + width_two <= x_one:
        return 0
    endif
    if y_one + height_one <= y_two || y_two + height_two <= y_one:
        return 0
    endif
    return 1
endfunc