# WhizLang

WhizLang (WL) is a high-level programming language designed specifically for creating games and other applications for the Bit Corporation Gamate.


# Character and Number Encodings

All WL source is assumed to be written in ASCII encoding.

Numeric literals can be expressed in decimal, hexadecimal (prefixed with `$` or `0x`), or binary (prefixed with `%`) formats. Such representations must form complete bytes or words, e.g. `0xFF0A` or `%10101010`.

WL keywords and identifiers are case-insensitive and must be separated by whitespace or other delimiters to be recognized correctly. The contents of character literals and string literals are treated as raw sequences of characters and **are** case-sensitive.

## F012-selector character encoding

WhizLang `c8` values and `str` contents use the one-byte selector encoding below, patterned on a slightly modified
version of the character repertoire observed in One Million Whys and the F012 glyph-address matrix in the
[ROM analysis](../roms/F012_GLYPH_ROM_ANALYSIS.md). A source character is translated to its listed
F012 selector byte at compile time. These are Gamate character codes, not ASCII byte values. A
`c8` occupies one byte. A `str` is stored as a one-byte length prefix followed by its encoded
character bytes.

The rows follow the matrix's glyph-address order. “F012 selector” is the byte used to select the
glyph, and “Glyph start” is the corresponding address observed in the matrix. `<space>` names the
space character. Only the characters in this table are currently representable by `c8` and `str`.

| Character | F012 selector | Glyph start |
| --- | ---: | ---: |
| `<space>` | `$20` | `$6029` |
| `0` | `$30` | `$6031` |
| `1` | `$31` | `$6039` |
| `2` | `$32` | `$6041` |
| `3` | `$33` | `$6049` |
| `4` | `$34` | `$6051` |
| `5` | `$35` | `$6059` |
| `6` | `$36` | `$6061` |
| `7` | `$37` | `$6069` |
| `8` | `$38` | `$6071` |
| `9` | `$39` | `$6079` |
| `A` | `$3A` | `$6081` |
| `B` | `$3B` | `$6089` |
| `C` | `$3C` | `$6091` |
| `D` | `$3D` | `$6099` |
| `E` | `$3E` | `$60A1` |
| `F` | `$3F` | `$60A9` |
| `G` | `$40` | `$60B1` |
| `H` | `$21` | `$60B9` |
| `I` | `$22` | `$60C1` |
| `J` | `$23` | `$60C9` |
| `K` | `$24` | `$60D1` |
| `L` | `$25` | `$60D9` |
| `M` | `$26` | `$60E1` |
| `N` | `$27` | `$60E9` |
| `O` | `$28` | `$60F1` |
| `P` | `$29` | `$60F9` |
| `Q` | `$2A` | `$6101` |
| `R` | `$2B` | `$6109` |
| `S` | `$2C` | `$6111` |
| `T` | `$2D` | `$6119` |
| `U` | `$2E` | `$6121` |
| `V` | `$56` | `$6129` |
| `W` | `$57` | `$6131` |
| `X` | `$58` | `$6139` |
| `Y` | `$59` | `$6141` |
| `Z` | `$5A` | `$6149` |
| `a` | `$5B` | `$6151` |
| `b` | `$5C` | `$6159` |
| `c` | `$5D` | `$6161` |
| `d` | `$5E` | `$6169` |
| `e` | `$5F` | `$6171` |
| `f` | `$60` | `$6179` |
| `g` | `$67` | `$6181` |
| `h` | `$68` | `$6189` |
| `i` | `$69` | `$6191` |
| `j` | `$6A` | `$6199` |
| `k` | `$6B` | `$61A1` |
| `l` | `$6C` | `$61A9` |
| `m` | `$6D` | `$61B1` |
| `n` | `$6E` | `$61B9` |
| `o` | `$6F` | `$61C1` |
| `p` | `$70` | `$61C9` |
| `q` | `$71` | `$61D1` |
| `r` | `$72` | `$61D9` |
| `s` | `$73` | `$61E1` |
| `t` | `$74` | `$61E9` |
| `u` | `$75` | `$61F1` |
| `v` | `$76` | `$61F9` |
| `w` | `$77` | `$6201` |
| `x` | `$78` | `$6209` |
| `y` | `$79` | `$6211` |
| `z` | `$7A` | `$6219` |
| `@` | `$7B` | `$6221` |
| `?` | `$7C` | `$6229` |
| `:` | `$7D` | `$6231` |
| `,` | `$7E` | `$6239` |
| `.` | `$7F` | `$6241` |
| `!` | `$80` | `$6249` |

For example, `'A'` encodes to `$3A`, and the string `"Hi"` is stored as `$02, $21, $69`: a length
of two followed by the selectors for `H` and `i`.

This encoding was chosen in order to allow programmers to leverage the BIOS' built-in subroutine for printing opaque text on the screen.

## Whitespace

Whitespace in WhizLang is used to separate tokens, but only the line break character (`\n`) is considered semantic. Indentation is not significant, and multiple spaces or tabs are treated as a single separator.

```whizlang
        arr u8 numbers = [1,2, 3, 4,5  ]
    if numbers[0] == 1:


numbers[1] +=    numbers[0]
    else:
            numbers[1] -= numbers[0]
                        fi
```
above: valid WhizLang code despite being completely unhinged.


Certain constructs - those terminated by a colon (such as `if` and `while` blocks) or any expression inside parentheses, can span multiple lines for better readability. The line breaks within these constructs are considered normal whitespace rather than statement delimiters.

Alphanumeric characters across two different tokens must be separated by either whitespace or other characters (`()[],;:+-*/%&|!<>=@`) to be recognized correctly.


## Underscore use

In WL, underscores can be used within identifiers. For example, `my_variable` is a valid identifier. So is _myVariable.

Underscores can also be used in numeric literals to improve readability. For example:

```whizlang
u16 big_num = 20_499
```

# Comments

Comments in WL are denoted by a semicolon (`;`). Everything following the semicolon on the same line is considered a comment and is ignored by the compiler.

EXAMPLE:
```whizlang
; this is a comment

arr u8 numbers = [1, 2, 3]  ; this is also a comment

; this is
; a multi-line
; comment

;( this is
   also a 
   multi-line comment )
```

Multi-line comments can be created using the `;( ... )` syntax, as shown above. New code after the closing parenthesis will be treated as normal code, but best practice is to put it on a new line.


# Imports

Use `import` at top level to include another WhizLang source file. Paths may be quoted or
unquoted, and the `.wl` extension may be omitted:

```whizlang
import bios_calls
import bios_calls.wl
import "./shared/helpers"
import ./shared/helpers.wl
```

Imported files are expanded before the importing program, like concatenating their contents at
the top. Imports can appear anywhere at top level; their own imports are expanded first. Each
resolved file is included once, and a circular import is an error.

For a path without `./` or `../`, WhizLang first searches `src/whizlang/lib/`, then the directory
of the main source file. A path beginning with `./` or `../` is resolved relative to the main
source file's directory, including when it appears in an imported file. Within each search
directory, the exact path is tried first; if it does not end in `.wl`, the path with `.wl`
appended is tried next. Paths must be relative. Unquoted paths may contain ASCII letters, digits,
underscores, hyphens, dots, and slashes; use quotes for paths containing spaces or other characters.
Missing files and malformed imports are errors. Compiler diagnostics retain the originating
filename and location.

# Variables and Constants

In WL, variables are named storage locations in RAM, and as such can change during program execution.

All variables' lengths must be known at compile time, as the compiler needs to allocate the appropriate amount of memory for them in RAM. The Gamate itself cannot dynamically allocate memory during program execution. All variables are global in scope except for the control variable of a `for` loop or those declared with the `temp` keyword or one of its aliases.

Constants are similar, but in ROM, meaning their values must be known at compile time and cannot be changed during program execution. One-byte constants may be inlined unless their address is requested with `@`; an address-taken constant receives fixed ROM storage.

Variable and constant names are identifiers that must begin with, and can only contain, letters and underscores. They are not case-sensitive.

Top-level variable and constant names are resolved across the whole source file, so a function
or expression may refer to one before its declaration. This does not move variable initialization:
the initializer runs when execution reaches the declaration, in source order. Reading a variable
before that point observes whatever is in its RAM location, which has no defined initial value.
Declare and initialize variables before code that reads them. Constants must have compile-time
values, so their declaration order does not affect the value seen by a reference.

Constants are declared using the `const` keyword followed by the type, while variables are declared using only the type. Direct writes to constants and their fields or elements are errors. The compiler also rejects passing a constant collection or string literal to a WhizLang function known to write through that parameter; inline assembly and numeric pointers are not analyzed for such writes.

Declarations using `const`, `zp`/`zeropage`, or `temp`/`t`/`local` must specify a data type after the modifiers. Omitting the type is a syntax error.


## Types

There are two broad categories of data types in WL: primitives (1, 2, or 3 bytes long) and compound types (combinations of primitives, of arbitrary size).

The compiler permits some operations across primitive types but warns when they may be unsafe or inconsistent with the declared types. For example, adding a `u8` to a `p8` triggers a warning, while adding a `u8` to a `str` is an error.

Assigning an 8-bit value to a 16-bit numeric variable produces a warning and fills the high byte
with zeroes, including when the source is signed. Assigning a 16-bit value to an 8-bit numeric
variable is an error. Converting `c8` to `u8` continues to produce a warning.

For function overloads, numeric literals prefer the smallest matching type that can represent the
literal. Equally ranked matching types of the same size remain ambiguous.

### Primitive Types

Primitive values occupy one, two, or three bytes. The 6502 CPU sees their encoded bytes.
These types are provided by the language as a convenient way for programmers to refer to these values with human-meaningful names.

| Type | Aliases | Size | Description | Range | Example |
|------|---------|------|-------------|-------|------------|
| `bcd24` | — | 3 bytes | Six-digit packed decimal, with optional F033 `$FF` suffix | 0 to 999999, or 0 to 9999 with suffix | `bcd24 score = 1234` |
| `u8` | `byte` | 1 byte | Unsigned 8-bit integer | 0 to 255 | `u8 name = 35` |
| `s8` | `sbyte` | 1 byte | Signed 8-bit integer | -128 to 127 | `s8 name = -12` |
| `p8` | `point8` | 1 byte | 4:4-bit fixed point number | 0.00 to 15.9375 | `p8 value = 0.75` |
| `c8` | `char` | 1 byte | Character encoded as an F012 selector byte | 69 mapped values; see the encoding table | `c8 letter = 'A'` |
| `b8` | `bool` | 1 byte | Boolean value | 0 or 1; true or false | `b8 flag = true` |
| `f8` | `field` | 1 byte | Bitfield of 8 Booleans | %00000000 to %11111111 | `f8 abilities = [jump = 1]` |
| `u16` | `word` | 2 bytes | Unsigned 16-bit integer | 0 to 65535 | `u16 value = 500` |
| `s16` | `sword` | 2 bytes | Signed 16-bit integer | -32768 to 32767 | `s16 value = -200` |
| `p16` | `point` | 2 bytes | 8:8-bit fixed point number | 0.00 to ~255.9961 | `p16 value = 12.34` |

### `bcd24` Type

`bcd24` stores two decimal digits per byte. A normal value ranges from 0 to 999999.
The least significant pair occupies the lowest address, followed by the middle and most
significant pairs. Integer literals specify a numeric value, including when written in hex.
For direct packed-byte initialization, give three bytes in most-to-least significant order:

```whizlang
bcd24 score = 1234               ; stored as $34, $12, $00
bcd24 score_with_suffix = [$12, $34, $FF] ; stored as $FF, $34, $12
score_with_suffix += 1           ; now [$12, $35, $FF]
```

Each nibble must be a decimal digit, except that the least significant byte may be `$FF`.
This suffix is preserved by arithmetic; the other two bytes represent a four-digit value.
The right operand of arithmetic contributes its numeric value, ignoring its own suffix.
Results wrap modulo 1000000 normally or modulo 10000 when the destination has a suffix.
Out-of-range integer and invalid packed-byte initializers are errors. Runtime operations
wrap; compile-time arithmetic expressions are not supported for this type yet.

The initial implementation supports named variables and constants, copying, `+=`, `-=`,
`++`, and `--`, with a named `bcd24` or nonnegative integer literal as the right operand.
Parameters, return values, arrays, comparisons, conversions, and general arithmetic
expressions are not implemented yet. `@score` provides the address of the low byte;
inline assembly can access the middle and high bytes at offsets 1 and 2, respectively.
Arithmetic temporarily enables decimal mode and restores binary mode afterward. WL IRQ
and NMI callbacks clear decimal mode while they run and restore the interrupted status.

### Compound Types

Compound types in WhizLang are combinations of primitive types. They can be of arbitrary size, but cannot change dimensions after declaration. The underlying structure is just a sequence of bytes. All of these are ordered.

| Type | Aliases | Description | Example |
|------|---------|-------------|---------|
| `arr`  | `array` | Length-prefixed sequence of elements of the same type | `arr u8 numbers = [1, 2, 3]` |
| `str`  | `string` | Length-prefixed sequence of F012-selector-encoded `c8` values | `str name = "Hello"` |
| `glyph` | `g64` | One-bit 8×8 image stored as eight bytes | `glyph icon = [10000001 01000010 00100100 00011000 00011000 00100100 01000010 10000001]` |
| `tile`  | `t128` | A sequence of 16 bytes, which can be represented using eight eight-digit quartal numbers | `tile pattern_a = [ 30200203 01233210 01122110 01111100 01323100 12312000 01323100 01213123 ]` |
| `sprite` | — | 16×16 two-plane image stored as 64 bytes | `sprite hero = [ ... ]` |
| `bitmap` | `bmp` | Fixed-dimension, two-plane image with a width and height header | `bitmap image = [8, 1, 01230123]` |

### `bitmap` Type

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

### `sprite` Type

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

### `tile` Type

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
[BIOS runtime API](../bios/BIOS_RUNTIME_API_ANALYSIS.md) and [video hardware](../VIDEO_HARDWARE.md).

Tiles may also be initialized with 16 byte literals. List all eight plane-0 row
bytes first, then all eight plane-1 row bytes. Each byte is written directly in storage order;
use decimal, `$`/`0x` hexadecimal, or `%` binary notation. The leftmost pixel is bit 7, as in
the row form. For example, `[ $55, $80, ... ]` starts plane 0 with the packed form of row
`01230123`.

Mutable tiles occupy 16 bytes of RAM; constant tiles are stored in ROM when referenced. Initializing
or assigning a tile from another tile copies all 16 bytes.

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

### `glyph` Type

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

A character selects its slot from the [F012 encoding table](#f012-selector-character-encoding).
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

### Special Characteristics of Types

#### `arr` Type

The `arr` type represents a sequence of elements of the same type, stored as `[length][element 0][element 1]...`. The one-byte prefix contains the number of elements, not the number of payload bytes, and supports 0–255 elements. Arrays have fixed storage determined at declaration. `numbers[len]` accesses the prefix as a `u8`; numeric indexing starts at zero and skips the prefix. For multi-byte elements, the payload uses each element's full storage size. `@numbers` addresses the prefix byte. A `const` array of scalar elements uses this same layout in ROM; its elements must be constant expressions and its storage is emitted when referenced.

Collection literals may separate elements with whitespace, commas, or both. Expressions are
parsed normally: `[1 - 2]` contains one expression, while `[1, -2]` contains two elements. Use a
comma where an operator or postfix expression would otherwise join adjacent elements. This also
applies to packed tile and glyph literals.

`len` is contextual: inside an array or string index it selects the prefix, even if a variable named `len` exists. The prefix can be written directly; doing so does not resize the allocated storage, so the program must keep the value within the available capacity.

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
not clear the remaining storage. Programs that write a length prefix directly must keep it within
the allocated capacity; copies rely on that invariant.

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

#### `str` Type

The `str` type is stored as `[length][selector 0][selector 1]...`. The first byte is the number of
characters, excluding the prefix; each character then occupies one byte according to the
F012-selector character-encoding table. `text[len]` accesses this prefix directly, so the device
does not need to scan for a terminator. Characters are accessed by index starting from 0; indexing
skips the prefix. A string's storage size is fixed after declaration and is one prefix byte plus
one byte per character. The one-byte length supports 0–255 characters.

This layout matches the `$F012` descriptor format: a width byte followed by selector bytes. The
`display_text(str, ...)` BIOS library wrapper passes `@text` directly to `$F012`, so the string's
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

#### `f8` Type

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

#### `b8` and `b1` Types

These types represent Boolean values. They hold literal 0 or 1, but can also be used with keywords `false` and `true`.

#### `p8` and `p16` Types

The `p8` and `p16` types represent fixed-point numbers with 8-bit and 16-bit precision, respectively. These types are useful for representing fractional numbers wherever those make more sense to the human reader. 

EXAMPLE:

declaration and assignment:
```whizlang
p8 smallNumber = 10.5
p16 largeNumber = 100.25
```

When assigning literal values to `p8` or `p16` variables, the compiler will automatically convert the literal to the appropriate fixed-point representation based on the type's precision, rounding as necessary.

## Type Conversions

Values of one primitive type can be freely assigned to variables of another primitive type, provided they are the same underlying representation. For example, `u8` and `b8` both occupy 8 bits, so a `u8` value can be assigned to a `b8` variable and vice versa. The compiler will throw a warning in these cases to alert the programmer of potential type mismatches.

To make a conversion explicit, use `value[target_type]`, where `target_type` is the type you want to convert to. The value must be a variable, constant, indexed array or string element, bitmap byte or dimension, or bitfield member. Literals, function results, and other expressions are not supported as conversion operands for now; revisit them if they become useful. An explicit conversion between different types suppresses the conversion warning. An explicit conversion to the same type instead raises a warning.



EXAMPLE:

```whizlang
b8 boolValue = true
u8 intValue = $3F

intValue = boolValue[u8]
```

The following table defines explicit conversion behavior for each primitive-type pairing.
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





### String and 8-bit array conversions

A string can be explicitly converted to an array of `u8`, `s8`, `p8`, `c8`, `b8`, or `f8`,
and any such array can be converted to a string:

```whizlang
str text = "Hi"
arr u8 selectors = text[arr u8]
str restored = selectors[str]
```

Each element follows the corresponding `c8` conversion rule above. These are F012 selector
bytes; no ASCII translation occurs. Conversion to or from a `b8` array canonicalizes each
Boolean byte. Arrays of 16-bit values, tiles, and glyphs cannot be converted to strings.

A conversion copies the live length and elements into a separate length-prefixed value; it does
not change the source. Initializing or assigning a named destination converts directly into that
destination. Elsewhere, including as a function argument, the converted value occupies a temporary
with capacity equal to the source's capacity. A function may modify this temporary without changing
the source. For a source parameter, the compiler reserves enough elements for the longest array
declaration or string literal in the program, including imports and direct function arguments.
If opaque assembly can introduce or replace a collection pointer, it conservatively reserves 255
elements instead. Either allocation includes one additional length byte and can fail if RAM is
insufficient. Direct writes to a collection's length must not exceed its allocated capacity.
Assignments still require the source capacity to fit the destination. Constant conversions require
constant sources and are stored in ROM.

## Assignment Statements

Assignment statements in WhizLang are used to assign values to variables. The general syntax is:

```whizlang
variable = expression
```

The expression on the right-hand side is evaluated, and the result is stored in the variable on the left-hand side.

EXAMPLE:

```whizlang
c8 playerInitial = 'A'
playerInitial = 'B'  ; playerInitial now holds 'B'
```

An expression can be any valid combination of literals, variables, operators, and function calls that evaluates to a value compatible with the type of the variable on the left-hand side of the assignment.


## Explicit zeropage

WhizLang allows you to explicitly place variables in the zeropage (the first 256 bytes of RAM) for faster access. This is done using the `zp` or `zeropage` keyword in the variable declaration.

EXAMPLE:

```whizlang
zeropage u8 counter = 0
zp u16 pointer = @some_address
```

Variables declared with `zeropage` are guaranteed to reside in the zeropage, enabling more efficient assembly code generation for certain operations.


## Temporary Variables

Declare a temporary variable with `temp` or its aliases (`t` or `local`). Its name is visible
within its declaring block, and its value is only guaranteed for that block's execution.

The compiler may reuse storage between temporaries and parameters in different functions when
call analysis shows those functions cannot be active together. Names do not determine whether
storage is shared. Temporaries in the same function and top-level temporaries are kept separate;
address-taking and other escape cases can make a slot exclusive. See the
[allocation and interrupt convention](MEMORY_ALLOCATION.md).

EXAMPLE:

```whizlang
for i in 0..10:
    temp u8 square = i * i
    ; use square within this block
endfor
```

The `temp` keyword (or its aliases) may be combined with the `zp` keyword (or _its_ aliases) to declare temporary variables that reside in the zeropage.

EXAMPLE:

```whizlang
for i in 0..10:
    t zp u8 square = i * i
    ; use square within this block
endfor
```


## Address-of operator

Prefix `@` to a variable or constant name to get the address of its storage. The result is a `u16`
address: variables refer to RAM, and constants refer to ROM. For a compound value, the address is
its first stored byte; for an `arr` or `str`, this is the length-prefix byte. Applying `@` to a constant forces
the compiler to materialize storage for it, including for one-byte constants that would otherwise
be inlined. The compiler emits one ROM copy per addressed scalar constant; 16-bit values use
little-endian byte order.

EXAMPLE:

```whizlang
u8 score = 12
u16 score_address = @score

const c8 initial = 'A'
u16 initial_address = @initial
```

`@` applies to a named variable or constant, not to a literal or arbitrary expression.


# Arithmetic Operators

WhizLang supports standard arithmetic operators for performing mathematical calculations. The primary arithmetic operators include:

- `+` : addition
- `-` : subtraction
- `*` : multiplication
- `/` : division
- `%` : modulo (remainder after division)

EXAMPLE:

```whizlang
u8 a = 10
u8 b = 3
u8 sum = a + b       ; sum is 13
u8 difference = a - b ; difference is 7
u8 product = a * b    ; product is 30
u8 quotient = a / b   ; quotient is 3
u8 remainder = a % b  ; remainder is 1
```

Arithmetic expressions wrap at their inferred expression width and use the same division-by-zero
behavior, signed quotient and remainder rules, and fixed-point scaling as the assignment shortcuts
below. A narrower expression assigned to a wider destination is zero-extended after evaluation. Mixed
numeric types currently produce a warning. Integer literals do not trigger that mixed-type warning;
for example, `u16` arithmetic with `8` uses the `u16` width. Consult the type-analysis documentation for the initial
conversion rules. Signed and unsigned integer comparisons compare their numeric values after any
required zero-extension of the narrower operand; signed/fixed-point mixed comparisons are not yet
implemented.

## Shortcut Operators

WhizLang supports shortcut operators for common arithmetic operations. These operators combine an arithmetic operation with assignment, allowing you to update the value of a variable more concisely.

### Assignment Shortcut Operators

The assignment shortcut operators include:

- `+=` : addition assignment
- `-=` : subtraction assignment
- `*=` : multiplication assignment
- `/=` : division assignment
- `%=` : modulo assignment

These operators support 8-bit and 16-bit numeric destinations. Results wrap to the destination
width. Signed integer division rounds toward negative infinity: `-7 / 2` is `-4` and `7 / -2` is
`-4`. Signed remainder retains the dividend's sign: `-7 % 2` is `-1`. Consequently, for negative
non-exact quotients, `a == (a / b) * b + a % b` does not necessarily hold.
Division or remainder by zero produces zero, including in constant expressions. For `p8` and `p16`, multiplication
and division preserve the fixed-point scale and discard any fractional precision that does not fit;
remainder uses the same scale. An 8-bit value assigned to a 16-bit destination follows the existing
zero-extension policy.

EXAMPLE:

```whizlang
u8 myNumber = 10
myNumber += 5   ; myNumber is now 15
myNumber -= 3   ; myNumber is now 12
myNumber *= 2   ; myNumber is now 24
myNumber /= 4   ; myNumber is now 6
myNumber %= 4   ; myNumber is now 2
```

### Increment and Decrement Operators

WhizLang also supports the increment (`++`) and decrement (`--`) operators, which increase or decrease the byte value of a variable by 1, respectively.

For `c8`, these operators change the selector byte numerically; they do not necessarily advance
to the next character in the encoding table. Assign a character literal when a specific character
is required.

EXAMPLE:

```whizlang
u8 myNumber = 10
myNumber++   ; myNumber is now 11
myNumber--   ; myNumber is now 10
```

```whizlang
p8 myOtherNumber = 10.5
myOtherNumber++   ; myOtherNumber is now 10.625
```

```whizlang
c8 myChar = 'A'
myChar++   ; myChar is now 'B'
```


# Conditional Statements

## `if` Statement

Conditional statements in WhizLang allow you to execute code based on certain conditions. The primary conditional statement is the `if` statement, which can be optionally followed by `else` for alternative execution paths.

EXAMPLE:

```whizlang
c8 playerInitial = 'A'

if playerInitial == 'A':
    ; do something if the condition is true
else:
    ; do something if the condition is false
fi
```

Multiple `if` - `else` statements can be chained using `elif` for additional conditions.

EXAMPLE:

```whizlang
c8 playerInitial = 'A'

if playerInitial == 'A':
    ; do something if the condition is true
elif playerInitial == 'B':
    ; do something if the condition is true for 'B'
else:
    ; do something if none of the above conditions are true
fi
```

Note that the condition being checked is not required to be enclosed in parentheses, but must be followed by a colon(`:`). It can be a `b8`, `b1`, or any expression that evaluates to a Boolean value.

Comparison expressions may use the following operators:

- `==` : equal to
- `!=` or `<>` : not equal to
- `<`  : less than
- `>`  : greater than
- `<=` : less than or equal to
- `>=` : greater than or equal to

Complex conditions can be created using the logical operators `&&` (and), `||` (or), and parentheses `()` to group expressions. These operators evaluate left to right and short-circuit: `&&` skips its right operand when the left is zero, and `||` skips its right operand when the left is nonzero. They return `0` or `1`; either byte of a 16-bit operand makes it nonzero.

EXAMPLE:

```whizlang
const u8 min = 0
const u8 xmax = 160
const u8 ymax = 150
arr u8 player_xy = [0, 0]
arr u8 enemy_xy = [0, 0]

if player_xy[0] == enemy_xy[0] && player_xy[1] == enemy_xy[1]:
    ; do something if the player and enemy are at the same position
elif player_xy[0] >= xmax || player_xy[0] <= min:
    ; do something if the player's x-coordinate is greater than or equal to 160 or less than or equal to 0
elif (player_xy[1] >= ymax || player_xy[1] <= min)
         && (enemy_xy[1] >= ymax || enemy_xy[1] <= min):   
    ; do something if the player's y-coordinate is greater than or equal to 150 or less than or equal to 0 and the enemy's y-coordinate is also out of bounds
fi
```

Note that long conditional expressions can be split across multiple lines for better readability. The entire text between the conditional keyword (`if`, `elif`, `else`) and the colon (`:`) is considered part of the condition, so you can use line breaks and indentation as needed.

## `while` Loop

The `while` loop in WhizLang allows you to repeatedly execute a block of code as long as a specified condition evaluates to `true`. The condition is checked before each iteration, and the loop continues until the condition becomes `false`. Close a `while` loop with `endwhile` or `done`.

EXAMPLE:

```whizlang
u8 counter = 0

while counter < 5:
    ; do something while the condition is true
    counter = counter + 1
endwhile
```

Because the counter variable in the above example is treated as a first-class variable that is allocated by the compiler and never freed, it is preferable to use the `for` loop when the number of iterations is known in advance.

## `for` Loop

The `for` loop in WhizLang is used to iterate over a range of values or elements in a collection. It is particularly useful when the number of iterations is known in advance. Close a `for` loop with `endfor` or `done`.

Loop iterators are automatically allocated by the compiler. Range and literal-list iterators are `u8`; collection iterators use the array element type or `c8` for strings.

EXAMPLE:

```whizlang
for i in 0..5:
    ; do something for each value of i from 0 to 4
endfor
```

You can also iterate over elements in a collection, such as arrays or lists, using the `for` loop.

EXAMPLE:

```whizlang
arr u8 numbers = [1, 2, 3, 4, 5]

for num in numbers:
    ; do something with each element in the array
endfor
```

Range starts are inclusive and ends are exclusive. Both bounds are evaluated once, from left to
right, when the loop begins. Bounds are unsigned byte values; the literal `256` is also accepted as an
exclusive end, allowing `0..256` to visit all 256 values. A start greater than or equal to the end
produces no iterations. The iterator is a scoped `u8`; changing it inside a range loop changes its
subsequent progress.

Collection loops accept strings, arrays of fixed-size elements (including words, tiles, and glyphs),
and literal lists of byte values. The collection address and length are captured when the loop
begins; elements are read as each iteration starts. The iterator holds a copy, so assigning to it
or passing it to a function that modifies it does not change the collection. Its RAM allocation
matches the element size: for example, 16 bytes for a tile or eight for a glyph. The current
compiler accepts only byte literals in a directly written list.

# Interrupt handlers

A program may define one IRQ handler and one NMI handler. Both are optional, top-level functions
with no parameters and an optional `void` return type:

```whizlang
u8 music_tick = 0

func irq on_irq():
    music_tick += 1
endfunc

func nmi on_link_byte():
    ; Handle a completed link byte.
endfunc
```

You may write `func irq void on_irq()` or `func nmi void on_link_byte()` if you prefer to
include the return type. The short `f` spelling also works.

The BIOS dispatches these through `$6026` and `$6023`, respectively, when its callback-enable
byte `$000C` is nonzero. An omitted handler returns immediately. The compiler preserves CPU
registers, status, and compiler workspace around each callback. Ordinary program variables are
shared, so handlers can communicate with foreground code; coordinate multi-byte accesses and
other shared state explicitly. Handlers can call WL functions, but must not call BIOS services,
enable nested interrupts, or use inline assembly to corrupt the stack or interrupted workspace.
These restrictions are not checked through inline assembly. The BIOS enables callbacks before
cartridge entry, so a handler must be safe even before top-level initialization completes.

The wrapper saves compiler workspace on the 256-byte hardware stack. Its size grows with the
program, and callbacks, BIOS code, foreground calls, and a possible link NMI all share that stack;
ensure the deepest combination fits. A second NMI can interrupt an NMI handler: prevent that at the
source or design explicitly for reentry. See [interrupt convention](MEMORY_ALLOCATION.md#interrupt-convention).

# Functions

Functions in WhizLang allow you to encapsulate a block of code and reuse it multiple times. Functions can take parameters and return values.

Tile, glyph, and sprite parameters refer to the caller's existing value: call `draw(image)` and the
compiler passes its address. `@image` inside the function returns the address of that value, including
when the caller supplies a constant in ROM. A WhizLang assignment to a parameter changes the
caller's mutable value. The compiler follows WhizLang calls to identify parameter writes and rejects
passing a constant to a function that may write it. An explicit `const tile` or `const glyph`
parameter additionally rejects writes in the function itself. Inline assembly and raw numeric
addresses remain opaque to this checking. A graphic argument can be a named value, array element, or graphic returned by a function; references cannot currently be declared as
independent variables. Assigning through a graphic parameter temporarily uses eight or 16 stack bytes. In inline
assembly, a graphic parameter name denotes its two-byte address slot; use `@image` in WhizLang to
obtain the referred-to address.

A function may return a `tile`, `glyph`, or `sprite` by value. The returned graphic is copied into a
compiler-managed temporary, so later calls or changes to the original cannot change that result.
It can initialize or be assigned to a graphic, initialize an array element, or be passed directly
to another function. If that function modifies its parameter, it modifies the temporary rather
than the original value. Each used graphic call site reserves 16 bytes for a tile or eight bytes
for a glyph, or 64 bytes for a sprite in RAM; ignored return values need no such temporary.

```whizlang
func glyph choose_icon(u8 index):
    return icons[index]
endfunc

glyph selected = choose_icon(0)
draw(choose_icon(1))
```

Functions may call other functions. Direct or indirect recursion is a compile-time error, including
recursive cycles involving overloaded functions. The compiler checks calls after selecting the
overload; calls hidden inside inline assembly are not visible to that check.

The compiler may share parameter and temporary storage between functions whose calls cannot overlap;
taking a slot's address makes it exclusive. See the [allocation and interrupt convention]
(MEMORY_ALLOCATION.md) for inline assembly and interrupt restrictions.

WhizLang functions do not promise to preserve CPU registers across calls. The compiler is
responsible for keeping live WhizLang values available across a call. Generated functions return
8-bit scalar values in A, and 16-bit scalar values with the low byte in A and the high byte in X.
Graphic returns use A and X to pass the source address to the caller, which copies the value before
it can be overwritten. BIOS wrappers supply each
service's required register and RAM inputs explicitly. Interrupt callbacks follow the separate
[interrupt convention](MEMORY_ALLOCATION.md#interrupt-convention).

Functions are declared using the `func` or `f` keyword, followed by the return type (if any), the function name, and the parameter list in parentheses, followed by a colon. The function body is then defined, and the function is closed with `endfunc` or `endf`.

EXAMPLE:

```whizlang
func u8 add(u8 num_a, u8 num_b):
    return num_a + num_b
endfunc

u8 result = add(5, 3)   ; result is now 8
```

A non-void function must return a value on every path that can reach its end. The compiler conservatively assumes loops can exit, except for a `while` with a literal true condition.

If a function is declared without a return type, it is assumed to return `void`. Returning a value from such a function is not allowed, and using such a function in an expression that expects a value is also not allowed.

EXAMPLE:

```whizlang
f print_message():
    ; print a message to the screen
    ; no return value
endf

print_message()
```

Functions can be overloaded in WhizLang, meaning you can define multiple functions with the same name but different parameter lists. The compiler will determine which function to call based on the number and types of arguments provided.

EXAMPLE:

```whizlang
func void display_text(str text, u8 dest_x, u8 dest_y):
    ; display a string at the specified coordinates
endfunc

func void display_text(c8 character, u8 dest_x, u8 dest_y):
    ; display a single character at the specified coordinates
endfunc

display_text("Hello", 10, 5)
display_text('A', 10, 5)
```

## 16-bit byte accessors

Use `[lo]` and `[hi]` to access the low and high bytes of a `u16`, `s16`, or `p16` value.
Each accessor has type `u8` and exposes the raw little-endian representation. For `p16` this
means the encoded fixed-point bytes, without a numeric conversion.

```whizlang
u16 value = $3456
u8 high = value[hi]   ; $34
u8 low = value[lo]     ; $56
value[hi] = $12        ; value is now $1256
```

The accessors also work on 16-bit expressions and array elements; an expression or index is
evaluated once per access. A byte of a mutable variable or array element can be assigned or used
with compound assignment, and `@value[hi]` gives its address. Bytes of constants and temporary
expression results cannot be assigned. `lo` and `hi` are contextual: when indexing an array,
they can still name ordinary index variables.

Inside `asm(...)`, use the same notation for a named 16-bit variable or constant:

```whizlang
asm(
    lda value[lo]      ; load the low byte from its RAM slot
    sta $000
    lda value[hi]
    sta $001
)
```

For a constant, the accessor supplies the byte value as an assembler operand; use `#` when an
immediate value is needed. For a variable, the accessor supplies the address of its byte. Inline
assembly does not evaluate arbitrary WhizLang expressions or dynamic array indexes.


# Assembly

WhizLang allows embedding assembly code within the source code using `asm(...)`. The lexer preserves
the complete block as one opaque `ASM_BLOCK` token and leaves its body unchanged for a later
compiler/assembler stage. It does not tokenize or validate instruction mnemonics, addressing modes,
or operands. Parentheses inside quoted strings and semicolon comments do not close the block; nested
parentheses are balanced.

An assembly block must establish any register and flag values it needs. WhizLang statements outside
the block do not promise particular register or flag values on entry; optimization may remove or
change those statements' generated instructions.

**Caution:** In an assembly operand, a named scalar variable or parameter is replaced with its RAM
address. The 6502 `#` prefix still means an immediate value: it does not load the value stored at
that address. For example, if the compiler places `width` at `$0020`:

```whizlang
asm(
    lda width          ; lda $0020: load width's value from RAM
    lda #width         ; lda #$0020: load the address $20 as an immediate value
)
```

Use `lda width`, `ldx width`, or `ldy width` to load a variable's value. The compiler chooses its
address, which can change between builds; an immediate operand may also be out of range if that
address exceeds one byte. Named constants instead expand to their constant values, so use `#` when
loading a constant as an immediate value. In ordinary WhizLang expressions, `width` means its value
and `@width` means its address.

EXAMPLE:

```whizlang
asm(
    lda #$01
    sta $200
)
```
