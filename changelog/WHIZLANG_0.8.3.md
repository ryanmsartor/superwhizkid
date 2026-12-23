<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang 0.8.3 changes

This document summarizes user-visible WhizLang API and functionality changes in the current
tree (version 0.8.3) compared with the previous superwhizkid release tag, v0.8.1. It intentionally
omits implementation-only refactors and individual optimization commits unless they change
documented behavior, limits, or generated output.

## Language and types

- Added integer bitwise operators `&`, `|`, `<<`, and `>>`, plus compound assignments `&=`,
  `|=`, `<<=`, and `>>=`.
- Added `and`, `or`, and `not` as aliases for `&&`, `||`, and `!`.
- Added typed scalar literals such as `25[u8]`, `25[u16]`, `-25[s8]`, `1.5[p8]`,
  `123[bcd24]`, and `'A'[c8]`.
  - Typed literals retain their exact type during overload selection.
  - Values outside the target type's range are rejected.
- Added zero-valued graphics literals: `0[glyph]`, `0[tile]`, and `0[sprite]`.
- Graphics values can now be compared with zero to test whether every stored byte is zero.
- Added numeric byte indexing for mutable and constant `glyph` and `tile` values. Reads,
  writes, compound updates, dynamic indexes, and address-taking are supported subject to the
  normal mutability and bounds rules.
- Added signed-magnitude accessors: `s8[abs] -> u8` and `s16[abs] -> u16`, including correct
  behavior for `-128` and `-32768`.
- Added tile plane-value accessors:
  - `tile[g0]` returns storage bytes 0–7 as a `glyph`.
  - `tile[g1]` returns storage bytes 8–15 as a `glyph`.
  - These differ from `[p0]` and `[p1]`, which are graphics-bank base addresses.
- Added direct indexed writes for `f8` bit values, including dynamic byte expressions.
- Strengthened direct comparison and Boolean-bit code generation without changing source-level
  truth semantics.

## Standard libraries

- Added `math`, with `abs`, `min`, `max`, and `clamp` overloads for supported numeric types.
- Added `collision`, including collision-mask creation, an 8×8 coarse collision check, and
  horizontal/vertical glyph shifting.
- Expanded `audio` with exclusive and mixable note/noise playback, envelope-shaped playback
  overloads, a configurable complex sound, musical intervals, and chord helpers.
- Added `PaddleMate` as a substantial integrated example and expanded `stdlib_audit.wl` to cover
  the current math and collision APIs.
- Added `fill_fixed_window` and `draw_horizontal_div` to `graphics`.

## Breaking and migration notes

### Controller library

`controller.wl` now maintains a shared controller state:

- v0.8.1: `f8 read_controller()` returned a value, and each `is_*_pressed` helper accepted an
  `f8` argument.
- 0.8.3: `void read_controller()` updates shared state, and each predicate takes no arguments.

Migrate code by calling `read_controller()` once and then calling `is_*_pressed()` without the
old state argument.

### Graphics compositor initialization

The compositor helpers `composite_small_object` and `composite_large_object` were renamed to
`init_small_object` and `init_large_object`. Their parameter and record behavior otherwise
retains the same role.

## Cartridge building and ROM use

- Added automatic ROM banking when a generated program does not fit the 32 KiB flat layout.
- The builder now selects the smallest supported banked image for eligible functions and
  constant data, while keeping interrupt-reachable code in the fixed bank.
- Added conservative bank-call stack checks for foreground calls, BIOS service use, callbacks,
  and an NMI interrupting an IRQ.
- Added guarded support for moving functions that use eligible inline assembly, proven fixed
  BIOS inputs, and selected fixed ROM graphics/compositor paths.
- Added `--rom-inventory` reporting for generated function sizes, references, direct IRQ/NMI
  reachability, and final bank placements.
- Added `--reserve-full-font-space`; the builder still reserves the full font automatically
  when it supplies the implicit default font.
- Output ROMs are still replaced only after compilation, linking, layout validation, and
  checksum installation succeed.
- Builds that fit the flat layout retain the original 32 KiB layout.

## Allocation and generated-code behavior

- BIOS service RAM is reserved on demand after reachability pruning instead of reserving every
  service's workspace.
- Numeric RAM operands and zero-page indirect pointers in inline assembly are included in
  conservative reservation analysis.
- Compiler scratch is reserved before bulk allocations.
- Generated code avoids unnecessary multi-byte staging, uses immediate index arithmetic where
  safe, branches directly from comparisons, and improves several `f8`, bitwise, `bcd24`, and
  graphics paths.
- The glyph-shift helpers use direct per-row shifts and source indexing rather than repeated
  outer shift loops.

These are output-size and runtime-performance changes; they do not add host-emulator behavior to
the language.

## VS Code tooling

- Added graphic-pixel coloring and malformed-row diagnostics.
- Added commands for square graphics-font mode and an interactive graphics drawer.
- The drawer supports glyph, tile, sprite, and bitmap literals, live document updates, rectangular
  selection, copy/paste, erase, and pixel-value selection.
- Added bitmap canvas creation and resize assistance while preserving existing separators where
  possible.
- Expanded compiler diagnostics and symbol support for the newer syntax and accessors.

## Documentation and validation

- Added banked-ROM validation evidence for synthetic 256 KiB and 512 KiB builds and an expanded
  PaddleMate case.
- Added a standard-library reference and editor-tooling reference.
- Corrected and completed per-type bracket-accessor tables, including `bcd24`, signed magnitude,
  tile `g0`/`g1`, and selector-bank access.
- The standard-library audit cartridge remains the broad build/import coverage target for the
  public library surface.

