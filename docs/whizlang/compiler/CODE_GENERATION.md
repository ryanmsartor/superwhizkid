# WhizLang 6502 code generation

For measured `bcd24` arithmetic costs, see [BCD24 arithmetic measurements](BCD24_PERFORMANCE.md).
For banked cartridge boot coverage, see [banked ROM validation](BANKED_ROM_VALIDATION.md).

Build a 32 KiB cartridge using the static runtime, linker layout, and a WhizLang font library. This requires
`ca65` and `ld65` from cc65:

```sh
python3 src/whizlang/build.py src/whizlang/examples/hello.wl -o hello.bin
```

The build links the generated module, patches the BIOS checksum after linking, and replaces the
output only after successful compilation and validation. By default, it optimizes generated
assembly. Pass `--no-assembly-optimization` to build without this pass:

```sh
python3 src/whizlang/build.py src/whizlang/examples/hello.wl -o hello.bin --no-assembly-optimization
```

For ROM placement analysis, `--rom-inventory` reports the byte size and CODE-relative offset
of each generated function remaining after optimization. Inlined functions are included in their
callers. The report marks functions reachable from IRQ or NMI through direct symbolic transfers.
Named internal labels resolve to their containing generated code region. Computed addresses and
numeric transfers are not resolved, so an unmarked function can still be reachable from an interrupt.
The report also lists named generated ROM data references and unresolved control transfers by code
region. This is lexical analysis: numeric addresses, aliases, runtime pointers, and inline assembly
can hide dependencies, and external BIOS calls appear as unresolved transfers. The report measures
spans from the assembler listing; it does not establish that a function can safely move between banks.
For banked builds, these offsets describe the initial flat assembly, and a second list reports
the final bank and CPU address of each moved section. A section can contain multiple functions
and their shared data.

When a flat cartridge overflows, the builder can move generated functions into selectable ROM banks
and route calls through fixed-bank stubs. Interrupt-reachable functions stay in the fixed bank. A
constant scalar array used only through proven in-range indexes in eligible functions may move
alongside its users when they fit in one bank; this includes literal indexes, named unsigned constants,
and certain unsigned modulo expressions when
decimal mode is not used. When all eligible arrays cannot fit with their users, the builder can move
a largest fitting subset and leave the rest fixed. Other data stays fixed. The builder accepts register, literal-immediate, and certain direct
numeric-memory, scalar-constant, and allocated-variable inline assembly operations, including indexed
operands whose possible addresses are safe. Straight-line register operations can narrow the index
range. Stack accesses, raw cartridge-ROM accesses, indirect
memory operands, and inline control transfers outside the same assembly block are rejected, except
calls to `$F000`, `$F003`, `$F006`, `$F009`, `$F00C`, `$F00F`, `$F024`, `$F02A`, `$F02D`, `$F030`, and `$F033`.
Their measured mapper behavior is recorded in the [BIOS development log](../../bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md).
Simple `$F012` wrappers can also be used when every caller passes the address of a nonempty
constant string or the fixed `$0A1` descriptor produced immediately beforehand by a simple
`$F033` formatter wrapper. A limited forwarding function can also pass a nonempty literal or
constant string through a `str` parameter. Arbitrary RAM descriptors remain guarded. A simple
`$F015` wrapper can use fixed tile or sprite planes when the compiler proves both source ranges fit
their graphics objects.
The standard bitmap plane calculation is also supported for constant bitmaps with valid dimensions.
Simple `$F01B` wrappers can read constant byte arrays when every input stream is proven to terminate
within its array. These streams remain in fixed ROM.
The compositor is admitted for a narrow fixed-ROM case. `rom_compositor.py` recognizes the standard
record helpers, requires constant tile or sprite plane bases, proves every enabled object selector,
and expands large-object selectors. A proved `$F01B` background stream supplies the fixed map
selectors. The complete selector set must fit both emitted graphics planes, which remain in fixed
ROM. Mutable or RAM-backed plane bases, runtime-selected object assets, and unclassified compositor
state writes remain guarded.
Other pointer-based BIOS calls remain guarded.
Oversized functions can be split at points where control-flow analysis proves that branches remain
within their sections and temporary stack use is balanced. Functions without such points remain fixed.
The placement search selects the smallest supported
image for the eligible function and data groups; a different split or moving other data may fit
in a smaller image. Unsupported programs produce a build error. Builds that fit in 32 KiB retain
the flat layout.

Banked builds reject call paths that exceed the 256-byte CPU stack under a conservative 32-byte
BIOS-service budget. Validation also includes each callback's generated peak, the CPU interrupt
frame, the callback return address, and an NMI interrupting an IRQ. This policy rejects overlapping
BIOS, callback, and nested-interrupt paths before they wrap the hardware stack, but it is not a
cycle-accurate bound on unrecognized firmware or interrupt re-entry.

The runtime supplies the header and entry
stubs, initializes `$0015` and scroll, clears both VRAM planes with `$F00C`, calls `wl_entry`, and
then idles. Generated IRQ and NMI callbacks dispatch to declared handlers, or return immediately when absent. Unless the source
declares positioned glyphs, the builder loads `src/whizlang/lib/default_font.wl`: project-authored
5×6 menu glyphs in eight-row cells, with lowercase currently using uppercase shapes. Positioned
glyphs use slots in `$6029–$6250`, where `$F012` reads cartridge glyphs. The implicit default
font fills and reserves this entire range. For a custom font, gaps before its final glyph are zeroed
and runtime code starts immediately after that glyph. Unused later slots can therefore contain
code rather than blank glyphs; only use selectors with defined glyphs. Pass
`--reserve-full-font-space` to reserve the complete range and zero any unused trailing slots.
`codegen.py` accepts the same option, and the Python `build` and `generate` APIs accept
`reserve_full_font_space=True`. The resulting cartridge contains no commercial font or firmware data.

The generator can also produce a ca65 assembly module on its own:

```sh
python3 src/whizlang/codegen.py src/whizlang/examples/hello.wl -o hello.s
ca65 hello.s -o hello.o
```

`codegen.py` also optimizes by default and accepts `--no-assembly-optimization`; the Python
`generate` and `build` APIs accept `optimize_assembly_output=False` for the same behavior.
The optimizer moves an eligible function body to its sole generated call site, eliminating the
`JSR` and `RTS` while retaining argument evaluation and return behavior. This first pass leaves
interrupt handlers, functions with multiple call sites, functions with inline assembly labels,
and functions with named inline assembly labels or other code references out of line. Inline assembly
with only anonymous `:` labels can be moved when the branch is local and the block cannot inspect
the stack. Inline assembly without labels can be moved
when the assembly classifier proves it cannot inspect or transfer through the stack. Calls and
assembly elsewhere that might observe the stack disable this pass. Call-site counting is static:
a single call inside a loop is eligible. Parameter and temporary RAM allocation is unchanged.
Small label-free generated bodies with repeated call sites can also be copied to all call sites
when their body is at most three ordinary instructions and contains no branch or call.
The current assembly pass removes adjacent generated `pha`/`pla` pairs when their N and Z flag
effects are redundant or overwritten before use in straight-line code. It also removes the second
instruction of adjacent `tax`/`txa`, `txa`/`tax`, `tay`/`tya`, and `tya`/`tay` pairs, preserving
register values and N/Z flags. A narrow inline-assembly rule removes a repeated immediate load
after one or more `STA`, `STX`, or `STY` instructions in the same block. Stores remain, and all
three store instructions preserve the registers and N/Z flags, so the repeated load has no
further effect. The scan stops at every other instruction and never crosses a block boundary.
It expands overlong generated branches by adding an inverse branch and jump while preserving
inline-assembly opacity marks, and replaces conservative work-RAM 16-bit stack staging with
direct loads and stores when source and destination addresses are distinct.
Labels, branches, calls, unknown instructions, and inline assembly stop the generated-code scans.
A block that might inspect the stack or cannot be classified safely disables the assembly pass.
These passes change instruction timing, so disable them for code that depends on exact timing.
They assume the normal WhizLang interrupt convention and do not analyze external interrupt
handlers.

The optimized generator branches directly from comparisons used as `if` and `while` conditions,
without first constructing a Boolean through the general expression path. It preserves the
accumulator and status flags at the start of the chosen branch. The assembly pass also removes
generated jumps to the immediately following generated label. Both are disabled by
`--no-assembly-optimization`.

When a run of multiple arguments consists entirely of literal bytes or fixed ROM addresses, the
assembly pass can write them to parameter slots without staging them on the stack. It preserves
the original parameter-store order and final register and flag state. Other argument expressions
retain their normal evaluation and staging behavior.

For a glyph, tile, or sprite copy from a named value at a known RAM or ROM address, the optimized
generator reads directly from that address in the copy loop. This costs one extra ROM byte per
loop and saves one CPU cycle per copied byte. Copies through parameters and other dynamically
determined addresses retain the indirect loop. The option also disables this specialization.


Explicit primitive conversions use `value[type]` and generate any required normalization,
scaling, saturation, or sign extension. Constants can also use conversions in constant expressions.

Integer arithmetic with literal or named constant operands uses shorter code for multiplication by
zero, powers of two, three, five, and ten; unsigned division and remainder by zero, powers of two,
three, five, and ten; and signed division by positive powers of two. Fixed-point multiplication and
division by zero or one, and remainder by zero, also use shorter paths. This applies to compound
assignments as well. Literal right operands on these expression paths need no stack staging; other
operand expressions are still evaluated in their original order.
Named `bcd24` variables updated by literal `+=` or `-=` 1, 10, 100, 1,000, 10,000, or 100,000
use a direct decimal adjustment instead of staging a general three-byte expression. The generated
path handles both six-digit values and values with the `$FF` four-digit suffix, including
wraparound. Deltas of 10,000 or 100,000 leave four-digit suffix values unchanged. This
specialization is disabled by `--no-assembly-optimization`.
Integer comparisons with a literal or named scalar constant on the right use immediate comparisons
when the operands are not mixed signed and unsigned. Both 8-bit and 16-bit paths retain the
existing signed ordering and evaluation rules. Fixed-point and mixed-signedness comparisons use
the general path. This specialization is disabled by `--no-assembly-optimization`.

The module exports `wl_entry` in the `CODE` segment. A host program linking it independently must
provide the cartridge runtime and an F012-compatible font. Its initial code clears decimal mode,
initializes top-level variables, runs
ordinary top-level statements, and returns with `RTS`.

String literals are emitted in ROM as a one-byte length followed by F012 selector bytes. The
descriptor for a single character is initialized in allocated RAM. Function parameters and
temporaries use static slots that the allocator can share between functions that cannot be active
together. String, array, tile, glyph, sprite, and bitmap parameters receive pointers to the
caller's data unless selector-bank analysis proves that only a one-byte selector is needed.
Passing by reference normally uses a two-byte parameter slot. Whole-image assignment through a
graphics parameter may need a temporary snapshot of the image's 8, 16, or 64 bytes. See the [allocation and interrupt
convention](MEMORY_ALLOCATION.md) for address-taking and inline-assembly restrictions.
Arguments are evaluated and temporarily pushed before being copied into those slots. The generator
reserves an additional two-byte zero-page scratch area and uses the CPU stack for expression and
argument evaluation. Scalar functions return an 8-bit result in A, or a 16-bit result with the low
byte in A and the high byte in X. A tile, glyph, or sprite return uses A and X for the source address;
the caller immediately copies the value into a private eight- or 16-byte RAM buffer for each used
graphic call site. Ignored results do not require a buffer. Programs with arithmetic expressions or compound assignments also reserve 13 bytes of arithmetic scratch; programs with indexing reserve two additional bytes. Each range loop reserves two bytes and each
collection loop four bytes of private loop state in addition to its element-sized iterator. Callers must provision stack depth and follow the documented interrupt
convention; the scratch allocation is internal to the generator and is not shown by the standalone
allocator command.

The generated-code path supports the language constructs in the
[language guide](../WHIZLANG.md), including scalar and `bcd24` arithmetic, bitwise operations,
typed literals, bracket accessors, compound types, overloads, loops, interrupts, and graphics
banking. The [type reference](../reference/TYPES.md) is the authority for type-specific storage and
access behavior.

Inline assembly is emitted in ca65 syntax; in operands, names of
visible WhizLang variables are replaced with their allocated RAM addresses. Numeric and character
constants are substituted as values: `#` in the assembly operand selects immediate addressing,
while omitting it uses the value as an address or other assembler operand. For a named 16-bit
variable, `value[lo]` and `value[hi]` in assembly operands refer to the addresses of its low and
high bytes. For a named `bcd24`, `[lo]`, `[mid]`, and `[hi]` address offsets 0, 1, and 2.
For a constant, the accessors substitute the corresponding byte value; assembly `#`
still selects immediate addressing. Literal and integer
arithmetic constant expressions are supported, with the result represented at the declared width.
Address-taken scalar constants, constant graphics, and referenced constant arrays are emitted
once in ROM, with
16-bit values in little-endian order; value-only scalar constants are inlined. Positioned glyphs are emitted at their F012 slots even when
their names are not otherwise referenced. Constant arrays use
the same one-byte element-count prefix as mutable arrays and require constant element expressions.
Scalar reads through literal, named-constant, or constant-arithmetic indexes can be inlined as
immediate values and omit the array storage entirely. Address-taking, dynamic indexes,
whole-array copies, collection iteration, and collection parameters retain the referenced
array layout. Named collection initialization allocates the source capacity and copies its live length and elements. Constant collection aliases require constant sources. Whole-collection assignment copies the live length and elements when the compiler can prove the source capacity fits the named destination. Collection parameters have unknown capacity and cannot be used for ordinary whole-collection copies; explicit conversions use the bound described below. A copy uses one byte of compiler scratch; array and string length access is read-only.
String and 8-bit array conversions copy their length and elements; Boolean elements are normalized.
Named destinations receive the conversion directly. Other uses reserve a separate temporary. A
source parameter uses the largest array declaration or string literal in the complete source as its
capacity bound; opaque assembly that could introduce or replace a collection pointer restores the
255-element bound. Raw memory modifications must keep a collection's length within its actual capacity.
Constant conversions are emitted in ROM.
Graphics elements are stored inline where their type permits; indexed `tile` and `glyph`
addresses may be passed to graphic
parameters. Assignment to an indexed graphic uses a 16-byte compiler scratch area to preserve the
source while copying, and each index expression is evaluated once. Inline assembly is not
validated or analyzed for register use, recursion, stack balance, or interrupt safety.

Bitmap values carry their width and height before the two column-major planes. Bitmap parameters
are addresses; copies check dimensions before transferring the plane bytes and reserve four
additional zero-page scratch bytes. Known dimension mismatches are compile errors; runtime
mismatches leave the destination unchanged. See [bitmap](../reference/TYPES.md#bitmap-type) for literals,
indexing, and limits.

### Writable selector-bank design

One named mutable tile or one or more named mutable sprites can form a writable selector bank.
The tile retains its normal layout. Sprites use selector order; initialization and whole-image
assignment reorder their quadrant bytes. Each sprite occupies four consecutive selector slots.
For multiple sprites, the allocator reserves two separate contiguous plane spans, each with
32 bytes per sprite. The spans can reside in different RAM ranges. They are game state rather
than reusable compiler workspace, so interrupt wrappers do not restore them over intentional
handler changes. Allocation fails if both spans cannot fit in the available RAM.

The compiler rejects a mutable sprite that requires both normal and selector-bank layouts,
including through wrappers. It also rejects opaque or potentially aliased inline assembly with
writable sprite banks. A writable tile cannot be combined with other banked graphics; writable
sprite banks cannot currently include banked constants, mutable tiles, mutable array elements,
or returned images. A mixed ROM/RAM bank would require copying the constants into the same RAM
planes because `$F027` uses a shared pair of plane bases.

Banked mutable images can pass through graphics parameters. A whole-sprite write through a
banked parameter snapshots 64 source bytes on the stack and stores them in selector order. A
returned tile or sprite can be the sole bank asset when passed directly to a banked parameter;
its return temporary holds the bank, and returned sprites are rearranged in place. Taking a
temporary image's plane base makes its RAM slot exclusive because the address can escape its
function. See [selector graphics bank](../reference/TYPES.md#selector-graphics-bank) for the
supported behavior.

Bank-only graphics parameters can pass just the selector without allocating the usual two-byte
image pointer. The layout analysis follows calls, copies, returns, and address-taking; if the
normal image layout is required, the pointer is retained. Inline assembly is permitted when its
memory operands and control flow pass conservative checks; indirect or potentially aliased RAM
access, stack manipulation, and unsupported calls retain the pointer. This can avoid emitting an
otherwise unused normal-format constant as well as save two RAM bytes per affected parameter.

Synthetic integration tests assemble the replacement BIOS and WhizLang output, configure one
large and one small `$F027` object, and check both VRAM planes against their intended pixel
patterns. A separate case writes a 2×2 selector map in VRAM and checks the resulting two-plane
background redraw. Both cases exercise optimized and unoptimized assembly. They do not establish
behavior with commercial firmware or physical hardware.
The writable-sprite tests also render two and three independently assigned sprites from shared
planes. A two-sprite assignment case injects an IRQ or NMI while the 64-byte source snapshot
is on the stack, using a purpose-written register-preserving handler and temporary in-memory
vectors. Both optimized and unoptimized output still render the expected pixels. This does not
cover every handler, nesting pattern, or stack-depth scenario.

Before allocation and generation, the compiler removes functions unreachable from top-level code
and declarations with no remaining references, including unused parameters. It keeps calls and
other side effects in unused variable initializers, in their original order, and still evaluates
arguments passed to unused parameters. Type analysis still checks the complete source before
this pass. Named references in inline assembly keep their declarations; unrecognized control flow,
macros, and potentially arbitrary RAM access cause conservative retention of affected code and data.
Literal conditions and branches are not generally folded by this pass.

This is not a complete compiler. Unsupported constructs raise a code-generation error; in
particular, adding bit names after declaration, and signed/fixed-point mixed comparisons are not implemented.
The analyzer rejects provably out-of-bounds collection indexes, including negative literals,
simple constant expressions, and indexes beyond a known array, string, or bitmap capacity. An
array or string index of 255 or greater is always invalid because its length is at most 255.
The check follows named collection initializers and runs before unused code is removed. For mutable
collections, capacity can exceed the current length after a shorter whole-value assignment; the
check does not prove an index is within that current length. Dynamic indexes and indexes through
collection parameters have no runtime bounds check; callers must keep them within the live length
and allocated capacity. Inline assembly and raw addresses bypass these checks. The analyzer rejects known writes through parameters that receive a ROM string literal or constant,
but cannot inspect assembly or track writes through numeric pointers.
A synthetic CPU integration test assembles the module and checks the `$F012` pointer and registers
against a purpose-written BIOS stub. A local 120-frame boot of the generated `hello.wl` cartridge
under both authentic BIOSes and the replacement BIOS reached cartridge entry and produced the
expected five glyphs in VRAM.
This is emulator validation; the result has not been checked on physical hardware.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
