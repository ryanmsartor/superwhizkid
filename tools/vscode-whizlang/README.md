# WhizLang syntax highlighting for VS Code

This local extension highlights WhizLang source and common 6502 instructions in `asm(...)` blocks.
Install or refresh it by copying this directory to the editor's extensions directory as
`superwhizkid.whizlang-0.1.0`, then run **Developer: Reload Window** in VS Code.

The `.wl` extension is also used by other languages. If VS Code selects a different language,
use **Change Language Mode** and choose **WhizLang**, or add a workspace file association for
`*.wl` to `whizlang`.

Keep the grammar's keywords aligned with `src/whizlang/lexer.py`. The grammar provides coloring;
syntax validation and context-sensitive checks belong to the compiler.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
