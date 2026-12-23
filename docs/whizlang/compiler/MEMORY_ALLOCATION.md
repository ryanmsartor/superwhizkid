# WhizLang RAM allocation and interrupt convention

WhizLang targets 1 KiB of physical work RAM at `$0000–$03FF`, mirrored through `$1FFF`.
The allocator initializes data after BIOS boot reaches cartridge entry. It permanently reserves
the BIOS interrupt and persistent state at `$000A–$0015`, the stack at `$0100–$01FF`, and
service-specific RAM only when the reachable program calls that service. Remaining low RAM and
non-stack general RAM are allocation candidates, subject to the access contracts and interrupt
convention below.

The candidate search therefore begins at `$0000`, can use `$016–$00FF` and general RAM at
`$0200–$03FF`, and removes the following service-specific unions before placement:

| Service | Reserved when called |
| --- | --- |
| `$F000` | `$0015` |
| `$F003`, `$F006`, `$F009` | `$000B` |
| `$F00C` | `$0015`, `$001E` |
| `$F00F` | `$0015`, `$0018–$001D`, `$00A8` |
| `$F012` | `$0000–$0001`, `$0015`, `$0018–$001B` |
| `$F015` | `$0000–$0003`, `$0015`, `$0018–$001F` |
| `$F018` | `$0000–$0003`, `$0006–$0009`, `$0018–$001B` |
| `$F01B` | `$0000–$0001`, `$0015`, `$0018–$001A` |
| `$F01E` | `$0000–$0003`, `$0006–$0009`, `$0015`, `$0018–$001B` |
| `$F021` | `$0000–$0001`, `$0015` |
| `$F024` | Record `+2` and `+7` fields at `$0023/$0028` through `$009B/$00A0` |
| `$F027` | `$0006–$0009`, `$0015`, interpreted compositor fields in `$0021–$00A0`, `$0300–$03C7` |
| `$F02A` | `$0018–$001D`, `$00A8` |
| `$F02D` | `$0015`, `$0018–$001D`, `$00A8` |
| `$F030` | `$0012–$0014` |
| `$F033` | `$00A1–$00A7` |

F027's opaque `+3/+4` record bytes remain allocatable; larger values cannot span the reserved
record field between each pair. Opaque inline assembly that could reach an unspecified BIOS call
conservatively reserves the full service union. Consult the
[runtime API](../../bios/BIOS_RUNTIME_API_ANALYSIS.md) for individual services. This remains an
audited calling policy, not a complete proof for arbitrary caller-supplied pointers or callbacks.

## Interrupt convention

WhizLang-generated cartridge IRQ and NMI callbacks must preserve A, X, Y, and the processor status,
restore the stack pointer, and return to the BIOS callback wrapper with `RTS`. They must preserve
all interrupted program and BIOS workspace, except for explicitly coordinated communication with
foreground code. Callbacks must not call BIOS services or enable nested interrupts in this initial
convention. Save the incoming status before changing flags, clear decimal mode before executing
WhizLang code, then restore status and registers before `RTS`. A link NMI is not masked by the CPU
interrupt-disable flag, so deployments that enable link reception must also account for a second NMI
or prevent re-entry at the source; disabling IRQs alone does not guarantee this. The compiler must
provision stack space for the deepest foreground call chain, BIOS
service, interrupt wrapper, and callback; reserving the stack page does not prevent overflow.

Each generated wrapper saves the reusable compiler workspace, parameter slots, iterators, and
temporary slots that its handler or reachable functions can write, then restores them. Normal
variables remain shared. The analysis includes writes to mirrored RAM addresses. When it cannot
determine a write target, such as an indirect or indexed RAM write, or cannot analyze a call or
assembly instruction, it conservatively saves all reusable workspace for that handler. IRQ and
NMI are analyzed separately, including helpers they share with foreground code or each other.

The compiler rejects a handler snapshot larger than 240 bytes. This is an individual snapshot
limit, not a guarantee of adequate stack space: registers, return addresses, foreground and BIOS
calls, and an NMI interrupting an IRQ all need additional stack space.

This convention addresses the observed `$F033` NMI hazard: an NMI callback that leaves Y changed
can redirect a formatter access outside its normal output buffer. It is an implementation policy,
not a proof that all service and interrupt combinations are safe. Callback entry is via the BIOS
wrapper at `$6023` (NMI) or `$6026` (IRQ); callback enable is controlled by `$000C`.

## Runtime access evidence

Across the complete local collection, both authentic BIOS revisions completed 2,000 post-entry
controller-cycle frames for each of 62 cartridges. All 18 BIOS service slots were reached. The
BIOS executed no writes to the candidate ranges. `$F012` did read some candidate-range bytes during
calls using game-supplied descriptors; those reads are permitted uses of allocated game data.

This evidence supports the candidates for a conservative initial allocator, subject to the stated
pointer and callback rules. It does not prove safety for every possible future program. The sweep
had no link NMIs, does not cover every service input or BIOS path, and does not establish an
unlimited stack depth. An NMI callback that fails to preserve Y can cause `$F033` to write beyond
its normal buffer; the convention above avoids that observed register-clobber case. The full
access union and the limits of service attribution are recorded in the
[BIOS RAM access audit](../../bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bios-runtime-physical-ram-access-audit-for-whizlang).

## Inspecting allocations

Run the current allocator with:

```sh
python3 src/whizlang/allocator.py src/whizlang/lib/graphics.wl
```

The command runs parsing, name resolution, and type analysis, then prints a JSON allocation map.
Addresses in the command's JSON map are physical RAM offsets in the `address` field, written as
`$`-prefixed, four-digit hexadecimal strings. The Python allocator API returns integer addresses
for arithmetic. The map identifies each allocation
by its resolved symbol. Named bitfield entries have a `field_index` corresponding to bit positions from least to most
significant. The map covers RAM; constants stored in ROM are omitted. For a multi-sprite writable selector
bank, two `graphics_bank` entries reserve the plane spans. Each `graphics_asset` entry is an
overlapping description of a sprite within those spans, with its selector and both plane addresses;
its 64-byte size is the total across the two planes, not a contiguous allocation. The JSON map
formats `plane_one_address` as hexadecimal as well.

After removing unreachable functions and unreferenced declarations, the allocator places `zp`
declarations first, then reserves any multi-sprite writable bank, then uses remaining zero page
for other variables when they fit, followed by general RAM. Each bank plane must fit within one
candidate range, but the two planes need not be adjacent.
Each object must fit contiguously within one candidate range. It sizes primitive values and tiles
directly, arrays from their initializer plus one length byte, and strings from their literal length plus the prefix. It reports a source location when a
size cannot be determined or a suitable contiguous block is unavailable. Top-level temporaries
receive separate storage. Function-local temporary slots may be shared according to the call graph,
as described below; their names do not determine allocation. Range and literal-list iterators
receive one byte each; collection iterators occupy the element size.

Referenced scalar parameters use static slots, while referenced `str`, `arr`, `tile`,
and `glyph` parameters use two-byte address slots. Unused parameters require no slots, though their arguments
are still evaluated. Parameter and temporary slots belonging to different functions may overlap
when the resolved call graph shows neither function can run while the other is active. Slots of
the same function and of caller/callee pairs, including indirect calls, never overlap. The map
identifies the function by symbol and includes `shared_with` when bytes overlap a previously
allocated reusable slot. Slots whose addresses are taken remain exclusive for the program's lifetime.
A temporary collection or graphic passed by reference also remains exclusive because its address
may escape through the callee.

Inline assembly is opaque to WhizLang call analysis. An unrecognized assembly control transfer,
macro, or directive in a function makes that function conservatively conflict with every function;
its callers also conflict with every function. Such a construct at top level disables parameter
sharing for parameters and temporaries. Direct calls to the documented BIOS service entries and branches or jumps to labels in the
same assembly block do not introduce unknown WhizLang calls. The allocator scans direct BIOS
calls after unreachable-function and declaration pruning, so only service workspace reachable
from an entry point is reserved. Numeric RAM operands in inline assembly are also reserved;
zero-page indirect operands reserve both pointer bytes. Immediate assembly expressions that
reference a parameter or temporary make its slot exclusive. Assembly must not access unrelated compiler-allocated
slots by hard-coded address, must balance the stack, and must not alter control flow in ways hidden
from this analysis. The interrupt convention above continues to prohibit uncoordinated
reentry and requires callbacks to preserve interrupted workspace.

The compiler preserves side effects from removed initializers and retains declarations conservatively
when inline assembly may reference them. See [code generation](CODE_GENERATION.md) for the
reachability pass. The compiler generates argument passing and initializes storage. Its additional scratch and loop
allocations are not included in this standalone allocator map. The allocator determines string and array capacity from a literal initializer or a chain of
named initializers with known capacity. It rejects collection parameters as capacity sources and
cannot size arrays of variable-sized elements or collections without a size-defining initializer.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
