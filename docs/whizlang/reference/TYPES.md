<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang type reference

This reference describes each WhizLang type. The [language guide](../WHIZLANG.md#types)
provides the overview and type tables.
Each section below also includes a bracket-accessor table. These tables cover contextual
indexing and properties; postfix type notation such as `25[u16]` is a typed literal or
conversion, not an accessor of the resulting value.

## `arr` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[index]` | Element type | Read/write the indexed element; the index skips the one-byte length prefix. |
| `[len]` | `u8` | Read the current element count. Read-only. |

The `arr` type represents a sequence of elements of the same type, stored as `[length][element 0][element 1]...`. The one-byte prefix contains the number of elements, not the number of payload bytes, and supports 0–255 elements. Arrays have fixed storage determined at declaration. `numbers[len]` accesses the prefix as a `u8`; numeric indexing starts at zero and skips the prefix. For multi-byte elements, the payload uses each element's full storage size. `@numbers` addresses the prefix byte. A `const` array of scalar elements uses this same layout in ROM; its elements must be constant expressions and its storage is emitted when referenced.
For a `const` scalar array, a read through a compile-time numeric index is emitted as an
immediate element value rather than ROM storage for the whole array. Literal indexes, named
unsigned constants, and constant arithmetic expressions use this sparse path. Taking an element
address, using a dynamic index, copying the whole array, or iterating over the array retains
the full `[length][elements...]` layout in ROM.

Collection literals may separate elements with whitespace, commas, or both. Expressions are
parsed normally: `[1 - 2]` contains one expression, while `[1, -2]` contains two elements. Use a
comma where an operator or postfix expression would otherwise join adjacent elements. This also
applies to packed tile and glyph literals.

`len` is contextual: inside an array or string index it selects the prefix, even if a variable named `len` exists. Array and string lengths are read-only through this accessor; assignment, compound assignment, increment, and decrement are errors. A whole-collection copy can still change the destination length. Inline assembly and raw addresses can bypass these checks.

Provably out-of-bounds indexes are compile-time errors, including simple constant expressions
outside a known capacity. Dynamic indexes are not checked at runtime. A mutable array's current
length can be shorter than its capacity after assignment, so callers must keep indexes below the
current length as well as within the allocated storage.

A mutable string or array can also be initialized from a named collection of the same type. The
new value gets the source's capacity and an independent copy of its current length and elements;
later changes to either value do not affect the other. Initializing from a collection parameter is
rejected because its capacity is unknown. Constant collections may be initialized from other
constant collections.

```whizlang
str message = "Hello"
str message_copy = message
arr u16 original = [1, 2]
arr u16 independent = original
```

Whole-array and whole-string assignments copy the source's current length and elements into the
existing destination storage. The destination must be a named mutable collection; the source must
be a named collection or, for strings, a literal. Array element types must match. The compiler
accepts the copy only when it knows that the source's maximum capacity fits the destination's
capacity, as determined by their initializers. It rejects assignments involving collection
parameters because their capacities are not known, even if the current values might fit. Direct
list-literal assignment is not supported. A shorter copy changes the destination length but does
not clear the remaining storage. Programs that modify a prefix through raw memory must keep it within the allocated capacity;
copies rely on that invariant.

EXAMPLE:

declaration and assignment:
```whizlang
arr u8 numbers = [1, 2, 3]
u8 count = numbers[len]               ; count is 3
```

accessing and changing elements:
```whizlang
numbers[0] = 10                      ; numbers now [10, 2, 3]
numbers[2] = numbers[0] + numbers[1] ; numbers now [10, 2, 12]
```

## `b1` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | `b1` is not a standalone value and has no direct bracket accessor. Access it through an `f8` field. |

A `b1` is a single Boolean bit in an [`f8` bitfield](#f8-type). It cannot be declared as a standalone variable.

## `b8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | No bracketed accessors are defined. |

A `b8` is a one-byte Boolean value. Its canonical values are 0 and 1, also written as `false` and `true`.

## `bcd24` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[lo]` | `u8` | Raw least-significant byte at offset 0, including `$FF` for a suffix value. |
| `[mid]` | `u8` | Middle packed decimal pair. |
| `[hi]` | `u8` | Most-significant packed decimal pair for ordinary values. |

`bcd24` stores two decimal digits per byte. A normal value ranges from 0 to 999999.
The least significant pair occupies the lowest address, followed by the middle and most
significant pairs. Decimal literals specify the numeric value. A six-digit hexadecimal literal
in a `bcd24` context specifies the packed bytes directly, in high-to-low order. Four decimal
digits followed by `FF` provide an unprefixed spelling for the suffix form:

```whizlang
bcd24 score = 654321             ; stored as $21, $43, $65
bcd24 same = $654321             ; same packed bytes
bcd24 score_with_suffix = 1234FF ; stored as $FF, $34, $12
bcd24 same_suffix = 0x1234FF     ; also $1234FF or [$12, $34, $FF]
score_with_suffix += 1           ; now [$12, $35, $FF]
```

Use leading zeroes to specify all four digits before an unprefixed `FF`, for example `0042FF`.
Letter case and digit-separating underscores are allowed. The six-digit hexadecimal form is
interpreted as packed bytes only when used as a `bcd24` value or arithmetic operand; shorter
hexadecimal literals retain their ordinary numeric meaning. Thus `$001234` represents decimal
1234 in a `bcd24`, while `$1234` represents decimal 4660. Other types continue to interpret
hexadecimal literals as ordinary numbers. The bracketed form lists three packed bytes in
most-to-least significant order.

Each nibble must be a decimal digit, except that the least significant byte may be `$FF`.
This suffix is preserved by arithmetic; the other two bytes represent a four-digit value.
The right operand contributes its numeric value, ignoring its own suffix. `+` and `-` are
available as expressions with a `bcd24` value or BCD literal on the left, and as `+=`, `-=`,
`++`, and `--` updates on named variables. Results wrap modulo 1000000 normally or modulo
10000 when the left value has a suffix. Out-of-range integer and invalid packed-byte
initializers are errors. The compiler checks constant `bcd24` arithmetic for overflow or
underflow, including values obtained from indexed constant collections, bitfield members, and
conversions; runtime operations wrap.
Multiplication and division accept `bcd24` values and integer literals from 0 through 999999,
including in `*=` and `/=` updates. Division truncates fractional digits; division by zero
produces zero. Remainder (`%` and `%=`) accepts a `bcd24` value or an integer literal as the
divisor. A zero divisor produces zero, preserving the left value’s suffix.

`bcd24` supports named variables and constants, copying, `+` and `-`
expressions, and `+=`, `-=`, `++`, and `--` updates. The right operand of `+=` and `-=`
can be a `bcd24` expression or a nonnegative integer literal; it is evaluated once.
Parameters and arrays are supported. `bcd24` values support `==`, `!=`, `<`, `>`, `<=`, and `>=`
comparisons with other `bcd24` values or integer literals from 0 through 999999. These compare
represented numeric values, so a four-digit value using the `$FF` suffix compares numerically
with an ordinary six-digit value. Functions can
return `bcd24`; a result can initialize or be assigned to an existing value. The return
convention places the low, middle, and high bytes in A, X, and Y.
Array elements can be read, assigned, and updated with the same arithmetic operators as named
values. An element index is evaluated once per access, including when updating an element.
Explicit conversions involving `bcd24` accept runtime values and indexed operands; see the [conversion reference](TYPE_CONVERSIONS.md#bcd24-conversions) for supported type pairs. Negative values are rejected because `bcd24` is unsigned.
In a condition, a `bcd24` is false when its numeric value is zero, including the `$0000FF` suffix form; all other valid values are true. `@score` provides the address of the low byte;
`score[lo]`, `score[mid]`, and `score[hi]` expose the three raw bytes. See
[bcd24 byte accessors](../WHIZLANG.md#bcd24-byte-accessors) for usage and restrictions.
Arithmetic temporarily enables decimal mode and restores binary mode afterward. WL IRQ
and NMI callbacks clear decimal mode while they run and restore the interrupted status.

## `bitmap` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[index]` | `u8` | Read/write a packed plane byte; index 0 follows the two-byte header. |
| `[width]` | `u8` | Read the fixed width in pixels. Read-only. |
| `[height]` | `u8` | Read the fixed height in rows. Read-only. |

A `bitmap` (also spelled `bmp`) stores two-plane graphics for `$F015`. Its literal begins with its width in pixels and
height in rows, followed by either visual rows or packed bytes. Width and height are integer
literals: width must be a multiple of 8 from 8 through 248, and height must be from 1 through 255.
They are fixed for the lifetime of the value.

Visual rows use `0`–`3` and `.` for zero, just like `tile`. Each row must have exactly `width`
pixels, and there must be exactly `height` rows:

```whizlang
const bitmap picture = [16, 3,
    0123012301230123
    1.......2.......
    3333333300000000
]
draw_bitmap(picture, 8, 10)
```

The equivalent packed form supplies `2 * (width / 8) * height` byte literals, plane 0 first and
plane 1 second. Within each plane, bytes are column-major: all rows of the leftmost eight-pixel
column, then all rows of the next column. Bit 7 is the leftmost pixel in a byte. Commas are optional.

```whizlang
const bitmap picture = [16, 3,
    $55, $80, $FF, $55, $00, $00, ; plane 0
    $33, $00, $FF, $33, $80, $00  ; plane 1
]
```

In memory, the first two bytes hold width and height; the packed plane bytes follow. The two-byte
header allows a bitmap larger than 255 bytes, subject to available cartridge or contiguous RAM
space. `@picture` addresses the header. `picture[width]` and `picture[height]` read its dimensions;
they cannot be assigned to. Numeric indexing, beginning at `picture[0]`, accesses the packed
plane bytes after the header. Mutable bitmaps can change these bytes; `const` bitmaps are stored in
ROM. A compile-time numeric index outside a named bitmap's payload is an error. Dynamic indexes
must remain within that payload.

Bitmap parameters receive the caller's address. Initialization from another named bitmap and
whole-bitmap assignment copy the plane data while retaining the fixed dimensions. The compiler
rejects copies with known, mismatched dimensions. When a parameter's dimensions are only known at
runtime, a mismatch leaves the destination unchanged. Initializing a new bitmap from a parameter
is rejected because its storage size is unknown at compile time. Bitmap return values and arrays
of bitmaps are not supported. The BIOS library's `draw_bitmap` uses the stored dimensions and
passes the two plane addresses to `$F015`. Its X coordinate is in pixels; `$F015` rounds it down
to the containing eight-pixel byte column. The call writes both LCD planes.

## `c8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | No bracketed accessors are defined. |

A `c8` stores one F012 character selector in one byte. See the [character encoding table](CHARACTER_ENCODING.md) for the supported characters and selector values.

## `f8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[name]` | `b1` | Read/write the named bit declared in the initializer. |
| `[index]` | `b1` | Read/write bit 0–7 by numeric expression. |

The `f8` type is a special type that represents a bitfield of 8 Booleans. Each bit in the byte corresponds to a Boolean value, allowing you to efficiently store and check multiple Boolean flags within a single byte. Each bit in the field can be individually named and accessed, implying a `b1` type for each bit. (`b1`, however, cannot be dimensioned outside of an `f8` field).

EXAMPLE:

declaration and assignment:
```whizlang
f8 playerAbilities = [
    jump = 1,
    run = 1,
    shoot = 0,
    fly = 0
]
```

accessing individual bits by name:
```whizlang
if playerAbilities[jump]:
    ; do something
fi
```
is equivalent to (array-style):
```whizlang
if (playerAbilities[0]):
    ; do something
fi
```

to update after assignment:

```whizlang
playerAbilities[jump] = 0
playerAbilities[fly] = 1
```

Named bits occupy positions starting at bit 0 in declaration order. A numeric index or an 8-bit
index variable can access any of the eight bit positions. A declared bit name takes precedence over
a variable of the same name. Literal indexes outside 0–7 are errors; an out-of-range dynamic index
reads as zero and leaves the bitfield unchanged on a write.

The following intended syntax for adding a new named bit after the declaration is not yet
implemented. For now, declare every named bit in the initializer:

```whizlang
playerAbilities[swim] = 1
```

## `glyph` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[index]` | `u8` | Read/write row byte 0–7. |

A `glyph` (also spelled `g64`) is a one-bit 8×8 image stored in eight bytes, one byte per row from top to bottom.
Each row contains eight pixels, with the leftmost pixel stored in bit 7. Use `0` or `.` for an
unset pixel and `1` or `#` for a set pixel; the forms can be mixed. Binary-digit rows may also use
a `%` prefix.

Glyphs also accept eight byte literals in top-to-bottom row order. Each byte is
stored directly, with the leftmost pixel in bit 7. Decimal, `$`/`0x` hexadecimal, and `%` binary
notation are supported. For example, `$81` represents `#......#`.

```whizlang
const glyph icon = [
    #......#
    .#....#.
    ..#..#..
    ...##...
    ...##...
    ..#..#..
    .#....#.
    #......#
]
glyph working_icon = icon
```

The same glyph in packed form:

```whizlang
const glyph icon = [$81, $42, $24, $18, $18, $24, $42, $81]
```

Mutable glyphs occupy eight RAM bytes; constant glyphs are stored in ROM when referenced.
Initialization and assignment copy all eight bytes, and `@working_icon` points to the first row.
Numeric indexing accesses each row byte directly: `working_icon[0]` is the first row and
`working_icon[7]` is the last. Indexed values are `u8`, support reads and writes, and `@working_icon[i]`
returns the address of that byte. Constant glyph bytes are read-only.

Arrays of tiles and glyphs have the same one-byte element count prefix as other arrays, followed
by contiguous 16-byte tiles or eight-byte glyphs. Elements can be named values or inline literals;
constant arrays require constant elements and reside in ROM. For example:

```whizlang
const glyph blank = [........ ........ ........ ........ ........ ........ ........ ........]
const arr glyph icons = [blank, [#....... ........ ........ ........ ........ ........ ........ ........]]
arr glyph working_icons = [icons[0], icons[1]]
show(icons[1])                 ; A glyph parameter receives the element address.
working_icons[0] = icons[1]   ; Copies all eight bytes.
u16 icon_address = @icons[1]  ; Points to the first row, past the array length byte.
```

Passing an element to a function that modifies its glyph or tile parameter requires a mutable
array. Each index expression is evaluated once; dynamic indexes are not bounds checked. Array
storage must fit the available contiguous RAM or ROM. Collection loops copy each element into an iterator of the same type.

A top-level `const glyph` can be placed in the cartridge's F012 font region by writing `@` and
either a WhizLang character literal or an absolute slot address after its name:

```whizlang
const glyph letter_a @ 'A' = [
    01110000
    10001000
    10001000
    11111000
    10001000
    10001000
    00000000
    00000000
]
; Equivalent slot: const glyph letter_a @ $6081 = [...]
```

A character selects its slot from the [F012 encoding table](CHARACTER_ENCODING.md).
An absolute address must be a slot start from `$6029` through `$6249` in steps of eight. Duplicate,
misaligned, and out-of-range placements are errors. `@letter_a` still means the address of the glyph;
for a placed glyph, it evaluates to the specified ROM slot. Positioned glyphs are retained even if
their names are otherwise unused.

`build.py` uses `src/whizlang/lib/default_font.wl` automatically when the source and its imports
contain no positioned glyphs. A program can explicitly import that library. To use a custom font,
declare positioned glyphs in the source or import a library containing them; any custom placement
selects a custom font. Unspecified slots before the last placed glyph are filled with zeroes;
by default, cartridge code can occupy addresses after that glyph, so later selectors do not
necessarily read blank glyphs. Pass `--reserve-full-font-space` to `build.py` to reserve and zero
all remaining slots through `$6250`. The implicit default font reserves the full range. Importing
the default font and declaring another glyph for an occupied slot is an error. The standalone
`codegen.py` emits only the placements in its input and does not automatically import the default
font; it also accepts `--reserve-full-font-space`.

A `glyph` is bitmap data, whereas `c8` is an F012 selector. The BIOS `$F012` service uses its
fixed cartridge-font selector layout; it does not accept an arbitrary `@glyph` pointer as a font.

## `p16` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[lo]` | `u8` | Raw fractional byte. |
| `[hi]` | `u8` | Raw integral byte. |

A `p16` is an unsigned 8:8 fixed-point number, with a range from 0 to approximately 255.9961. The compiler converts and rounds fixed-point literals to this representation.

```whizlang
p16 largeNumber = 100.25
```

## `p8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | No bracketed accessors are defined; its single byte is the whole value. |

A `p8` is an unsigned 4:4 fixed-point number, with a range from 0 to 15.9375. The compiler converts and rounds fixed-point literals to this representation.

```whizlang
p8 smallNumber = 10.5
```

## `s16` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[lo]` | `u8` | Low raw storage byte. |
| `[hi]` | `u8` | High raw storage byte. |
| `[abs]` | `u16` | Unsigned magnitude, including `-32768 → 32768`. Read-only. |

An `s16` is a signed 16-bit integer with a range from -32768 to 32767.

## `s8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[abs]` | `u8` | Unsigned magnitude, including `-128 → 128`. Read-only. |

An `s8` is a signed 8-bit integer with a range from -128 to 127.

## `sprite` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[sel]` / `[selector]` | `u8` | First selector slot in the shared graphics bank. Read-only. |
| `[p0]` / `[plane_zero]` | `u16` | Shared graphics-bank plane-0 base address. Read-only. |
| `[p1]` / `[plane_one]` | `u16` | Shared graphics-bank plane-1 base address. Read-only. |

A `sprite` is a 16×16, four-level pixel image. It occupies 64 bytes with no dimension
prefix: 32 bytes for plane 0 followed by 32 for plane 1. Within each plane, the first
16 bytes are the left eight-pixel column from top to bottom, followed by the 16 bytes
of the right column. The leftmost pixel is the most significant bit of each byte.

A literal contains sixteen 16-pixel rows using `0`–`3`, with `.` as another spelling
of zero, or 64 packed byte literals in that same plane and column order. Commas are
optional. For example:

```whizlang
const sprite block = [
    ................  ................  ................  ................
    ................  ................  ................  ................
    ................  ................  ................  ................
    ................  ................  ................  ................
]
draw_sprite(block, 16, 24)
```

Mutable sprites occupy 64 bytes of RAM; referenced constant sprites remain in ROM.
Assignment copies the image. Sprite parameters receive the caller's address, and sprite
return values are copied by value. Arrays store sprites inline. The `draw_sprite` BIOS
helper supplies the fixed 16×16 dimensions and plane addresses to `$F015`.

### Selector graphics bank

Named constant `sprite` and `tile` values can also be placed in a shared selector graphics
bank for `$F027` and other services with the same tile layout. Accessing any of these
properties adds the image to the bank. After importing `graphics`, a program can set the
shared bases and process the compositor records it has configured:

```whizlang
u8 index = block[sel]
u16 base_zero = block[p0]
u16 base_one = block[p1]
set_graphics_bank_bases(base_zero, base_one)
process_compositor_records()
```

The selector identifies the image's first 8×8 slot. The plane addresses are shared bank
bases, not addresses of the individual image. Both planes have the same selector ordering;
sprites occupy four consecutive slots in top-left, top-right, bottom-left, bottom-right order.
`[selector]`, `[plane_zero]` and `[plane_one]` are alternate spellings for `[sel]`, `[p0]` and `[p1]`.
The bank holds up to 256 slots. `$FF` is a valid background selector but disables an F027
foreground object, so do not use a tile whose selector is `$FF` as a foreground object.
Selector assignments depend on the compiled program and should not be hard-coded.
The selector is also available in constant expressions, including constant arrays used to
describe a background map:

```whizlang
const arr u8 map_cells = [grass[sel], wall[sel], grass[sel]]
```

These accessors are read-only and support named constants and elements of constant tile
or sprite arrays. An array used only with constant indexes reserves only the selected elements.
A dynamic index reserves the entire array in consecutive selector slots; the index must be an
8-bit value and stay within the array's bounds. An F015 use or an
explicit address of the image may also retain its normal image layout. One named mutable `tile`
can instead serve as the entire bank: its selector is zero and its plane bases point to its
existing RAM. Assignments to it are visible to F027, and the same tile can be used with F015.
The compiler rejects combining this writable tile bank with other banked graphics.

One or more named mutable `sprite` values can share a bank. Each occupies 64 bytes of RAM
in selector order, split evenly between the two shared planes, and receives four consecutive
selector slots. Initialization and whole-sprite assignments arrange its quadrants for F027.
Assignment from another sprite, including a function return, temporarily snapshots 64 bytes
on the stack. A mutable sprite cannot also require the normal F015 layout; the compiler reports a layout
conflict for tracked dual-layout uses. Until alias analysis is broader, a writable sprite bank
also requires inline assembly with known, non-aliasing memory access. Its currently supported
BIOS calls are `$F000`, `$F003`, `$F006`, `$F009`, `$F00C`, `$F00F`, `$F024`, `$F027`,
`$F02A`, `$F02D`, `$F030`, and `$F033`. A mutable sprite bank cannot currently include banked
constants, mutable tiles, mutable array elements, or returned images.
Named constant or banked mutable tiles and sprites, and constant array elements, may also be
passed through graphics parameters to functions that use these accessors, including through
intermediate wrapper functions. Each such parameter uses one byte of RAM for its selector. When
the parameter only needs the selector bank and inline assembly passes conservative checks, the
compiler omits the normal image pointer and can omit the separate normal-format constant. Dynamic array
indexes must be 8-bit and are evaluated once. A program using a dynamic
index for a banked parameter also reserves one shared byte of compiler scratch RAM. A returned
tile or sprite can be passed directly to such a parameter as the sole writable bank asset; its
existing return-value temporary supplies the bank storage. Returned sprites are rearranged in
place, cannot require the F015 layout, and retain the writable sprite assembly restrictions.
Multiple returned bank assets and mutable array elements are not yet supported.
Whole-image assignment through a banked sprite parameter rearranges the source into selector
order, just like direct assignment. A banked tile parameter can be assigned through normally.

## `str` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[index]` | `c8` | Read/write the indexed character selector; the index skips the length prefix. |
| `[len]` | `u8` | Read the current character count. Read-only. |

The `str` type is stored as `[length][selector 0][selector 1]...`. The first byte is the number of
characters, excluding the prefix; each character then occupies one byte according to the
F012-selector character-encoding table. `text[len]` accesses this prefix directly, so the device
does not need to scan for a terminator. This accessor is read-only, although whole-string
assignment can change the length. Characters are accessed by index starting from 0; indexing
skips the prefix. A string's storage size is fixed after declaration and is one prefix byte plus
one byte per character. The one-byte length supports 0–255 characters.
Provably out-of-bounds constant indexes are errors. Dynamic indexes are not checked at runtime;
they must remain below the current length, which can be shorter than the allocated capacity.

This layout matches the `$F012` descriptor format: a width byte followed by selector bytes. The
`display_text(str, ...)` wrapper in `text.wl` passes `@text` directly to `$F012`, so the string's
prefix and payload need no temporary copy.

An empty string has a zero length prefix. `$F012` interprets a zero descriptor width as 256 tiles,
so a wrapper must skip the BIOS call when the string is empty. The normal `str` representation
reserves that zero value for the empty string.

EXAMPLE:

declaration and assignment:
```whizlang
str name = "Hello"
```

This declaration stores six bytes: `$05, $21, $5F, $6C, $6C, $6F`.

accessing characters:
```whizlang
c8 playerInitial = name[0]
```

## `tile` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[index]` | `u8` | Read/write packed plane byte 0–15. |
| `[g0]` | `glyph` | Value copy of plane-0 bytes 0–7. Read-only. |
| `[g1]` | `glyph` | Value copy of plane-1 bytes 8–15. Read-only. |
| `[sel]` / `[selector]` | `u8` | First selector slot in the shared graphics bank. Read-only. |
| `[p0]` / `[plane_zero]` | `u16` | Shared graphics-bank plane-0 base address. Read-only. |
| `[p1]` / `[plane_one]` | `u16` | Shared graphics-bank plane-1 base address. Read-only. |

A `tile` is an 8×8, four-level pixel image stored in 16 bytes. Its literal has eight rows of
eight pixels, ordered top to bottom and left to right. Use `0`, `1`, `2`, or `3` for each pixel;
`.` is an alternate spelling for `0` and can be mixed with the digits. Each value is a two-bit pixel:
bit 0 belongs to plane 0 and bit 1 belongs to plane 1. Within each plane byte, bit 7 is the
leftmost pixel. The normal LCD plane weights make `0` the least activated level and `3` the most;
the LCD plane-swap setting exchanges the relative weights of `1` and `2`.

Storage consists of eight plane-0 row bytes followed by eight plane-1 row bytes. For example, the
row `01230123` produces `$55` in plane 0 and `$33` in plane 1. `@image` points to the first
plane, and `@image + 8` points to the second. This is a WhizLang storage convention, selected to
supply the two contiguous plane pointers used by the BIOS `$F015` service for a single 8×8 tile;
it is not a claim about a universal commercial cartridge graphics format. See the
[BIOS runtime API](../../bios/BIOS_RUNTIME_API_ANALYSIS.md) and [video hardware](../../VIDEO_HARDWARE.md).

Tiles may also be initialized with 16 byte literals. List all eight plane-0 row
bytes first, then all eight plane-1 row bytes. Each byte is written directly in storage order;
use decimal, `$`/`0x` hexadecimal, or `%` binary notation. The leftmost pixel is bit 7, as in
the row form. For example, `[ $55, $80, ... ]` starts plane 0 with the packed form of row
`01230123`.

Mutable tiles occupy 16 bytes of RAM; constant tiles are stored in ROM when referenced. Initializing
or assigning a tile from another tile copies all 16 bytes. Numeric indexing accesses the packed
plane bytes: `working_icon[0]` through `working_icon[7]` are plane 0 and `[8]` through `[15]` are
plane 1. Indexed values are `u8`, support reads and writes, and are individually addressable with
`@working_icon[index]`. Constant tile bytes are read-only.

Tile plane values can also be extracted as glyphs:

```whizlang
glyph plane_zero = working_icon[g0]
glyph plane_one  = working_icon[g1]
```

`[g0]` returns bytes 0–7 and `[g1]` returns bytes 8–15. These are value copies with type `glyph`.
They are distinct from `[p0]` and `[p1]`, which remain graphics-bank base-address accessors.

```whizlang
const tile icon = [
    .123.123
    1.......
    2.......
    3.......
    .......1
    .......2
    .......3
    33333333
]
tile working_icon = icon
```

The same tile in packed form:

```whizlang
const tile icon = [
    $55, $80, $00, $80, $01, $00, $01, $FF, ; plane 0
    $33, $00, $80, $80, $00, $01, $01, $FF  ; plane 1
]
```

## `u16` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| `[lo]` | `u8` | Low raw storage byte. |
| `[hi]` | `u8` | High raw storage byte. |

A `u16` is an unsigned 16-bit integer with a range from 0 to 65535.

## `u8` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | No bracketed accessors are defined. |

A `u8` is an unsigned 8-bit integer with a range from 0 to 255.

## `void` Type

| Accessor | Result | Meaning |
| --- | --- | --- |
| — | — | No values or bracketed accessors exist. |

`void` indicates that a function returns no value; it is not a variable data type.
