# WhizLang syntax highlighting for VS Code

This local extension highlights WhizLang source and common 6502 instructions in `asm(...)` blocks.
It also runs the WhizLang parser and type checker and reports errors and warnings in the editor.
Install or refresh it by copying this directory to the editor's extensions directory as
`superwhizkid.whizlang-0.1.0`, then run **Developer: Reload Window** in VS Code.

The `.wl` extension is also used by other languages. If VS Code selects a different language,
use **Change Language Mode** and choose **WhizLang**, or add a workspace file association for
`*.wl` to `whizlang`.

For diagnostics, open the superwhizkid repository as a workspace and ensure `python3` is available.
If the compiler is elsewhere, set `whizlang.compilerRoot` to the repository directory; set
`whizlang.pythonPath` to use a different Python executable. Relative compiler paths are resolved
against the active workspace folder.

The active file is checked after a short pause while editing. Open WhizLang buffers, including
imports, are analyzed with their unsaved contents; other imports are read from disk. Diagnostics
are assigned to their source files. The compiler currently stops at the first error; warnings are
reported when analysis succeeds. This initial check covers parsing, name resolution, and type
analysis, not code generation, assembly, or linking. Only saved-path files are supported.

Keep the grammar's keywords aligned with `src/whizlang/lexer.py`.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
