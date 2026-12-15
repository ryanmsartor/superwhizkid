# WhizLang

WhizLang (WL) is a high-level programming language designed specifically for creating games and other applications for the Bit Corporation Gamate.


# Variables and Constants

In WL, variables are named storage locations in RAM, and as such can change during program execution. Constants are similar, but in ROM, meaning their values must be known at compile time and cannot be changed during program execution.

Variable and constant names are identifiers that must begin with, and can only contain, letters and underscores. They are not case-sensitive.

Both must be declared with a type keyword before or at the time of their first use.

Constants are declared using the `const` keyword followed by the type, while variables are declared using only the type.

## Types

There are two broad categories of data types in WL: primitives (always 1 or 2 bytes long) and compound types (combinations of primitives, of arbitrary size).

Types are not strictly enforced by the compiler, as long as the operations performed on them are valid for the underlying byte representation - however, an warning will be issued at compile timeif an operation is potentially unsafe or inconsistent with the declared type. For example, adding a `u8` to a `p8` would trigger a warning, even though the underlying bytes can be added without issue, whereas adding a `u8` to an `s` would throw an error, as an `s` is assumed to 

### Primitive Types

The primitive types in WhizLang are basically aliases for one or two bytes. The 6502 CPU only sees the raw bytes, values from 00 to FF or 0000 to FFFF.
These types are provided by the language as a convenient way for programmers to refer to these values with human-meaningful names.

| Type | Aliases | Size | Description | Range | Example |
|------|---------|------|-------------|-------|------------|
| `u8` | `byte`, `uint` | 1 byte | Unsigned 8-bit integer | 0 to 255 | `u8 name = 35` |
| `s8` | `sbyte`, `sint` | 1 byte | Signed 8-bit integer | -128 to 127 | `s8 name = -12` |
| `p8` | `fp8`, `fixed8`, `point8` | 1 byte | 4:4-bit fixed point number | 0.00 to 15.9375 | `p8 value = 0.75` |
| `c8` | `char` | 1 byte | ASCII-encoded character | 0 to 127 | `c8 letter = 'A'` |
| `b8` | `bool` | 1 byte | Boolean value | 0 or 1; true or false | `b8 flag = true` |
| `f8` | `field` | 1 byte | Bitfield of 8 Booleans | %00000000 to %11111111 | `f8 abilities = [jump = 1]` |
| `u16` | `word`, `long` | 2 bytes | Unsigned 16-bit integer | 0 to 65535 | `u16 value = 500` |
| `s16` | `sword`, `slong` | 2 bytes | Signed 16-bit integer | -32768 to 32767 | `s16 value = -200` |
| `p16` | `fp`, `fixed`, `point` | 2 bytes | 8:8-bit fixed point number | 0.00 to ~255.9961 | `p16 value = 12.34` |

### Compound Types

Compound types in WhizLang are combinations of primitive types. They can be of arbitrary size, but cannot change dimensions after declaration. The underlying structure is just a sequence of bytes. All of these are ordered.

| Type | Aliases | Description | Example |
|------|---------|-------------|---------|
| `arr`  | `array` | Sequence of elements of the same type | `arr u8 numbers = [1, 2, 3]` |
| `str`  | `string` | Sequence of characters | `str name = "Hello"` |
| `dict`  | `struct` | Sequence of elements of arbitrary type, indexed by keys | `dict playerStats = [u8 health = 100, p16 speed = 50.5, str name = "Alice"]` |

### Special Characteristics of Types

#### `arr` Type

The `arr` type represents an array, which is a sequence of elements of the same type. Arrays in WhizLang have a fixed size determined at the time of declaration and cannot change dimensions afterward. Elements are accessed by their index, starting from 0.

EXAMPLE:

declaration and assignment:
```whizlang
arr u8 numbers = [1, 2, 3]
```

accessing and changing elements:
```whizlang
numbers[0] = 10                      ; numbers now [10, 2, 3]
numbers[2] = numbers[0] + numbers[1] ; numbers now [10, 2, 12]
```

#### `str` Type

The `str` type represents a string, which is a sequence of characters. Strings in WhizLang have a fixed length determined at the time of declaration and cannot change dimensions afterward. Characters are accessed by their index, starting from 0.

EXAMPLE:

declaration and assignment:
```whizlang
str name = "Hello"
```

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

accessing individual bits (dict-style):
```whizlang
if (playerAbilities[jump]):
    // do something
fi
```
is equivalent to (array-style):
```whizlang
if (playerAbilities[0]):
    // do something
fi
```

to update after assignment:

```whizlang
playerAbilities[jump] = 0
playerAbilities[fly] = 1
```

to add a new bit to a field that hasn't yet had 8 bits defined:

```whizlang
playerAbilities[swim] = 1
```

