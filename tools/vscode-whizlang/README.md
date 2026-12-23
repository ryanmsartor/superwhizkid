# WhizLang for VS Code

This local extension highlights WhizLang source and common 6502 instructions in `asm(...)` blocks.
It also reports compiler errors and warnings, suggests language and project symbols, and shows
function parameter hints. It includes graphics-focused drawing and inspection tools.
Visual rows in tile, sprite, bitmap and glyph definitions are shaded by pixel value. Packed-byte
representations retain ordinary numeric highlighting. Recognizable visual rows with an invalid pixel
are marked in bright red; compiler diagnostics report its row, column, and source location.
From the repository root, run `python3 tools/install-whizlang-vscode.py` to install or refresh the
extension with its matching compiler, then run **Developer: Reload Window** in VS Code. A release
bundle provides the same installer as `install-vscode.py` at its root. Pass `--extensions-dir PATH`
if your editor uses a different extensions directory.

The `.wl` extension is also used by other languages. If VS Code selects a different language,
use **Change Language Mode** and choose **WhizLang**, or add a workspace file association for
`*.wl` to `whizlang`.

For diagnostics and completion, ensure `python3` is available. The extension uses the active
workspace's compiler when present, otherwise its bundled compiler. Set `whizlang.compilerRoot`
to a repository or release bundle directory to override that choice, and set `whizlang.pythonPath`
to use a different Python executable. Relative compiler paths use the active workspace folder.

The active file is checked after a short pause while editing. Open WhizLang buffers, including
imports, are analyzed with their unsaved contents; other imports are read from disk. Diagnostics
are assigned to their source files. The compiler currently stops at the first error; warnings are
reported when analysis succeeds. This check covers parsing, name resolution, and type analysis, not code generation, assembly,
linking, ROM layout, or bank placement. Only saved-path files are supported.

After entering the dimensions of an empty bitmap, choose **Create bitmap canvas** from completion
to insert the matching rows of dots. When bitmap dimensions change, choose **Resize bitmap canvas**
or use **Quick Fix** while the cursor is in the bitmap to preserve the top-left pixels and fill new
space with dots. The suggestion identifies when shrinking
would remove drawn pixels. For widths that are not multiples of eight, Quick Fix offers nearby valid
widths and indicates any pixel loss. Resize completion supports visual rows without comments; packed data is
left alone. Completion also includes keywords, types, accessors, visible
local names, and imported declarations.
Parameter hints show available function overloads and track the current argument. Both use a
tolerant token index so they can work while a call or declaration is incomplete. The index does
not perform overload type selection; hints show all matching overloads. Missing or invalid imports
can limit suggestions, and diagnostics remain the authority on whether the program compiles.

Use **WL Grid** in the status bar, or **WhizLang: Toggle Square Graphics Font** in the Command
Palette, to toggle a roughly square character grid for WhizLang files. It uses DejaVu Sans Mono or
Liberation Mono if installed and adjusts font size, line height and letter spacing. The toggle uses
workspace language settings when editing in a workspace, otherwise user language settings; toggling
off restores the previous settings unless they have since been changed manually.

To draw a visual tile, sprite, bitmap, or glyph, place the cursor in its declaration and run
**WhizLang: Draw Graphics**, or select **WL Draw** in the status bar. The button appears when
the cursor is inside a complete visual graphics declaration. In the drawing panel, scroll over the grid or use the palette to select
a value; left-click or drag to draw, and right-click or drag to erase with a dot. Each stroke edits
the source and can be undone. Choose **Select** and drag a rectangle, or Ctrl+drag with the pencil, then use **Copy** or Ctrl+C.
Choose **Paste** or Ctrl+V and click the destination; pixels beyond the grid edge are clipped.
The clipboard holds text rows, so selections can be pasted between drawing panels. When pasting
into a glyph, nonzero pixels become 1; glyph `#` pixels become 3 in other graphics. Glyphs use
only 0 and 1. Packed-byte graphics are not supported.

See the [editor tooling reference](../../docs/whizlang/compiler/EDITOR_TOOLING.md) for the
complete feature and configuration summary. Keep the grammar's keywords aligned with
`src/whizlang/lexer.py`.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
