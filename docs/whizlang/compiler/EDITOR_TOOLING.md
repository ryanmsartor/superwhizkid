<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang editor tooling

The VS Code extension in `tools/vscode-whizlang` recognizes `.wl` files and provides:

- syntax highlighting;
- import-aware completion for functions, symbols, keywords, types, and accessors;
- overload parameter hints;
- compiler diagnostics from the open document and recursively imported files;
- pixel coloring and invalid-graphic diagnostics for visual `glyph`, `tile`, `sprite`, and
  `bitmap` rows;
- an empty bitmap-canvas completion and bitmap resizing;
- a side-by-side graphics drawing command with pencil, erase, rectangular copy/paste, and
  live source updates;
- an optional square-font mode for aligning visual graphic literals.

## Compiler discovery

The extension uses the first matching WhizLang compiler root:

1. `whizlang.compilerRoot`, relative to the workspace folder or absolute;
2. the active workspace root, when it contains `src/whizlang/diagnostics.py`;
3. a WhizLang compiler bundled with the extension.

`whizlang.pythonPath` selects the Python executable used for diagnostics; its default is
`python3`.

## Diagnostics protocol

[`src/whizlang/diagnostics.py`](../../../src/whizlang/diagnostics.py) accepts a JSON request on
standard input. It includes the main document and any unsaved editor buffers, runs import-aware
analysis, and returns source locations as JSON diagnostics. The compiler index is tolerant of
incomplete function bodies and declarations so completion and parameter hints remain available
while a document is being edited.

Editor results are assistance, not a substitute for the cartridge build. In particular, final
layout, ca65/ld65 assembly errors, stack checks, and bank placement are only established by the
[build command](CODE_GENERATION.md).

