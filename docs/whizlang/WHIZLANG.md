# WhizLang

WhizLang (WL) is a high-level programming language designed specifically for creating games and other applications for the Bit Corporation Gamate.

# Character and Number Encodings

All WL source is assumed to be written in ASCII encoding.

Numeric literals can be expressed in decimal, hexadecimal (prefixed with `$` or `0x`), or binary (prefixed with `%`) formats. For example, `0xFF0A` and `%10101010` represent a word and a byte. A `bcd24` also accepts six-digit packed hexadecimal and an unprefixed `FF` suffix; see the [type reference](reference/TYPES.md#bcd24-type).

WL keywords and identifiers are case-insensitive and must be separated by whitespace or other delimiters to be recognized correctly. The contents of character literals and string literals are treated as raw sequences of characters and **are** case-sensitive.

## Quoted-literal escapes

Inside character and string literals, `\"`, `\'`, and `\\` represent a quote or backslash.
The lexer also recognizes `\n` and `\t`. `c8` and `str` still use the
[F012 selector encoding](reference/CHARACTER_ENCODING.md), so a decoded character that has no
selector entry is rejected when the literal is checked.

## F012-selector character encoding

WhizLang `c8` values and `str` contents use a one-byte selector encoding, patterned on a slightly modified
version of the character repertoire observed in One Million Whys and the F012 glyph-address matrix in the
[ROM analysis](../roms/F012_GLYPH_ROM_ANALYSIS.md). A source character is translated to its listed
F012 selector byte at compile time. These are Gamate character codes, not ASCII byte values. A
`c8` occupies one byte. A `str` is stored as a one-byte length prefix followed by its encoded
character bytes.

Only the characters in the [F012 selector encoding table](reference/CHARACTER_ENCODING.md)
are currently representable by `c8` and `str`.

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
                        endif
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
import graphics
import graphics.wl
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

The standard libraries cover graphics, text, controller input, timing, audio, random values,
math, collision helpers, and LCD control. See the
[standard-library reference](reference/STANDARD_LIBRARY.md) for the complete public surface.

# Variables and Constants

In WL, variables are named storage locations in RAM, and as such can change during program execution.

All variables' lengths must be known at compile time, as the compiler needs to allocate the appropriate amount of memory for them in RAM. The Gamate itself cannot dynamically allocate memory during program execution. All variables are global in scope except for the control variable of a `for` loop or those declared with the `temp` keyword or one of its aliases.

Constants are similar, but in ROM, meaning their values must be known at compile time and cannot be changed during program execution. One-byte constants may be inlined unless their address is requested with `@`; an address-taken constant receives fixed ROM storage.

Identifiers must begin with a letter or underscore and may then contain letters, digits, and
underscores. They are case-insensitive.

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

For function overloads, untyped numeric literals prefer the smallest matching type that can
represent the literal. Equally ranked matching types of the same size remain ambiguous. A
[typed literal](#arithmetic-operators), such as `25[u16]`, supplies the exact parameter type.

### Primitive Types

Primitive values occupy one, two, or three bytes. The 6502 CPU only sees their encoded bytes, not their WhizLang types.
These types are provided by the language as a convenient way for programmers to refer to these values with human-meaningful names.

| Type | Aliases | Size | Description | Range | Example |
|------|---------|------|-------------|-------|------------|
| [`bcd24`](reference/TYPES.md#bcd24-type) | — | 3 bytes | Six-digit packed decimal, with optional F033 `$FF` suffix | 0 to 999999, or 0 to 9999 with suffix | `bcd24 score = 1234` |
| [`u8`](reference/TYPES.md#u8-type) | `byte` | 1 byte | Unsigned 8-bit integer | 0 to 255 | `u8 name = 35` |
| [`s8`](reference/TYPES.md#s8-type) | `sbyte` | 1 byte | Signed 8-bit integer | -128 to 127 | `s8 name = -12` |
| [`p8`](reference/TYPES.md#p8-type) | `point8` | 1 byte | 4:4-bit fixed point number | 0.00 to 15.9375 | `p8 value = 0.75` |
| [`c8`](reference/TYPES.md#c8-type) | `char` | 1 byte | Character encoded as an F012 selector byte | 69 mapped values; see the [encoding table](reference/CHARACTER_ENCODING.md) | `c8 letter = 'A'` |
| [`b8`](reference/TYPES.md#b8-type) | `bool` | 1 byte | Boolean value | 0 or 1; true or false | `b8 flag = true` |
| [`f8`](reference/TYPES.md#f8-type) | `field` | 1 byte | Bitfield of 8 Booleans | %00000000 to %11111111 | `f8 abilities = [jump = 1]` |
| [`u16`](reference/TYPES.md#u16-type) | `word` | 2 bytes | Unsigned 16-bit integer | 0 to 65535 | `u16 value = 500` |
| [`s16`](reference/TYPES.md#s16-type) | `sword` | 2 bytes | Signed 16-bit integer | -32768 to 32767 | `s16 value = -200` |
| [`p16`](reference/TYPES.md#p16-type) | `point` | 2 bytes | 8:8-bit fixed point number | 0.00 to ~255.9961 | `p16 value = 12.34` |

### Compound Types

Compound types in WhizLang are combinations of primitive types. They can be of arbitrary size, but cannot change dimensions after declaration. The underlying structure is just a sequence of bytes. All of these are ordered.

| Type | Aliases | Description | Example |
|------|---------|-------------|---------|
| [`arr`](reference/TYPES.md#arr-type)  | `array` | Length-prefixed sequence of elements of the same type | `arr u8 numbers = [1, 2, 3]` |
| [`str`](reference/TYPES.md#str-type)  | `string` | Length-prefixed sequence of F012-selector-encoded `c8` values | `str name = "Hello"` |
| [`glyph`](reference/TYPES.md#glyph-type) | `g64` | One-bit 8×8 image stored as eight bytes | `glyph icon = [10000001 01000010 00100100 00011000 00011000 00100100 01000010 10000001]` |
| [`tile`](reference/TYPES.md#tile-type)  | `t128` | A sequence of 16 bytes, which can be represented using eight eight-digit quartal numbers | `tile pattern_a = [ 30200203 01233210 01122110 01111100 01323100 12312000 01323100 01213123 ]` |
| [`sprite`](reference/TYPES.md#sprite-type) | — | 16×16 two-plane image stored as 64 bytes | `sprite hero = [ ... ]` |
| [`bitmap`](reference/TYPES.md#bitmap-type) | `bmp` | Fixed-dimension, two-plane image with a width and height header | `bitmap image = [8, 1, 01230123]` |

## Type Conversions

Values of one primitive type can be freely assigned to variables of another primitive type, provided they are the same underlying representation. For example, `u8` and `b8` both occupy 8 bits, so a `u8` value can be assigned to a `b8` variable and vice versa. The compiler will throw a warning in these cases to alert the programmer of potential type mismatches.

To make a conversion explicit, use `value[target_type]`, where `target_type` is the type you want to convert to. The value must be a variable, constant, indexed array or string element, bitmap byte or dimension, or bitfield member. Literals, function results, and other expressions are not supported as conversion operands for now; revisit them if they become useful. An explicit conversion between different types suppresses the conversion warning. An explicit conversion to the same type instead raises a warning.



EXAMPLE:

```whizlang
b8 boolValue = true
u8 intValue = $3F

intValue = boolValue[u8]
```

The [primitive conversion reference](reference/TYPE_CONVERSIONS.md) specifies the behavior for
each supported source and target type, including range handling and Boolean canonicalization.
Conversions involving `bcd24` support named values, constants, and indexed elements; see the conversion reference for supported type pairs.

### String and 8-bit array conversions

A string can be explicitly converted to an array of `u8`, `s8`, `p8`, `c8`, `b8`, or `f8`,
and any such array can be converted to a string:

```whizlang
str text = "Hi"
arr u8 selectors = text[arr u8]
str restored = selectors[str]
```

Each element follows the corresponding `c8` rule in the [primitive conversion reference](reference/TYPE_CONVERSIONS.md). These are F012 selector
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
insufficient. Array and string `[len]` accessors are read-only; whole-collection copies can change
the length. Bitmap `[width]` and `[height]` are also read-only. Inline assembly and raw addresses
can bypass these checks.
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


## bcd24 byte accessors

A named `bcd24` value has three `u8` byte views: `[lo]` is the least significant
byte at offset 0, `[mid]` is at offset 1, and `[hi]` is the most significant byte at
offset 2. They expose the packed bytes directly, including a `$FF` suffix in `[lo]`:

```whizlang
import text
bcd24 score = [$12, $34, $FF]
_format_score_for_display(score[hi], score[mid], score[lo])
```

Read and write these views, use them in expressions, or take their addresses with `@`.
Constant views cannot be written. Named values also support the same accessors in inline
assembly: variables resolve to byte addresses and constants to byte values, so use `#`
for an immediate constant. These are raw byte writes; the program must maintain valid
packed BCD digits and use `$FF` only in the low byte. Byte writes are not validated at
runtime and do not provide automatic decimal arithmetic.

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
[allocation and interrupt convention](compiler/MEMORY_ALLOCATION.md).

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

Signed 8-bit and 16-bit values support the `[abs]` accessor. It returns the unsigned magnitude
without a library call: `s8_value[abs]` has type `u8`, and `s16_value[abs]` has type `u16`.
The accessor handles the minimum signed values (`-128` and `-32768`) without overflow.

```whizlang
s8 delta = -37
u8 distance = delta[abs]
```

Literal values may be assigned an exact scalar type with postfix brackets:

```whizlang
u16 count = 25[u16]
s8 delta = -25[s8]
p8 ratio = 1.5[p8]
bcd24 score = 123456[bcd24]
```

Typed literals must fit their target type. They retain the exact type during overload resolution,
so `25[u8]` and `25[u16]` select different overloads. Untyped literals continue using the existing
inference rules.

The graphic forms `0[glyph]`, `0[tile]`, and `0[sprite]` construct an all-zero value. They can be
used for initialization or as function arguments. Comparisons with zero test whether every stored
graphic byte is zero:

```whizlang
glyph blank = 0[glyph]
if blank == 0: ; true
endif
```

## Bitwise Operators

Integer values support bitwise AND (`&`), OR (`|`), logical left shift (`<<`), and logical right
shift (`>>`). `and` and `or` remain logical boolean operators. Shift counts are 8-bit integer
values; bits shifted beyond the expression width are discarded. Signed integers use their stored
bit patterns for these operations.

```whizlang
u8 mask = plane_zero | plane_one
u8 high_nibble = mask & $F0
u8 shifted = mask << 1
```

## Shortcut Operators

WhizLang supports shortcut operators for common arithmetic operations. These operators combine an arithmetic operation with assignment, allowing you to update the value of a variable more concisely.

### Assignment Shortcut Operators

The assignment shortcut operators include:

- `+=` : addition assignment
- `-=` : subtraction assignment
- `*=` : multiplication assignment
- `/=` : division assignment
- `%=` : modulo assignment
- `&=` : bitwise AND assignment
- `|=` : bitwise OR assignment
- `<<=` : logical left-shift assignment
- `>>=` : logical right-shift assignment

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

Conditional statements in WhizLang allow you to execute code based on certain conditions. The primary conditional statement is the `if` statement, which can be optionally followed by `else` for alternative execution paths. Close the block with `endif`; the legacy `fi` spelling remains an alias.

EXAMPLE:

```whizlang
c8 playerInitial = 'A'

if playerInitial == 'A':
    ; do something if the condition is true
else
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
else
    ; do something if none of the above conditions are true
fi
```

Note that the condition being checked is not required to be enclosed in parentheses, but must be followed by a colon(`:`). The `else` keyword may be followed by a colon, but the colon is optional. It can be a `b8`, `b1`, or any expression that evaluates to a Boolean value.

Comparison expressions may use the following operators:

- `==` : equal to
- `!=` or `<>` : not equal to
- `<`  : less than
- `>`  : greater than
- `<=` : less than or equal to
- `>=` : greater than or equal to

Complex conditions can be created using the logical operators `&&` (and), `||` (or), and parentheses `()` to group expressions. These operators evaluate left to right and short-circuit: `&&` skips its right operand when the left is zero, and `||` skips its right operand when the left is nonzero. They return `0` or `1`; either byte of a 16-bit operand makes it nonzero.

Unary `!` inverts a `b8` or `b1` value and returns the same type. Zero becomes `1`, and any nonzero value becomes `0`, so the result is always canonical. Whitespace after `!` is optional; for example, `flags[active] = !flags[active]` flips a bitfield member.

The keywords `and`, `or`, and `not` are aliases for `&&`, `||`, and `!`, respectively. They have the same precedence, types, and short-circuit behavior as their symbolic forms.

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

Loop iterators are automatically allocated by the compiler. Byte-range and literal-list iterators are `u8`; BCD ranges use a `bcd24` iterator. Collection iterators use the array element type or `c8` for strings.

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
right, when the loop begins. Byte-sized bounds use a `u8` iterator; the literal `256` is accepted
as an exclusive end, allowing `0..256` to visit all 256 values. A `bcd24` bound, a BCD-suffix
literal, or a literal outside the byte range selects a `bcd24` iterator. BCD ranges accept
`bcd24` bounds and integer literals from 0 through 999999. A suffix-bound's numeric value is
normalized to ordinary six-digit BCD for the iterator, which then increments through the full
range. A start greater than or equal to the end produces no iterations. Changing the iterator
inside a range loop changes its subsequent progress. A range exits if its iterator wraps when incremented.

Collection loops accept strings, arrays of fixed-size elements (including words, tiles, and glyphs),
and literal lists of byte values. The collection address and length are captured when the loop
begins; elements are read as each iteration starts. The iterator holds a copy, so assigning to it
or passing it to a function that modifies it does not change the collection. Its RAM allocation
matches the element size: for example, 16 bytes for a tile or eight for a glyph. The current
compiler accepts only byte literals in a directly written list.

# Functions

Functions in WhizLang allow you to encapsulate a block of code and reuse it multiple times. Functions can take parameters and return values.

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
taking a slot's address makes it exclusive. See the [allocation and interrupt convention](compiler/MEMORY_ALLOCATION.md) for inline assembly and interrupt restrictions.

WhizLang functions do not promise to preserve CPU registers across calls. The compiler is
responsible for keeping live WhizLang values available across a call. Generated functions return
8-bit scalar values in A, and 16-bit scalar values with the low byte in A and the high byte in X.
Graphic returns use A and X to pass the source address to the caller, which copies the value before
it can be overwritten. BIOS wrappers supply each
service's required register and RAM inputs explicitly. Interrupt callbacks follow the separate
[interrupt convention](compiler/MEMORY_ALLOCATION.md#interrupt-convention).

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
source or design explicitly for reentry. See [interrupt convention](compiler/MEMORY_ALLOCATION.md#interrupt-convention).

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

# Compiler

The WhizLang compiler translates source into 6502 assembly and builds a Gamate cartridge using
`ca65` and `ld65` from cc65. See [building cartridges and code generation](compiler/CODE_GENERATION.md)
for the build command, automatic banked builds, font reservation, ROM inventory reporting, and
optimization controls. The VS Code integration and editor-side compiler protocol are documented
in [editor tooling](compiler/EDITOR_TOOLING.md).

# Related documentation

- [Keyword and operator glossary](reference/GLOSSARY.md)
- [F012 character encoding table](reference/CHARACTER_ENCODING.md)
- [Type reference](reference/TYPES.md)
- [Primitive type conversion rules](reference/TYPE_CONVERSIONS.md)
- [Standard libraries](reference/STANDARD_LIBRARY.md)
- [Building cartridges and code generation](compiler/CODE_GENERATION.md)
- [RAM allocation and interrupt convention](compiler/MEMORY_ALLOCATION.md)
- [Editor tooling](compiler/EDITOR_TOOLING.md)
- Compiler stages: [lexer](compiler/LEXER_USAGE.md), [parser](compiler/PARSER_USAGE.md),
  [name resolution](compiler/NAME_RESOLUTION.md), and [type checking](compiler/TYPE_ANALYSIS.md)
