; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later
; Exercises the public functions and constants in the standard library.
; Mostly used to test maximum ROM, RAM, and CPU consumption of the standard library.

import audio
import collision
import graphics
import controller
import default_font
import lcd_control
import math
import random
import time
import text
const tile audit_tile = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
const tile audit_collision_tile = [10000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
const tile audit_touching_tile = [01000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
tile audit_mutable_tile = 0[tile]
const sprite audit_sprite = [0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000]
const bitmap audit_bitmap = [8 1 0 0]
const glyph audit_glyph = [10000000 01000000 00100000 00010000 00001000 00000100 00000010 00000001]
const glyph audit_collision_glyph = [10000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
const glyph audit_touching_glyph = [01000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
glyph audit_mutable_glyph = 0[glyph]
glyph audit_collision_mask = get_collision_mask(audit_tile)
b8 audit_might_collide = might_collide(1, 1, 3, 3)
u8 audit_glyph_overlap = are_colliding(audit_collision_glyph, 1, 1, audit_collision_glyph, 1, 1)
u8 audit_glyph_touch = are_colliding(audit_collision_glyph, 1, 1, audit_touching_glyph, 1, 1)
u8 audit_mutable_glyph_collision = are_colliding(audit_mutable_glyph, 1, 1, audit_collision_glyph, 1, 1)
u8 audit_tile_overlap = are_colliding(audit_collision_tile, 1, 1, audit_collision_tile, 1, 1)
u8 audit_tile_touch = are_colliding(audit_collision_tile, 1, 1, audit_touching_tile, 1, 1)
u8 audit_mutable_tile_collision = are_colliding(audit_mutable_tile, 1, 1, audit_collision_tile, 1, 1)
glyph audit_shift_left = shift_glyph_left(audit_glyph, 1)
glyph audit_shift_right = shift_glyph_right(audit_glyph, 1)
glyph audit_shift_up = shift_glyph_up(audit_glyph, 1)
glyph audit_shift_down = shift_glyph_down(audit_glyph, 1)
glyph audit_shifted = get_shifted_glyph(audit_glyph, -1, 1)
s8 audit_abs_byte_input = -1
s16 audit_abs_word_input = -1
u8 audit_abs_byte = abs(audit_abs_byte_input)
u16 audit_abs_word = abs(audit_abs_word_input)
u8 audit_math_byte_a = 1
u8 audit_math_byte_b = 2
u16 audit_math_word_a = 1
u16 audit_math_word_b = 2
s8 audit_math_signed_byte_a = -1
s8 audit_math_signed_byte_b = -2
s16 audit_math_signed_word_a = -1
s16 audit_math_signed_word_b = -2
bcd24 audit_math_bcd_a = 1
bcd24 audit_math_bcd_b = 2
u8 audit_min_byte = min(audit_math_byte_a, audit_math_byte_b)
u8 audit_max_byte = max(audit_math_byte_a, audit_math_byte_b)
u16 audit_min_word = min(audit_math_word_a, audit_math_word_b)
u16 audit_max_word = max(audit_math_word_a, audit_math_word_b)
s8 audit_min_signed_byte = min(audit_math_signed_byte_a, audit_math_signed_byte_b)
s8 audit_max_signed_byte = max(audit_math_signed_byte_a, audit_math_signed_byte_b)
s16 audit_min_signed_word = min(audit_math_signed_word_a, audit_math_signed_word_b)
s16 audit_max_signed_word = max(audit_math_signed_word_a, audit_math_signed_word_b)
bcd24 audit_min_bcd = min(audit_math_bcd_a, audit_math_bcd_b)
bcd24 audit_max_bcd = max(audit_math_bcd_a, audit_math_bcd_b)
u8 audit_clamp_byte_low = 0
u8 audit_clamp_byte_high = 2
u16 audit_clamp_word_low = 0
u16 audit_clamp_word_high = 2
s8 audit_clamp_signed_byte_low = -2
s8 audit_clamp_signed_byte_high = 2
s16 audit_clamp_signed_word_low = -2
s16 audit_clamp_signed_word_high = 2
bcd24 audit_clamp_bcd_low = 0
bcd24 audit_clamp_bcd_high = 2
u8 audit_clamp_byte = clamp(audit_math_byte_a, audit_clamp_byte_low, audit_clamp_byte_high)
u16 audit_clamp_word = clamp(audit_math_word_a, audit_clamp_word_low, audit_clamp_word_high)
s8 audit_clamp_signed_byte = clamp(audit_math_signed_byte_a, audit_clamp_signed_byte_low, audit_clamp_signed_byte_high)
s16 audit_clamp_signed_word = clamp(audit_math_signed_word_a, audit_clamp_signed_word_low, audit_clamp_signed_word_high)
bcd24 audit_clamp_bcd = clamp(audit_math_bcd_a, audit_clamp_bcd_low, audit_clamp_bcd_high)
u8 audit_distance_signed_byte = distance(audit_math_signed_byte_a, audit_math_signed_byte_b)
u16 audit_distance_signed_word = distance(audit_math_signed_word_a, audit_math_signed_word_b)
u16 audit_distance_mixed_byte = distance(audit_math_signed_byte_a, audit_math_byte_a)
u16 audit_distance_mixed_word = distance(audit_math_signed_word_a, audit_math_byte_a)
u16 audit_distance_unsigned_byte_signed_word = distance(audit_math_byte_a, audit_math_signed_word_a)
u16 audit_distance_signed_word_unsigned_byte = distance(audit_math_signed_word_a, audit_math_byte_a)
bcd24 audit_distance_unsigned_word_signed_byte = distance(audit_math_word_a, audit_math_signed_byte_a)
bcd24 audit_distance_signed_byte_unsigned_word = distance(audit_math_signed_byte_a, audit_math_word_a)
bcd24 audit_distance_unsigned_word_signed_word = distance(audit_math_word_a, audit_math_signed_word_a)
bcd24 audit_distance_signed_word_unsigned_word = distance(audit_math_signed_word_a, audit_math_word_a)
p8 audit_sqrt_fixed_point = sqrt_fixed_point[144]
p8 audit_sqrt_fixed_point_max = sqrt_fixed_point_max
u8 audit_sqrt_integer = sqrt_integer[144]
u8 audit_sqrt_integer_max = sqrt_integer_max
u16 audit_sqrt_two_times_int = sqrt_two_times_int[144]
u16 audit_sqrt_two_times_int_max = sqrt_two_times_int_max
p16 audit_sqrt_two_times_fixed = sqrt_two_times_fixed[144]
p16 audit_sqrt_two_times_fixed_max = sqrt_two_times_fixed_max
set_channel_a_pitch(1)
set_channel_b_pitch(1)
set_channel_c_pitch(1)
set_channel_a_volume(1)
set_channel_b_volume(1)
set_channel_c_volume(1)
set_channel_a_env_mode()
set_channel_b_env_mode()
set_channel_c_env_mode()
set_noise_period(1)
_configure_mixer()
enable_channel_a_tone()
enable_channel_b_tone()
enable_channel_c_tone()
enable_channel_a_noise()
enable_channel_b_noise()
enable_channel_c_noise()
disable_channel_a_tone()
disable_channel_b_tone()
disable_channel_c_tone()
disable_channel_a_noise()
disable_channel_b_noise()
disable_channel_c_noise()
set_envelope_period(1)
_convert_ms_to_period(1)
set_envelope_ramp_ms(1)
trigger_envelope()
set_envelope_shape(ENV_FALL_TRI)
; Exercise every current public audio playback overload.
play_only_note_left(1, ENV_FALL_TRI, 1)
play_only_note_left(1, 1)
play_only_note_right(1, ENV_FALL_TRI, 1)
play_only_note_right(1, 1)
play_only_note_center(1, ENV_FALL_TRI, 1)
play_only_note_center(1, 1)
play_only_noise_left(1, ENV_FALL_TRI, 1)
play_only_noise_left(1, 1)
play_only_noise_right(1, ENV_FALL_TRI, 1)
play_only_noise_right(1, 1)
play_only_noise_center(1, ENV_FALL_TRI, 1)
play_only_noise_center(1, 1)
play_note_left(1, ENV_FALL_TRI, 1)
play_note_left(1, 1)
play_note_right(1, ENV_FALL_TRI, 1)
play_note_right(1, 1)
play_note_center(1, ENV_FALL_TRI, 1)
play_note_center(1, 1)
play_noise_left(1, ENV_FALL_TRI, 1)
play_noise_left(1, 1)
play_noise_right(1, ENV_FALL_TRI, 1)
play_noise_right(1, 1)
play_noise_center(1, ENV_FALL_TRI, 1)
play_noise_center(1, 1)
play_complex_sound(%00111000, ENV_FALL_TRI, 1, 1, 1, 1, 1)
play_major_chord(1, ENV_FALL_TRI, 1)
play_major_chord(1, 1)
play_minor_chord(1, ENV_FALL_TRI, 1)
play_minor_chord(1, 1)
u16 audit_interval = get_major_third(1) + get_minor_third(1) + get_perfect_fifth(1)
draw_bios_logo()
wait_n_irqs(1)
clear_scrollable_area()
_draw_glyph_run(1, 1, 1)
display_text("A", 1, 1)
display_text('A', 1, 1)
_two_plane_bitmap_copy(1, 1, 1, 1, 1, 1)
draw_tile(audit_tile, 1, 1)
draw_sprite(audit_sprite, 1, 1)
draw_bitmap(audit_bitmap, 1, 1)
read_controller()
is_up_pressed()
is_down_pressed()
is_left_pressed()
is_right_pressed()
is_a_pressed()
is_b_pressed()
is_start_pressed()
is_select_pressed()
enable_fixed_window()
disable_fixed_window()
enable_swap_planes()
disable_swap_planes()
enable_display_blank()
disable_display_blank()
set_x_scroll(1)
set_y_scroll(1)
set_x_y_scroll(1, 1)
_set_fb_x_pos(1, true)
_set_fb_y_pos(1)
read_framebuffer_byte(true, 1, 1)
write_framebuffer_byte(true, 1, 1, 1)
u16 audit_ref = 0
asm(
 lda CHANNEL_A_TONE_FINE_ADDR
)
asm(
 lda CHANNEL_A_TONE_COARSE_ADDR
)
asm(
 lda CHANNEL_A_ENV_VOL_ADDR
)
asm(
 lda CHANNEL_B_TONE_FINE_ADDR
)
asm(
 lda CHANNEL_B_TONE_COARSE_ADDR
)
asm(
 lda CHANNEL_B_ENV_VOL_ADDR
)
asm(
 lda CHANNEL_C_TONE_FINE_ADDR
)
asm(
 lda CHANNEL_C_TONE_COARSE_ADDR
)
asm(
 lda CHANNEL_C_ENV_VOL_ADDR
)
asm(
 lda NOISE_PERIOD_ADDR
)
asm(
 lda MIXER_ADDR
)
asm(
 lda ENV_PERIOD_FINE_ADDR
)
asm(
 lda ENV_PERIOD_COARSE_ADDR
)
asm(
 lda ENV_SHAPE_ADDR
)
asm(
 lda mixer
)
asm(
 lda ENV_FALL_SAW
)
asm(
 lda ENV_FALL_LO
)
asm(
 lda ENV_FALL_TRI
)
asm(
 lda ENV_FALL_HI
)
asm(
 lda ENV_RISE_SAW
)
asm(
 lda ENV_RISE_HI
)
asm(
 lda ENV_RISE_TRI
)
asm(
 lda ENV_RISE_LO
)
asm(
 lda current_envelope
)
audit_ref = @NOTE_C
audit_ref = @NOTE_C_SHARP
audit_ref = @NOTE_D
audit_ref = @NOTE_D_SHARP
audit_ref = @NOTE_E
audit_ref = @NOTE_F
audit_ref = @NOTE_F_SHARP
audit_ref = @NOTE_G
audit_ref = @NOTE_G_SHARP
audit_ref = @NOTE_A
audit_ref = @NOTE_A_SHARP
audit_ref = @NOTE_B
asm(
 lda IRQ_WAIT_ADDR
)
asm(
 lda IRQ_COUNTER_LO_MID
)
asm(
 lda IRQ_COUNTER_LO
)
seed_pseudorandom_state($1234)
u8 audit_random_byte = get_pseudorandom_byte()
u16 audit_random_word = get_pseudorandom_word()
seed_pseudorandom_state()
asm(
 lda RANDOM_STATE_LO
)
asm(
 lda RANDOM_STATE_HI
)
audit_ref = @_glyph_descriptor
asm(
 lda CONTROLLER_ADDR
)
audit_ref = @font_space
audit_ref = @font_digit_zero
audit_ref = @font_digit_one
audit_ref = @font_digit_two
audit_ref = @font_digit_three
audit_ref = @font_digit_four
audit_ref = @font_digit_five
audit_ref = @font_digit_six
audit_ref = @font_digit_seven
audit_ref = @font_digit_eight
audit_ref = @font_digit_nine
audit_ref = @font_upper_a
audit_ref = @font_upper_b
audit_ref = @font_upper_c
audit_ref = @font_upper_d
audit_ref = @font_upper_e
audit_ref = @font_upper_f
audit_ref = @font_upper_g
audit_ref = @font_upper_h
audit_ref = @font_upper_i
audit_ref = @font_upper_j
audit_ref = @font_upper_k
audit_ref = @font_upper_l
audit_ref = @font_upper_m
audit_ref = @font_upper_n
audit_ref = @font_upper_o
audit_ref = @font_upper_p
audit_ref = @font_upper_q
audit_ref = @font_upper_r
audit_ref = @font_upper_s
audit_ref = @font_upper_t
audit_ref = @font_upper_u
audit_ref = @font_upper_v
audit_ref = @font_upper_w
audit_ref = @font_upper_x
audit_ref = @font_upper_y
audit_ref = @font_upper_z
audit_ref = @font_lower_a
audit_ref = @font_lower_b
audit_ref = @font_lower_c
audit_ref = @font_lower_d
audit_ref = @font_lower_e
audit_ref = @font_lower_f
audit_ref = @font_lower_g
audit_ref = @font_lower_h
audit_ref = @font_lower_i
audit_ref = @font_lower_j
audit_ref = @font_lower_k
audit_ref = @font_lower_l
audit_ref = @font_lower_m
audit_ref = @font_lower_n
audit_ref = @font_lower_o
audit_ref = @font_lower_p
audit_ref = @font_lower_q
audit_ref = @font_lower_r
audit_ref = @font_lower_s
audit_ref = @font_lower_t
audit_ref = @font_lower_u
audit_ref = @font_lower_v
audit_ref = @font_lower_w
audit_ref = @font_lower_x
audit_ref = @font_lower_y
audit_ref = @font_lower_z
audit_ref = @font_at
audit_ref = @font_question
audit_ref = @font_colon
audit_ref = @font_comma
audit_ref = @font_period
audit_ref = @font_exclamation
asm(
 lda LCD_CON_ADDR
)
asm(
 lda LCD_CON_BUFFER_ADDR
)
asm(
 lda X_SCROLL_ADDR
)
asm(
 lda Y_SCROLL_ADDR
)
asm(
 lda X_POS_ADDR
)
asm(
 lda Y_POS_ADDR
)
asm(
 lda R_DAT_ADDR
)
asm(
 lda W_DAT_ADDR
)
asm(
 lda audit_ref
)
