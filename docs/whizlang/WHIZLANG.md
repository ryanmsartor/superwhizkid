# WhizLang

WhizLang (WL) is a high-level programming language designed specifically for creating games and other applications for the Bit Corporation Gamate.


# Character and Number Encodings

All WL source is assumed to be written in ASCII encoding.

Numeric literals can be expressed in decimal, hexadecimal (prefixed with `$` or `0x`), or binary (prefixed with `%`) formats. Such representations must form complete bytes or words, e.g. `0xFF0A` or `%10101010`.

WL keywords and identifiers are case-insensitive and must be separated by whitespace or other delimiters to be recognized correctly. The contents of character literals and string literals are treated as raw sequences of characters and **are** case-sensitive.

## Whitespace

Whitespace in WhizLang is used to separate tokens, but only the line break character (`\n`) is considered semantic. Indentation is not significant, and multiple spaces or tabs are treated as a single separator.

```whizlang
        arr u8 numbers = [1, 2, 3, 4, 5]
    if numbers[0] == 1:
numbers[1] += numbers[0]
    else:
            numbers[1] -= numbers[0]
                        fi
```
above: valid WhizLang code despite being completely unhinged.


Certain constructs - those terminated by a colon (such as `if` and `while` blocks) or any expression inside parentheses, can span multiple lines for better readability. The line breaks within these constructs are considered normal whitespace rather than statement delimiters.

Alphanumeric characters across two different tokens must be separated by either whitespace or other characters (`()[],;:+-*/%&|!<>=`) to be recognized correctly.

## Escape Sequences

WL supports the following escape sequences within character and string literals. These sequences allow you to represent special characters that cannot be typed directly.

| Escape | Description |
|--------|-------------|
| `\\`   | Backslash |
| `\'`   | Single quote |
| `\"`   | Double quote |
| `\n`   | Newline |
| `\t`   | Horizontal tab |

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


# Variables and Constants

In WL, variables are named storage locations in RAM, and as such can change during program execution.

All variables' lengths must be known at compile time, as the compiler needs to allocate the appropriate amount of memory for them in RAM. The Gamate itself cannot dynamically allocate memory during program execution. All variables are global in scope except for the control variable of a `for` loop.

Constants are similar, but in ROM, meaning their values must be known at compile time and cannot be changed during program execution. In the case of 1-byte constants, the compiler inlines their values rather than reading from a fixed ROM location.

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
| `arr`  | `a`, `array` | Sequence of elements of the same type | `arr u8 numbers = [1, 2, 3]` |
| `str`  | `s`, `string` | Sequence of characters | `str name = "Hello"` |
| `dict`  | `d`, `struct` | Sequence of elements of arbitrary type, indexed by keys | `dict playerStats = [u8 health = 100, p16 speed = 50.5, str name = "Alice"]` |
| `tile`  | `t128` | A sequence of 16 bytes, which can be represented using eight eight-digit quartal numbers | `tile pattern_a = [ 30200203 01233210 01122110 01111100 01323100 12312000 01323100 01213123 ]` |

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

to add a new bit to a field that hasn't yet had 8 bits defined:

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
p16 largeNumber = 1000.25
```

When assigning literal values to `p8` or `p16` variables, the compiler will automatically convert the literal to the appropriate fixed-point representation based on the type's precision, rounding as necessary.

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

At present, WhizLang only supports arithmetic operations involving two or more variables if all the variables are of compatible types.

## Shortcut Operators

WhizLang supports shortcut operators for common arithmetic operations. These operators combine an arithmetic operation with assignment, allowing you to update the value of a variable more concisely.

### Assignment Shortcut Operators

The assignment shortcut operators include:

- `+=` : addition assignment
- `-=` : subtraction assignment
- `*=` : multiplication assignment
- `/=` : division assignment
- `%=` : modulo assignment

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

Complex conditions can be created using the logical operators `&&` (and), `||` (or), and parentheses `()` to group expressions. These operators allow you to combine multiple Boolean expressions to form more sophisticated conditional checks.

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

The `while` loop in WhizLang allows you to repeatedly execute a block of code as long as a specified condition evaluates to `true`. The condition is checked before each iteration, and the loop continues until the condition becomes `false`.

EXAMPLE:

```whizlang
u8 counter = 0

while counter < 5:
    ; do something while the condition is true
    counter = counter + 1
done
```

Because the counter variable in the above example is treated as a first-class variable that is allocated by the compiler and never freed, it is preferable to use the `for` loop when the number of iterations is known in advance.

## `for` Loop

The `for` loop in WhizLang is used to iterate over a range of values or elements in a collection. It is particularly useful when the number of iterations is known in advance.

Temporary variables used as loop counters or iterators are automatically managed by the compiler and do not require explicit allocation or deallocation. They are assumed to be `u8`.

EXAMPLE:

```whizlang
for i in 0..5:
    ; do something for each value of i from 0 to 4
done
```

You can also iterate over elements in a collection, such as arrays or lists, using the `for` loop.

EXAMPLE:

```whizlang
arr u8 numbers = [1, 2, 3, 4, 5]

for num in numbers:
    ; do something with each element in the array
done
```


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

If a function is declared without a return type, it is assumed to return `void`. Returning a value from such a function is not allowed, and using such a function in an expression that expects a value is also not allowed.

EXAMPLE:

```whizlang
f print_message():
    ; print a message to the screen
    ; no return value
endf

print_message()
```