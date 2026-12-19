<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# Using the WhizLang lexer

To inspect a source file, run the following from the repository root with Python 3.10 or newer.
Replace `path/to/game.wl` with the path to your source file.

```sh
python3 src/whizlang/lexer.py "path/to/game.wl"
```

If your current directory is `src/whizlang`, use `python3 lexer.py "path/to/game.wl"`.
The source path is relative to your current directory.

The output has one line per token, including newline and end-of-file tokens. For example, the
source `u8 score = 35` produces `KEYWORD`, `IDENTIFIER`, `OPERATOR`, and `INTEGER` tokens,
followed by `EOF` and, if the file ends with a line break, a `NEWLINE` before `EOF`.

Each token contains its kind, original text, one-based line and column, zero-based character
offset, and value. The value is the normalized keyword, parsed integer, decoded quoted literal,
or other token-specific value. The command prints `text` and `value` with Python's `repr`, so
line breaks and escape characters remain visible. Comments and non-newline whitespace are
skipped.

An unprefixed four-digit `bcd24` suffix literal such as `1234FF` is returned as a
`BCD_INTEGER` token. Six-digit `$` and `0x` forms remain `HEX_INTEGER` tokens; the
type checker interprets them as packed bytes in a `bcd24` context.

An unquoted path following `import` is returned as a single `IMPORT_PATH` token, including
slashes, dots, and hyphens. A quoted import path remains a `STRING` token.

Inside a glyph literal, each unprefixed row is returned as a `GLYPH_ROW` token. Its `text` retains
the original `0`, `1`, `.`, and `#` characters; its `value` normalizes them to binary digits.
`%`-prefixed binary rows remain `BINARY_INTEGER` tokens. Tile rows are returned as `TILE_ROW`
tokens; their `text` retains the original `0`–`3` digits and dots, while `value` replaces dots
with zeroes.

An `asm(...)` block is returned as one `ASM_BLOCK` token. Its `text` contains the complete block;
its `value` contains the raw body between the outer parentheses. The lexer preserves assembly
mnemonics, operands, punctuation, comments, and line breaks without interpreting them. A later
compiler or assembler stage is responsible for parsing and validating that body.

Outside an assembly block, the prefix `@` is returned as an `OPERATOR` token for address-of syntax.

## Invalid input

The default `lex` function returns an `INVALID` token for unrecognized input and unterminated
quoted literals. It does not stop at the first invalid token. The command above displays these
tokens with the rest of the output and exits with status 1 if any are present. It exits with
status 0 when no invalid tokens are found, or status 2 for argument, file, or decoding errors.

For Python code that should raise `LexicalError` on an unterminated quoted literal, use
`Lexer(source, raise_errors=True).lex()`. Other invalid input can still produce `INVALID` tokens.
An unterminated block comment is currently consumed through end of file without an error.

The command reads ASCII, as specified in [WhizLang](../WHIZLANG.md). A file containing non-ASCII
bytes produces a decoding error before the lexer runs.
