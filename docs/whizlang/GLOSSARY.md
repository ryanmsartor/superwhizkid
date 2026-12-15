# WhizLang Keyword and Operator Reference

This table collects the keywords and operators mentioned in [`WHIZLANG.md`](WHIZLANG.md) so far.

| Keyword or operator | Category | Meaning | `WHIZLANG.md` sections |
|---------------------|----------|---------|------------------------|
| `%` | Literal prefix | Prefixes a binary bitfield literal, as in `%00000000`. | [f8 Type](WHIZLANG.md#f8-type) |
| `%=` | Assignment shortcut operator | Modulo assignment. | [Assignment Shortcut Operators](WHIZLANG.md#assignment-shortcut-operators) |
| `$` | Numeric prefix | Starts a hexadecimal literal, as in `$FF0A`. | [Character and Number Encodings](WHIZLANG.md#character-and-number-encodings) |
| `_` | Identifier and numeric separator | `_` may begin or occur within an identifier and may separate digits in a numeric literal. | [Underscore use](WHIZLANG.md#underscore-use) |
| `&&` | Logical operator | Combines conditions with logical AND. | [Conditional Statements](WHIZLANG.md#conditional-statements), [if Statement](WHIZLANG.md#if-statement) |
| `()` | Grouping syntax | Groups subexpressions to control evaluation order. | [Conditional Statements](WHIZLANG.md#conditional-statements), [if Statement](WHIZLANG.md#if-statement) |
| `*` | Arithmetic operator | Multiplies values. | [Arithmetic Operators](WHIZLANG.md#arithmetic-operators) |
| `*=` | Assignment shortcut operator | Multiplication assignment. | [Assignment Shortcut Operators](WHIZLANG.md#assignment-shortcut-operators) |
| `+` | Arithmetic operator | Adds values, as in `counter = counter + 1`. | [Assignment Statements](WHIZLANG.md#assignment-statements) |
| `++` | Increment operator | Increases a byte value by 1. | [Increment and Decrement Operators](WHIZLANG.md#increment-and-decrement-operators) |
| `+=` | Assignment shortcut operator | Addition assignment. | [Assignment Shortcut Operators](WHIZLANG.md#assignment-shortcut-operators) |
| `,` | Separator | Separates elements or fields in collection literals. | [Compound Types](WHIZLANG.md#compound-types), [Assignment Statements](WHIZLANG.md#assignment-statements) |
| `-` | Negative sign | Prefixes a negative numeric literal, as in `-12` or `-200`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `--` | Decrement operator | Decreases a byte value by 1. | [Increment and Decrement Operators](WHIZLANG.md#increment-and-decrement-operators) |
| `-=` | Assignment shortcut operator | Subtraction assignment. | [Assignment Shortcut Operators](WHIZLANG.md#assignment-shortcut-operators) |
| `..` | Range operator | Expresses a numeric range in a `for` loop; the upper bound is excluded. | [for Loop](WHIZLANG.md#for-loop) |
| `.` | Fixed-point separator | Separates the whole and fractional parts of a fixed-point decimal literal, as in `10.5`. | [p8 and p16 Types](WHIZLANG.md#p8-and-p16-types) |
| `/` | Arithmetic operator | Divides values. | [Arithmetic Operators](WHIZLANG.md#arithmetic-operators) |
| `/=` | Assignment shortcut operator | Division assignment. | [Assignment Shortcut Operators](WHIZLANG.md#assignment-shortcut-operators) |
| `:` | Block syntax | Terminates a control-flow block header. | [if Statement](WHIZLANG.md#if-statement), [while Loop](WHIZLANG.md#while-loop), [for Loop](WHIZLANG.md#for-loop) |
| `;` | Comment syntax | Starts a comment that continues to the end of the line. | [Comments](WHIZLANG.md#comments) |
| `;( ... )` | Block-comment syntax | Starts a multi-line comment and ends at the first closing parenthesis. | [Comments](WHIZLANG.md#comments) |
| `<` | Comparison operator | Tests whether the left value is less than the right value. | [if Statement](WHIZLANG.md#if-statement) |
| `<=` | Comparison operator | Tests whether the left value is less than or equal to the right value. | [if Statement](WHIZLANG.md#if-statement) |
| `<>` | Alternative operator | Alternative for `!=`. | [if Statement](WHIZLANG.md#if-statement) |
| `=` | Assignment operator | Assigns the value of an expression to a variable. | [Assignment Statements](WHIZLANG.md#assignment-statements) |
| `==` | Comparison operator | Tests whether two values are equal. | [if Statement](WHIZLANG.md#if-statement) |
| `!=` | Comparison operator | Tests whether two values are not equal. | [if Statement](WHIZLANG.md#if-statement) |
| `>` | Comparison operator | Tests whether the left value is greater than the right value. | [if Statement](WHIZLANG.md#if-statement) |
| `>=` | Comparison operator | Tests whether the left value is greater than or equal to the right value. | [if Statement](WHIZLANG.md#if-statement) |
| `[]` | Collection and index syntax | Creates or indexes a collection. | [Compound Types](WHIZLANG.md#compound-types), [arr Type](WHIZLANG.md#arr-type), [str Type](WHIZLANG.md#str-type) |
| `'...'` | Character literal syntax | Delimits an ASCII character literal, as in `'A'`. | [Primitive Types](WHIZLANG.md#primitive-types), [Assignment Statements](WHIZLANG.md#assignment-statements) |
| `"..."` | String literal syntax | Delimits a string literal, as in `"Hello"`. | [str Type](WHIZLANG.md#str-type) |
| `\\` | Escape sequence | Represents a literal backslash in a character or string literal. | [Escape Sequences](WHIZLANG.md#escape-sequences) |
| `\'` | Escape sequence | Represents a literal single quote in a character or string literal. | [Escape Sequences](WHIZLANG.md#escape-sequences) |
| `\"` | Escape sequence | Represents a literal double quote in a character or string literal. | [Escape Sequences](WHIZLANG.md#escape-sequences) |
| `\n` | Escape sequence | Represents a newline character in a character or string literal. | [Escape Sequences](WHIZLANG.md#escape-sequences) |
| `\t` | Escape sequence | Represents a horizontal tab in a character or string literal. | [Escape Sequences](WHIZLANG.md#escape-sequences) |
| `\|\|` | Logical operator | Combines conditions with logical OR. | [Conditional Statements](WHIZLANG.md#conditional-statements), [if Statement](WHIZLANG.md#if-statement) |
| `0x` | Numeric prefix | Starts a hexadecimal literal, as in `0xFF0A`. | [Character and Number Encodings](WHIZLANG.md#character-and-number-encodings) |
| `a` | Type alias | Alternative for `arr`. | [Compound Types](WHIZLANG.md#compound-types) |
| `arr` | Compound type | Fixed-size sequence of elements with the same type. | [Compound Types](WHIZLANG.md#compound-types), [arr Type](WHIZLANG.md#arr-type) |
| `array` | Type alias | Alternative for `arr`. | [Compound Types](WHIZLANG.md#compound-types) |
| `b1` | Special type | Boolean type used implicitly for one bit of an `f8` field; it cannot be declared outside an `f8`. | [f8 Type](WHIZLANG.md#f8-type), [b8 and b1 Types](WHIZLANG.md#b8-and-b1-types) |
| `b8` | Primitive type | Boolean value: 0 or 1. | [Primitive Types](WHIZLANG.md#primitive-types), [b8 and b1 Types](WHIZLANG.md#b8-and-b1-types), [if Statement](WHIZLANG.md#if-statement) |
| `bool` | Type alias | Alternative for `b8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `byte` | Type alias | Alternative for `u8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `c8` | Primitive type | ASCII-encoded character. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `char` | Type alias | Alternative for `c8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `const` | Declaration keyword | Declares a compile-time constant. | [Variables and Constants](WHIZLANG.md#variables-and-constants) |
| `d` | Type alias | Alternative for `dict`. | [Compound Types](WHIZLANG.md#compound-types) |
| `dict` | Compound type | Ordered sequence of elements of arbitrary types, indexed by keys. | [Compound Types](WHIZLANG.md#compound-types) |
| `done` | Control-flow keyword | Ends a `while` or `for` loop. | [while Loop](WHIZLANG.md#while-loop), [for Loop](WHIZLANG.md#for-loop) |
| `elif` | Control-flow keyword | Begins an additional condition after `if` or a previous `elif`. | [if Statement](WHIZLANG.md#if-statement) |
| `else` | Control-flow keyword | Begins the alternative block when preceding conditions are false. | [if Statement](WHIZLANG.md#if-statement) |
| `endf` | Keyword alias | Alternative for `endfunc`; closes an `f` function. | [Functions](WHIZLANG.md#functions) |
| `endfunc` | Control-flow keyword | Closes a `func` function. | [Functions](WHIZLANG.md#functions) |
| `f` | Keyword alias | Alternative for `func`. | [Functions](WHIZLANG.md#functions) |
| `f8` | Primitive type | Bitfield containing eight Boolean values. | [Primitive Types](WHIZLANG.md#primitive-types), [f8 Type](WHIZLANG.md#f8-type) |
| `false` | Boolean keyword | Boolean false, represented by 0. | [b8 and b1 Types](WHIZLANG.md#b8-and-b1-types), [if Statement](WHIZLANG.md#if-statement), [while Loop](WHIZLANG.md#while-loop) |
| `fi` | Control-flow keyword | Ends an `if`, `elif`, or `else` block. | [if Statement](WHIZLANG.md#if-statement) |
| `field` | Type alias | Alternative for `f8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `fixed` | Type alias | Alternative for `p16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `fixed8` | Type alias | Alternative for `p8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `for` | Control-flow keyword | Begins a loop over a numeric range or collection. | [for Loop](WHIZLANG.md#for-loop) |
| `fp` | Type alias | Alternative for `p16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `fp8` | Type alias | Alternative for `p8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `func` | Declaration keyword | Declares a function. | [Functions](WHIZLANG.md#functions) |
| `if` | Control-flow keyword | Begins a conditional block. | [if Statement](WHIZLANG.md#if-statement) |
| `in` | Control-flow keyword | Connects a loop counter or iterator to a range or collection. | [for Loop](WHIZLANG.md#for-loop) |
| `long` | Type alias | Alternative for `u16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `p16` | Primitive type | 8:8-bit fixed-point number. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `p8` | Primitive type | Unsigned 4:4-bit fixed-point number. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `point` | Type alias | Alternative for `p16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `point8` | Type alias | Alternative for `p8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `return` | Control-flow keyword | Returns a value or control from a function. | [Functions](WHIZLANG.md#functions) |
| `s` | Type alias | Alternative for `str`. | [Compound Types](WHIZLANG.md#compound-types) |
| `s16` | Primitive type | Signed 16-bit integer: -32768 to 32767. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `s8` | Primitive type | Signed 8-bit integer: -128 to 127. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `sbyte` | Type alias | Alternative for `s8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `sint` | Type alias | Alternative for `s8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `slong` | Type alias | Alternative for `s16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `str` | Compound type | Fixed-size sequence of characters. | [Compound Types](WHIZLANG.md#compound-types), [str Type](WHIZLANG.md#str-type) |
| `string` | Type alias | Alternative for `str`. | [Compound Types](WHIZLANG.md#compound-types) |
| `struct` | Type alias | Alternative for `dict`. | [Compound Types](WHIZLANG.md#compound-types) |
| `sword` | Type alias | Alternative for `s16`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `true` | Boolean keyword | Boolean true, represented by 1. | [b8 and b1 Types](WHIZLANG.md#b8-and-b1-types), [if Statement](WHIZLANG.md#if-statement), [while Loop](WHIZLANG.md#while-loop) |
| `u16` | Primitive type | Unsigned 16-bit integer: 0 to 65535. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `u8` | Primitive type | Unsigned 8-bit integer: 0 to 255. | [Primitive Types](WHIZLANG.md#primitive-types), [Assignment Statements](WHIZLANG.md#assignment-statements) |
| `uint` | Type alias | Alternative for `u8`. | [Primitive Types](WHIZLANG.md#primitive-types) |
| `void` | Special type | Indicates that a function returns no value. | [Functions](WHIZLANG.md#functions) |
| `while` | Control-flow keyword | Begins a loop that repeats while its condition is true. | [while Loop](WHIZLANG.md#while-loop) |
| `word` | Type alias | Alternative for `u16`. | [Primitive Types](WHIZLANG.md#primitive-types) |