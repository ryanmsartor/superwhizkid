# WhizLang 6502 code generation

The initial generator produces a ca65 assembly module:

```sh
python3 src/whizlang/codegen.py src/whizlang/examples/hello.wl -o hello.s
ca65 hello.s -o hello.o
```

The output exports `wl_entry` in the `CODE` segment. A host program must link it into accessible
cartridge ROM, initialize the machine and `$0015` LCD control as required by the BIOS, call
`wl_entry` with `JSR`, and provide the cartridge header, entry points, interrupt handling, and an
F012-compatible font at the required cartridge addresses. The output is a module, not a complete
bootable cartridge. Its initial code clears decimal mode, initializes top-level variables, runs
ordinary top-level statements, and returns with `RTS`.

The first supported path imports `bios_calls.wl` and calls `display_text` with a literal `str` or
`c8` and byte coordinates. String literals are emitted in ROM as a one-byte length followed by
F012 selector bytes. The descriptor for a single character is initialized in allocated RAM.
Function parameters use the allocator's static slots; string and array parameters receive pointers.
Arguments are evaluated and temporarily pushed before being copied into those slots. The generator
reserves an additional two-byte zero-page scratch area and uses the CPU stack for expression and
argument evaluation. Callers must provision stack depth and follow the documented interrupt
convention; the scratch allocation is internal to the generator and is not shown by the standalone
allocator command.

Other supported constructs are limited to those needed by this path: byte variables, byte-array
literal initialization and constant-index writes, literal integer and character values, selected
byte arithmetic and unsigned comparisons, conditionals, functions, returns, `low_byte` and
`high_byte`, and inline assembly. Inline assembly is emitted in ca65 syntax; in operands, names of
visible WhizLang variables are replaced with their allocated RAM addresses. Inline assembly is not
validated or analyzed for register use, recursion, stack balance, or interrupt safety.

This is not a complete compiler. Unsupported constructs raise a code-generation error; in
particular, loops, general indexing, compound assignment, 16-bit arithmetic, non-void 16-bit
returns, ROM placement for named constants, and initialized mutable strings are not implemented.
The generator has not yet implemented a cartridge image, font, or executable bootstrap. A synthetic
CPU integration test assembles the module and checks the `$F012` pointer and registers against a
purpose-written BIOS stub; it does not validate visual output on authentic firmware or hardware.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
