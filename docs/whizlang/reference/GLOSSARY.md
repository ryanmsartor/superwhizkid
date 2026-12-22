# WhizLang Keyword and Operator Reference

This reference collects the language tokens, types, operators, and built-ins
mentioned in [`WHIZLANG.md`](../WHIZLANG.md).

| Keyword or operator | Category | Meaning | `WHIZLANG.md` sections |
|---------------------|----------|---------|------------------------|
| `!=` | Comparison operator | Tests whether two values are not equal. | [if Statement](../WHIZLANG.md#if-statement) |
| `[abs]` | Contextual accessor | Returns the unsigned magnitude of an `s8` or `s16` value. | [Arithmetic Operators](../WHIZLANG.md#arithmetic-operators) |
| `value[type]` | Typed literal | Fixes a literal's scalar or zero-graphic type for checking and overload resolution. | [Arithmetic Operators](../WHIZLANG.md#arithmetic-operators) |
| `"..."` | String literal syntax | Delimits a length-prefixed string literal, as in `"Hello"`. | [str Type](TYPES.md#str-type) |
| `$` | Numeric prefix | Starts a hexadecimal literal, as in `$FF0A`. | [Character and Number Encodings](../WHIZLANG.md#character-and-number-encodings) |
| `%` | Arithmetic operator and literal prefix | Computes a remainder, or prefixes a binary literal such as `%00000000`. | [f8 Type](TYPES.md#f8-type) |
| `%=` | Assignment shortcut operator | Modulo assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `&&` | Logical operator | Combines conditions with logical AND. | [Conditional Statements](../WHIZLANG.md#conditional-statements), [if Statement](../WHIZLANG.md#if-statement) |
| `&` | Bitwise operator | Combines corresponding integer bits with AND. | [Bitwise Operators](../WHIZLANG.md#bitwise-operators) |
| `&=` | Assignment shortcut operator | Bitwise AND assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `!` | Logical operator | Inverts a `b1` or `b8` value. | [Conditional Statements](../WHIZLANG.md#conditional-statements) |
| `'...'` | Character literal syntax | Delimits a character literal, as in `'A'`; `c8` and `str` literals use the F012 selector encoding. | [F012-selector character encoding](../WHIZLANG.md#f012-selector-character-encoding), [Assignment Statements](../WHIZLANG.md#assignment-statements) |
| `()` | Grouping syntax | Groups subexpressions to control evaluation order. | [Conditional Statements](../WHIZLANG.md#conditional-statements), [if Statement](../WHIZLANG.md#if-statement) |
| `*` | Arithmetic operator | Multiplies values. | [Arithmetic Operators](../WHIZLANG.md#arithmetic-operators) |
| `*=` | Assignment shortcut operator | Multiplication assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `+` | Arithmetic operator | Adds values, as in `counter = counter + 1`. | [Assignment Statements](../WHIZLANG.md#assignment-statements) |
| `++` | Increment operator | Increases a value by 1. | [Increment and Decrement Operators](../WHIZLANG.md#increment-and-decrement-operators) |
| `+=` | Assignment shortcut operator | Addition assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `,` | Separator | Separates elements or fields in collection literals. | [Compound Types](../WHIZLANG.md#compound-types), [Assignment Statements](../WHIZLANG.md#assignment-statements) |
| `-` | Arithmetic operator and negative sign | Subtracts values or prefixes a negative numeric literal. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `--` | Decrement operator | Decreases a value by 1. | [Increment and Decrement Operators](../WHIZLANG.md#increment-and-decrement-operators) |
| `-=` | Assignment shortcut operator | Subtraction assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `.` | Fixed-point separator | Separates the whole and fractional parts of a fixed-point decimal literal, as in `10.5`. | [p8](TYPES.md#p8-type) and [p16](TYPES.md#p16-type) |
| `..` | Range operator | Expresses a numeric range in a `for` loop; the upper bound is excluded. | [for Loop](../WHIZLANG.md#for-loop) |
| `/` | Arithmetic operator | Divides values. | [Arithmetic Operators](../WHIZLANG.md#arithmetic-operators) |
| `/=` | Assignment shortcut operator | Division assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `\|\|` | Logical operator | Combines conditions with logical OR. | [Conditional Statements](../WHIZLANG.md#conditional-statements), [if Statement](../WHIZLANG.md#if-statement) |
| `0x` | Numeric prefix | Starts a hexadecimal literal, as in `0xFF0A`. | [Character and Number Encodings](../WHIZLANG.md#character-and-number-encodings) |
| `:` | Block syntax | Terminates a control-flow block header. | [if Statement](../WHIZLANG.md#if-statement), [while Loop](../WHIZLANG.md#while-loop), [for Loop](../WHIZLANG.md#for-loop) |
| `;` | Comment syntax | Starts a comment that continues to the end of the line. | [Comments](../WHIZLANG.md#comments) |
| `;( ... )` | Block-comment syntax | Starts a multi-line comment and ends at the first closing parenthesis. | [Comments](../WHIZLANG.md#comments) |
| `<` | Comparison operator | Tests whether the left value is less than the right value. | [if Statement](../WHIZLANG.md#if-statement) |
| `<=` | Comparison operator | Tests whether the left value is less than or equal to the right value. | [if Statement](../WHIZLANG.md#if-statement) |
| `<<` | Bitwise operator | Logically shifts integer bits left. | [Bitwise Operators](../WHIZLANG.md#bitwise-operators) |
| `<<=` | Assignment shortcut operator | Logical left-shift assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `<>` | Alternative operator | Alternative for `!=`. | [if Statement](../WHIZLANG.md#if-statement) |
| `=` | Assignment operator | Assigns the value of an expression to a variable. | [Assignment Statements](../WHIZLANG.md#assignment-statements) |
| `==` | Comparison operator | Tests whether two values are equal. | [if Statement](../WHIZLANG.md#if-statement) |
| `>` | Comparison operator | Tests whether the left value is greater than the right value. | [if Statement](../WHIZLANG.md#if-statement) |
| `>=` | Comparison operator | Tests whether the left value is greater than or equal to the right value. | [if Statement](../WHIZLANG.md#if-statement) |
| `>>` | Bitwise operator | Logically shifts integer bits right. | [Bitwise Operators](../WHIZLANG.md#bitwise-operators) |
| `>>=` | Assignment shortcut operator | Logical right-shift assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `\|` | Bitwise operator | Combines corresponding integer bits with OR. | [Bitwise Operators](../WHIZLANG.md#bitwise-operators) |
| `\|=` | Assignment shortcut operator | Bitwise OR assignment. | [Assignment Shortcut Operators](../WHIZLANG.md#assignment-shortcut-operators) |
| `@` | Address and placement operator | Returns a storage address; after a `const glyph` name, selects its F012 slot. | [Address-of operator](../WHIZLANG.md#address-of-operator), [glyph Type](TYPES.md#glyph-type) |
| `[]` | Collection, index, and conversion syntax | Creates or indexes a collection; `value[type]` explicitly converts a primitive value. | [Compound Types](../WHIZLANG.md#compound-types), [Type Conversions](../WHIZLANG.md#type-conversions) |
| `\"` | Escape sequence | Represents a literal double quote in a character or string literal. | [Escape Sequences](../WHIZLANG.md#escape-sequences) |
| `\'` | Escape sequence | Represents a literal single quote in a character or string literal. | [Escape Sequences](../WHIZLANG.md#escape-sequences) |
| `\\` | Escape sequence | Represents a literal backslash in a character or string literal. | [Escape Sequences](../WHIZLANG.md#escape-sequences) |
| `\n` | Escape sequence | Represents a newline character in a character or string literal. | [Escape Sequences](../WHIZLANG.md#escape-sequences) |
| `\t` | Escape sequence | Represents a horizontal tab in a character or string literal. | [Escape Sequences](../WHIZLANG.md#escape-sequences) |
| `_` | Identifier and numeric separator | `_` may begin or occur within an identifier and may separate digits in a numeric literal. | [Underscore use](../WHIZLANG.md#underscore-use) |
| `and` | Logical operator alias | Alternative for `&&`. | [Conditional Statements](../WHIZLANG.md#conditional-statements) |
| `arr` | Compound type | Length-prefixed, fixed-storage sequence of elements with the same type. | [Compound Types](../WHIZLANG.md#compound-types), [arr Type](TYPES.md#arr-type) |
| `array` | Type alias | Alternative for `arr`. | [Compound Types](../WHIZLANG.md#compound-types) |
| `asm(...)` | Assembly block | Preserves the complete assembly block as one `ASM_BLOCK` lexer token for later compiler/assembler processing. | [Assembly](../WHIZLANG.md#assembly) |
| `b1` | Special type | Boolean type used implicitly for one bit of an `f8` field; it cannot be declared outside an `f8`. | [f8 Type](TYPES.md#f8-type), [b1 Type](TYPES.md#b1-type) |
| `b8` | Primitive type | Boolean value: 0 or 1. | [Primitive Types](../WHIZLANG.md#primitive-types), [b8 and b1 Types](TYPES.md#b8-type), [if Statement](../WHIZLANG.md#if-statement) |
| `bcd24` | Primitive type | Three-byte packed decimal value with an optional F033 suffix. | [bcd24 Type](TYPES.md#bcd24-type) |
| `bitmap` | Compound type | Fixed-dimension, two-plane bitmap with a width and height prefix. | [bitmap Type](TYPES.md#bitmap-type) |
| `bmp` | Type alias | Alternative for `bitmap`. | [bitmap Type](TYPES.md#bitmap-type) |
| `bool` | Type alias | Alternative for `b8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `byte` | Type alias | Alternative for `u8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `c8` | Primitive type | One-byte character encoded as an F012 selector. | [F012-selector character encoding](../WHIZLANG.md#f012-selector-character-encoding), [Primitive Types](../WHIZLANG.md#primitive-types) |
| `char` | Type alias | Alternative for `c8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `const` | Declaration keyword | Declares a compile-time constant. | [Variables and Constants](../WHIZLANG.md#variables-and-constants) |
| `done` | Control-flow keyword | Ends the active `while` or `for` loop. | [while Loop](../WHIZLANG.md#while-loop), [for Loop](../WHIZLANG.md#for-loop) |
| `elif` | Control-flow keyword | Begins an additional condition after `if` or a previous `elif`. | [if Statement](../WHIZLANG.md#if-statement) |
| `else` | Control-flow keyword | Begins the alternative block when preceding conditions are false. | [if Statement](../WHIZLANG.md#if-statement) |
| `endf` | Keyword alias | Alternative for `endfunc`; closes an `f` function. | [Functions](../WHIZLANG.md#functions) |
| `endfor` | Control-flow keyword | Closes a `for` loop. | [for Loop](../WHIZLANG.md#for-loop) |
| `endfunc` | Control-flow keyword | Closes a `func` function. | [Functions](../WHIZLANG.md#functions) |
| `endif` | Control-flow keyword | Canonical ending for an `if`, `elif`, or `else` block. | [if Statement](../WHIZLANG.md#if-statement) |
| `endwhile` | Control-flow keyword | Closes a `while` loop. | [while Loop](../WHIZLANG.md#while-loop) |
| `f` | Keyword alias | Alternative for `func`. | [Functions](../WHIZLANG.md#functions) |
| `f8` | Primitive type | Bitfield containing eight Boolean values. | [Primitive Types](../WHIZLANG.md#primitive-types), [f8 Type](TYPES.md#f8-type) |
| `false` | Boolean keyword | Boolean false, represented by 0. | [b8 and b1 Types](TYPES.md#b8-type), [if Statement](../WHIZLANG.md#if-statement), [while Loop](../WHIZLANG.md#while-loop) |
| `fi` | Keyword alias | Alternative spelling for `endif`. | [if Statement](../WHIZLANG.md#if-statement) |
| `field` | Type alias | Alternative for `f8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `for` | Control-flow keyword | Begins a loop over a numeric range or collection. | [for Loop](../WHIZLANG.md#for-loop) |
| `func` | Declaration keyword | Declares a function. | [Functions](../WHIZLANG.md#functions) |
| `g64` | Type alias | Alternative for `glyph`. | [glyph Type](TYPES.md#glyph-type) |
| `glyph` | Compound type | One-bit 8×8 image stored as eight row bytes. | [glyph Type](TYPES.md#glyph-type) |
| `if` | Control-flow keyword | Begins a conditional block. | [if Statement](../WHIZLANG.md#if-statement) |
| `import` | Import keyword | Includes a source file before the main program; quotes and the `.wl` extension are optional. | [Imports](../WHIZLANG.md#imports) |
| `in` | Control-flow keyword | Connects a loop counter or iterator to a range or collection. | [for Loop](../WHIZLANG.md#for-loop) |
| `irq` | Interrupt modifier | Marks the optional periodic IRQ callback function. | [Interrupt handlers](../WHIZLANG.md#interrupt-handlers) |
| `len` | Contextual index | `value[len]` accesses the one-byte length prefix of an array or string; both accessors are read-only. | [arr Type](TYPES.md#arr-type), [str Type](TYPES.md#str-type) |
| `lo`, `hi` | Contextual indexes | Access the low or high `u8` byte of a 16-bit value or `bcd24`. | [16-bit byte accessors](../WHIZLANG.md#16-bit-byte-accessors), [bcd24 byte accessors](../WHIZLANG.md#bcd24-byte-accessors) |
| `local` | Keyword alias | Alternative spelling for `temp`; declares a temporary variable. | [Temporary Variables](../WHIZLANG.md#temporary-variables) |
| `mid` | Contextual index | Access the middle `u8` byte of a `bcd24`. | [bcd24 byte accessors](../WHIZLANG.md#bcd24-byte-accessors) |
| `nmi` | Interrupt modifier | Marks the optional link-byte NMI callback function. | [Interrupt handlers](../WHIZLANG.md#interrupt-handlers) |
| `not` | Logical operator alias | Alternative for `!`. | [Conditional Statements](../WHIZLANG.md#conditional-statements) |
| `or` | Logical operator alias | Alternative for `\|\|`. | [Conditional Statements](../WHIZLANG.md#conditional-statements) |
| `p0`, `p1` | Contextual indexes | Access the shared selector graphics bank’s plane-0 or plane-1 base address; `plane_zero` and `plane_one` are aliases. | [Selector graphics bank](TYPES.md#selector-graphics-bank) |
| `p16` | Primitive type | 8:8-bit fixed-point number. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `p8` | Primitive type | Unsigned 4:4-bit fixed-point number. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `point` | Type alias | Alternative for `p16`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `point8` | Type alias | Alternative for `p8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `return` | Control-flow keyword | Returns a value or control from a function. | [Functions](../WHIZLANG.md#functions) |
| `s16` | Primitive type | Signed 16-bit integer: -32768 to 32767. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `s8` | Primitive type | Signed 8-bit integer: -128 to 127. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `sbyte` | Type alias | Alternative for `s8`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `scratch` | Keyword alias | Alternative spelling for `temp`; declares a temporary variable. | [Temporary Variables](../WHIZLANG.md#temporary-variables) |
| `sel` | Contextual index | Access a tile or sprite’s selector within its graphics bank; `selector` is an alias. | [Selector graphics bank](TYPES.md#selector-graphics-bank) |
| `sprite` | Compound type | Two-plane 16×16 image stored as 64 bytes. | [sprite Type](TYPES.md#sprite-type) |
| `str` | Compound type | Length-prefixed sequence of F012-selector-encoded `c8` values. | [Compound Types](../WHIZLANG.md#compound-types), [str Type](TYPES.md#str-type) |
| `string` | Type alias | Alternative for `str`. | [Compound Types](../WHIZLANG.md#compound-types) |
| `sword` | Type alias | Alternative for `s16`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `t` | Keyword alias | Alternative spelling for `temp`; declares a temporary variable. | [Temporary Variables](../WHIZLANG.md#temporary-variables) |
| `t128` | Type alias | Alternative for `tile`. | [tile Type](TYPES.md#tile-type) |
| `temp` | Declaration keyword | Declares a block-local temporary; storage may be reused according to call relationships and escape analysis. | [Temporary Variables](../WHIZLANG.md#temporary-variables) |
| `tile` | Compound type | Two-plane 8×8 image stored as 16 bytes. | [tile Type](TYPES.md#tile-type) |
| `true` | Boolean keyword | Boolean true, represented by 1. | [b8 and b1 Types](TYPES.md#b8-type), [if Statement](../WHIZLANG.md#if-statement), [while Loop](../WHIZLANG.md#while-loop) |
| `u16` | Primitive type | Unsigned 16-bit integer: 0 to 65535. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `u8` | Primitive type | Unsigned 8-bit integer: 0 to 255. | [Primitive Types](../WHIZLANG.md#primitive-types), [Assignment Statements](../WHIZLANG.md#assignment-statements) |
| `void` | Special type | Indicates that a function returns no value. | [void Type](TYPES.md#void-type), [Functions](../WHIZLANG.md#functions) |
| `while` | Control-flow keyword | Begins a loop that repeats while its condition is true. | [while Loop](../WHIZLANG.md#while-loop) |
| `word` | Type alias | Alternative for `u16`. | [Primitive Types](../WHIZLANG.md#primitive-types) |
| `zeropage` | Variable-placement keyword | Places a variable in the first 256 bytes of RAM. | [Explicit zeropage](../WHIZLANG.md#explicit-zeropage) |
| `zp` | Keyword alias | Alternative spelling for `zeropage`. | [Explicit zeropage](../WHIZLANG.md#explicit-zeropage) |

## Standard NMOS 6502 instruction mnemonics

The lexer treats `asm(...)` as an opaque block and does not validate these mnemonics. This list
collects the documented NMOS 6502 instruction names for a later compiler/assembler stage; addressing
modes and operands are outside the WhizLang lexer.

`ADC`, `AND`, `ASL`, `BCC`, `BCS`, `BEQ`, `BIT`, `BMI`, `BNE`, `BPL`, `BRK`, `BVC`, `BVS`, `CLC`,
`CLD`, `CLI`, `CLV`, `CMP`, `CPX`, `CPY`, `DEC`, `DEX`, `DEY`, `EOR`, `INC`, `INX`, `INY`, `JMP`,
`JSR`, `LDA`, `LDX`, `LDY`, `LSR`, `NOP`, `ORA`, `PHA`, `PHP`, `PLA`, `PLP`, `ROL`, `ROR`, `RTI`,
`RTS`, `SBC`, `SEC`, `SED`, `SEI`, `STA`, `STX`, `STY`, `TAX`, `TAY`, `TSX`, `TXA`, `TXS`, `TYA`.
