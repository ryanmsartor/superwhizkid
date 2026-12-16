# WhizLang parser first pass

The parser reads WhizLang source and prints a JSON abstract syntax tree:

```sh
python3 src/whizlang/parser.py src/whizlang/examples/example1.wl
```

It handles the constructs used by `example1.wl` and `bios_calls.wl`, including typed arrays,
function parameters, conditionals, returns, and opaque assembly blocks. It also accepts list literals,
unary expressions, call arguments, range and collection `for` loops, increment and decrement,
named bitfield initializers, tile rows, and multiline block headers and parenthesized expressions.
Declaration modifiers `const`,
`zp`/`zeropage`, and `temp`/`t`/`local`/`scratch` require an explicit data type. A function
without an explicit return type is accepted for compatibility with the example; its meaning has
not been resolved by semantic analysis. Syntax errors include a line and column.

This is a parser only: it does not resolve names, validate types, allocate storage, interpret
assembly, or generate machine code. Other documented language constructs are not yet supported.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
