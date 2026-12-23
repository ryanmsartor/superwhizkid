# WhizLang release bundle

WhizLang is a language and compiler for the Gamate. This bundle contains the compiler, standard
libraries, examples, reference documentation, and a VS Code extension.

`RELEASE_INFO.txt` identifies the shared WhizLang and Super Whiz Kid version, source commit, and
SHA-256 of the SWK BIOS produced by the same release. The BIOS is a separate release asset; the
compiler targets its documented API and does not embed the BIOS in cartridges.

## Requirements

- Python 3.10 or newer.
- The cc65 toolchain, including `ca65` and `ld65`, on your PATH to build cartridges.
- VS Code is optional and is only needed for the editor extension.

For example, on Debian or Ubuntu, install the prerequisites with:

```sh
sudo apt install python3 cc65
```

## Build an example

From the extracted bundle directory:

```sh
mkdir -p build
python3 src/whizlang/build.py src/whizlang/examples/hello.wl -o build/hello.gam
```

Use the same command with your own `.wl` file and output path. Imports without a relative path
search the bundled `src/whizlang/lib` directory first. See [the language guide](docs/whizlang/WHIZLANG.md)
and [standard-library reference](docs/whizlang/reference/STANDARD_LIBRARY.md) for syntax and
library details. Release-to-release API changes are under `changelog/`.

## Install the VS Code extension

From the extracted bundle directory, run:

```sh
python3 install-vscode.py
```

On Windows, use `py -3 install-vscode.py` if `python3` is unavailable. The installer copies the
extension and matching compiler into the VS Code extensions directory. Then run **Developer:
Reload Window** in VS Code. The installed extension supplies highlighting, diagnostics,
completion, parameter hints, visual-graphics diagnostics, and an interactive graphics drawer
without requiring your project to live in this bundle.

If VS Code uses a different extensions directory, pass `--extensions-dir PATH`. If the `python3`
command is unavailable in VS Code, set `whizlang.pythonPath` to your Python executable. Opening a
superwhizkid source checkout uses that workspace's compiler; `whizlang.compilerRoot` can override
compiler selection explicitly.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
