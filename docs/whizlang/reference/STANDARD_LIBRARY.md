<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang standard-library reference

Import a library by name:

```whizlang
import graphics
import audio
```

Imports use source-file inclusion rather than namespaces. Functions and globals with the same
name can therefore collide. APIs below omit internal helpers whose names begin with `_`.

## `audio`

- Channel setup: `set_channel_a_pitch`, `set_channel_b_pitch`, `set_channel_c_pitch`,
  `set_channel_a_volume`, `set_channel_b_volume`, `set_channel_c_volume`, and
  `set_channel_a_env_mode`, `set_channel_b_env_mode`, `set_channel_c_env_mode`.
- Noise and envelope: `set_noise_period`, `set_envelope_period`, `set_envelope_ramp_ms`,
  `set_envelope_shape`, and `trigger_envelope`.
- Mixer bits: `enable_channel_a_tone`, `enable_channel_b_tone`, `enable_channel_c_tone`,
  `disable_channel_a_tone`, `disable_channel_b_tone`, `disable_channel_c_tone`,
  `enable_channel_a_noise`, `enable_channel_b_noise`, `enable_channel_c_noise`,
  `disable_channel_a_noise`, `disable_channel_b_noise`, and `disable_channel_c_noise`.
- Exclusive playback: `play_only_note_left`, `play_only_note_right`, `play_only_note_center`,
  `play_only_noise_left`, `play_only_noise_right`, and `play_only_noise_center`.
- Layerable playback: `play_note_left`, `play_note_right`, `play_note_center`,
  `play_noise_left`, `play_noise_right`, and `play_noise_center`.
- Each playback helper has overloads for `(period, volume)` and
  `(period, envelope_shape, envelope_ramp_ms)`.
- Full controls: `play_complex_sound(mixer_state, envelope_shape, envelope_ramp_ms, period_a,
  period_b, period_c, noise_period)`.
- Music helpers: `get_major_third`, `get_minor_third`, `get_perfect_fifth`, `play_major_chord`,
  and `play_minor_chord`. Chord helpers accept either a `u8` volume or an `f8` envelope plus
  a `u16` ramp duration.

## `collision`

- `glyph get_collision_mask(tile image)` combines both tile planes into one collision mask.
- `b8 might_collide(x_one, y_one, x_two, y_two)` is a coarse bounding check for 8×8 objects.
- `u8 are_colliding(...)` has overloads that accept two `glyph` values or two `tile` values,
  each with an `x, y` position. It returns `0` for no contact, `1` for horizontal or vertical
  pixel contact, and `2` for overlapping pixels. Overlap takes precedence; diagonal-only contact
  returns `0`. The graphics parameters are read-only, so constant and mutable graphics are accepted.
- `shift_glyph_left`, `shift_glyph_right`, `shift_glyph_up`, and `shift_glyph_down` each accept
  a `glyph` and a `u8` shift count and return a shifted `glyph`.
- `glyph get_shifted_glyph(glyph image, s8 x, s8 y)` shifts in both directions.

## `controller`

`read_controller()` refreshes the library's shared controller state. The predicate helpers
`is_up_pressed`, `is_down_pressed`, `is_left_pressed`, `is_right_pressed`, `is_a_pressed`,
`is_b_pressed`, `is_start_pressed`, and `is_select_pressed` take no parameters and return `b8`.

## `graphics`

- Drawing: `clear_scrollable_area`, `clear_background_map`, `draw_tile`, `draw_sprite`,
  `draw_bitmap`, `fill_area`, `fill_fixed_window`, `draw_horizontal_div`, and
  `clear_fixed_window`.
- Command and literal streams: `draw_tiles_from_command_stream`,
  `draw_background_map_from_command_stream`, `draw_tiles_from_literal_stream`, and
  `draw_background_map_from_literal_stream`.
- Selector bank: `set_graphics_bank_bases`.
- Compositor: `disable_all_compositor_records`, `init_small_object`, `init_large_object`,
  `move_small_object`, `move_large_object`, `enable_small_object_bg_composition`,
  `enable_large_object_bg_composition`, `disable_small_object_composition`,
  `disable_small_object_bg_composition`, `disable_large_object_composition`,
  `disable_large_object_bg_composition`, and `process_compositor_records`.

## `lcd_control`

- Display: `enable_fixed_window`, `disable_fixed_window`, `enable_swap_planes`,
  `disable_swap_planes`, `enable_display_blank`, and `disable_display_blank`.
- Scroll: `set_x_scroll`, `set_y_scroll`, and `set_x_y_scroll`.
- Framebuffer: `read_framebuffer_byte` and `write_framebuffer_byte`.

## `math`

All overloads preserve their operand type unless noted.

- `abs(s8) -> u8`, `abs(s16) -> u16`
- `min` and `max` for `u8`, `u16`, `s8`, `s16`, and `bcd24`
- `clamp` for `u8`, `u16`, `s8`, `s16`, and `bcd24`
- `sign` for `u8`, `u16`, `s8`, `s16`, `p8`, `p16`, and `bcd24`
- `distance` for `u8`, `u16`, `s8`, `s16`, `p8`, `p16`, and `bcd24`, with signed/unsigned
  mixed overloads where the result can be represented by `u16` or `bcd24`

## `random`

- `seed_pseudorandom_state(u16 seed)`
- `seed_pseudorandom_state()` seeds from runtime state.
- `get_pseudorandom_byte() -> u8`
- `get_pseudorandom_word() -> u16`

## `text`

- `draw_bios_logo`
- `display_text(str, x, y)` and `display_text(c8, x, y)`
- `display_score(bcd24, x, y)`

## `time`

`wait_n_irqs` has `u8` and `u16` overloads for short and long IRQ-count waits.

## `default_font`

`default_font` contains positioned `glyph` assets rather than public functions. It is imported
automatically by the cartridge builder when the source supplies no positioned glyphs.

