# WhizLang parser

The parser reads WhizLang source and prints a JSON abstract syntax tree:

```sh
python3 src/whizlang/parser.py src/whizlang/examples/example1.wl
```

The file-based parser parses each file and expands its top-level imports into one program. Imports use
the standard library directory and the main source file's directory as described in
[Imports](../WHIZLANG.md#imports). The Python `parse(source)` function returns import nodes; use
`parse_file(path)` to load dependencies and preserve their source locations.

It handles the complete documented declaration, expression, control-flow, graphics-literal,
function-overload, typed-literal, accessor, interrupt, and opaque-assembly syntax. Collection
items may use commas or whitespace, and block headers and parenthesized expressions may span
lines.
Declaration modifiers `const`,
`zp`/`zeropage`, and `temp`/`t`/`local`/`scratch` require an explicit data type. A function
without an explicit return type has type `void`. Syntax errors include a line and column.

This is a parser only: it does not resolve names, validate types, allocate storage, interpret
assembly, or generate machine code. Semantic and type errors are reported by later stages.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
