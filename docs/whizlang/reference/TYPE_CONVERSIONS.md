<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang primitive type conversions

See the [language guide](../WHIZLANG.md#type-conversions) for conversion syntax and the
[string and array conversion overview](../WHIZLANG.md#string-and-8-bit-array-conversions).

This table defines explicit conversion behavior for each primitive-type pairing.
Aliases follow their canonical types.
Character conversions do not validate whether a selector has a glyph. In the table, hexadecimal
inputs are illustrative underlying values interpreted as the row's source type, not literal operand
syntax. A `b1` exists only as a bitfield member; there is no standalone `b1` literal. A conversion
to `b1` produces a temporary value that can be used in an expression or assigned to a bitfield
member, but cannot be stored in a standalone `b1` variable.

Before any explicit conversion from `b8`, canonicalize its byte if necessary: $00 stays $00 and
every nonzero value becomes $01. This uses the behavior specified for explicit `u8`-to-`b8`
conversion as an internal step; it does not invoke the existing implicit assignment conversion.

A new `f8` value produced by conversion has no named fields; its bits are accessible by indices
0–7. Assigning a converted value to an existing named bitfield keeps the destination's field names.

Explicit conversion from one type to the same type raises a warning at compile time and leaves the value unchanged, except that a `b8` is canonicalized first.

Conversions between different types follow the rules outlined in the table below. When converting integers to fixed point, preserve the integer value within the representable range. Above the largest representable integer, use the closest positive value representable by the target fixed-point type.

## `bcd24` conversions

Conversions to `bcd24` accept runtime values and indexed operands. Conversions from `bcd24` to other types currently require a named constant operand; same-type conversion also accepts runtime values.
Conversions use the numeric value. When reading a suffix-form value, ignore its `$FF` suffix.
Conversions to `bcd24` produce a normal six-digit value, so assigning one replaces any suffix in
the destination. Use the byte accessors to work with the underlying packed representation.

| Source | Target | Behavior |
| --- | --- | --- |
| `u8`, `u16` | `bcd24` | Preserve the integer value. |
| `s8`, `s16` | `bcd24` | Use the absolute integer value. |
| `p8`, `p16` | `bcd24` | Discard the fractional part. |
| `b8`, `b1` | `bcd24` | Convert false to zero and true to one, canonicalizing `b8` if needed. |
| `bcd24` | `u8`, `u16`, `s8`, `s16` | Preserve the value if it fits; otherwise clamp to the target's maximum. |
| `bcd24` | `p8`, `p16` | Preserve the integer value if it fits; otherwise clamp to the target's maximum. |
| `bcd24` | `b8`, `b1` | Convert numeric zero to false and any other value to true. |
| `c8`, `f8` | `bcd24` | Reject. |
| `bcd24` | `c8`, `f8` | Reject. |
| `bcd24` | `bcd24` | Preserve all three bytes, including any suffix; warn about the same-type conversion. |

## Implemented conversions

| Source | Target | Behavior | Examples |
| --- | --- | --- | --- |
| `b1` | `b8` | Use the `b1` as bit 0 of the `b8` byte. Pad with zeroes for the remaining bits. | `flags[ready][b8] -> $01` when `ready` is set; otherwise `$00` |
| `b1` | `u8`, `s8`, `p8`, `c8`, `f8`, `u16`, `s16`, `p16` | Implicitly convert to `b8`, then follow its conversion rules to the target type. | `flags[ready][u8] -> $01` when `ready` is set; otherwise `$00` |
| `b8`, `u8`, `s8`, `p8`, `c8`, `f8`, `u16`, `s16`, `p16` | `b1` | Canonicalize to `b8`, then use bit 0 as the `b1` value. | `$08[b1] -> 1`; `$00[b1] -> 0` |
|||||
| `b8` | `p8` | Use the underlying byte value ($0 for `false`, $1 for `true`) as the high nibble; low nibble is $0. | `$01[p8] -> $10`; `$00[p8] -> $00` |
| `b8` | `u8`, `s8`, `c8`, `f8` | Use the underlying byte value ($00 for `false`, $01 for `true`). | `$01[u8] -> $01`;`$00[c8] -> $00` |
| `b8` | `p16` | Use the underlying byte value ($00 for `false`, $01 for `true`) as the high byte; low byte is $00. | `$01[p16] -> $0100`; `$00[p16] -> $0000` |
| `b8` | `u16`, `s16` | Use the underlying byte value ($00 for `false`, $01 for `true`) as the low byte; high byte is $00. | `$01[u16] -> $0001`; `$00[s16] -> $0000` |
| `u8`, `s8`, `p8`, `c8`, `f8`, `u16`, `s16`, `p16` | `b8` | Return `false` ($00) for zero and `true` ($01) for any nonzero value. | `$08[b8] -> $01`; `$0000[b8] -> $00` |
|||||
| `c8` | `u8`, `s8`, `p8`, `f8` | Use the underlying byte value. | `$41[u8] -> $41`; `$41[s8] -> $41` |
| `c8`, `f8` | `u16`, `s16`, `p16` | Rejected by the compiler as an error. | `$41[u16] -> error`; `$41[p16] -> error` |
| `u8`, `s8`, `p8`, `f8` | `c8` | Use the underlying byte value. | `$41[c8] -> $41`; `$08[c8] -> $08` |
| `u16`, `s16`, `p16` | `c8`, `f8` | Rejected by the compiler as an error. | `$0041[c8] -> error`; `$2009[f8] -> error` |
|||||
| `f8` | `u8`, `s8`, `p8` | Use the underlying byte value. | `$41[u8] -> $41`; `$41[s8] -> $41` |
| `u8`, `s8`, `p8` | `f8` | Use the underlying byte value. | `$41[f8] -> $41`; `$08[f8] -> $08` |
|||||
| `u8` | `s8` | Preserve the integer value if representable; otherwise 127 ($7F). | `$7F[s8] -> $7F`; `$80[s8] -> $7F` |
| `u8`, `u16` | `p8` | Preserve the integer value from 0 to 15; above that, 15.9375 ($FF). | `$0F[p8] -> $F0`; `$0010[p8] -> $FF` |
| `u8` | `u16`, `s16` | Source `u8` becomes the low byte; high byte is $00. | `$41[u16] -> $0041`; `$41[s16] -> $0041` |
| `u8` | `p16` | Preserve the integer value as `p16` fixed point. Source `u8` becomes the high byte; low byte is $00. | `$01[p16] -> $0100`; `$FF[p16] -> $FF00` |
|||||
| `s8` | `u8` | Absolute value (always non-negative). | `$7F[u8] -> $7F`; `$FF[u8] -> $01` |
| `s8`, `s16` | `p8` | Use the absolute value from 0 to 15; 15.9375 ($FF) if the magnitude is greater. | `$0F[p8] -> $F0`; `$FFF6[p8] -> $A0`; `$0010[p8] -> $FF` |
| `s8` | `s16` | Preserve the integer value and sign. Use the `s8` byte as the low byte; the high byte is $FF for negative values and $00 otherwise. | `$7F[s16] -> $007F`; `$FF[s16] -> $FFFF`; `$80[s16] -> $FF80` |
| `s8` | `u16` | Implicitly convert to `u8` for the low byte; high byte is $00. | `$41[u16] -> $0041`; `$FF[u16] -> $0001` |
| `s8` | `p16` | Use the absolute integer value as `p16` fixed point. The absolute value becomes the high byte; low byte is $00. | `$01[p16] -> $0100`; `$FF[p16] -> $0100`; `$80[p16] -> $8000` |
|||||
| `p8` | `u8`, `s8`, `u16`, `s16` | Discard the fractional part. For a 16-bit target, the high byte is $00. | `$0F[u8] -> $00`; `$F0[u16] -> $000F` |
| `p8` | `p16` | Convert the fixed-point scale to `p16` and pad with zeroes. | `$0F[p16] -> $00F0` |
|||||
| `u16`, `s16` | `u8` | Use the integer value for `u16` or the absolute value for `s16`; if it exceeds 255, use 255 ($FF). | `$0041[u8] -> $41`; `$FFBF[u8] -> $41`; `$0100[u8] -> $FF` |
| `u16` | `s8` | Preserve the integer value if representable; otherwise 127 ($7F). | `$0041[s8] -> $41`; `$1234[s8] -> $7F` |
| `u16` | `s16` | Preserve the integer value if representable; otherwise 32767 ($7FFF). | `$1234[s16] -> $1234`; `$8000[s16] -> $7FFF` |
| `u16` | `p16` | Preserve the integer value from 0 to 255; above that, 255.99609375 ($FFFF). | `$0041[p16] -> $4100`; `$2345[p16] -> $FFFF` |
|||||
| `s16` | `s8` | Preserve the integer value from -128 to 127; otherwise -128 ($80) or 127 ($7F), whichever is closest. | `$FF80[s8] -> $80`; `$0080[s8] -> $7F` |
| `s16` | `u16` | Absolute value (always non-negative). | `$0041[u16] -> $0041`; `$FFBF[u16] -> $0041` |
| `s16` | `p16` | Absolute value from 0 to 255; 255.99609375 ($FFFF) if out of range. | `$FFBF[p16] -> $4100`; `$0100[p16] -> $FFFF` |
|||||
| `p16` | `u8`, `u16`, `s16` | Discard the fractional part. For a 16-bit target, the high byte is $00. | `$4101[u8] -> $41`; `$FFFF[s16] -> $00FF` |
| `p16` | `s8` | Discard the fractional part from 0 to 127; above that, 127 ($7F). | `$7FFF[s8] -> $7F`; `$8000[s8] -> $7F` |
| `p16` | `p8` | Preserve the value from 0 to 15.9375, discarding fractional precision that does not fit; above 15.9375, 15.9375 ($FF). | `$0A80[p8] -> $A8`; `$1000[p8] -> $FF` |
