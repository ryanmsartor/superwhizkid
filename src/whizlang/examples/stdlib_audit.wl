; Copyright (c) 2026 Ry
; SPDX-License-Identifier: GPL-2.0-or-later
; Exercises the public functions and constants in the standard library.
; Mostly used to test maximum ROM, RAM, and CPU consumption of the standard library.

import audio
import graphics
import controller
import default_font
import lcd_control
import random
import time
import text
const tile audit_tile = [00000000 00000000 00000000 00000000 00000000 00000000 00000000 00000000]
const sprite audit_sprite = [0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000 0000000000000000]
const bitmap audit_bitmap = [8 1 0 0]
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
