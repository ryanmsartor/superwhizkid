# WhizLang RAM allocation and interrupt convention

WhizLang targets 1 KiB of physical work RAM at `$0000–$03FF`, mirrored through `$1FFF`.
The following are allocation candidates supported by the BIOS access audit below. They assume
intentional use of caller-supplied pointers and the interrupt convention described here. The
allocator must initialize its data after BIOS boot reaches cartridge entry.

| Physical range | Bytes | Initial basis |
| --- | ---: | --- |
| `$0004–$0005` | 2 | Outside the documented fixed service workspace. |
| `$0016–$0017` | 2 | Outside the documented fixed service workspace. |
| `$0020` | 1 | Immediately before the `$F027` record table. |
| `$0024–$0025`, `$002C–$002D`, …, `$009C–$009D` | 32 | Sixteen two-byte `+3/+4` ranges opaque to `$F027`. |
| `$00A9–$00FF` | 87 | Above the documented formatter buffer and `$00A8` scratch. |
| `$0200–$02FF` | 256 | Outside the stack and documented fixed service workspace. |
| `$03C8–$03FF` | 56 | Above the documented `$F027` scratch area. |

Reserve `$0100–$01FF` for the stack and `$0300–$03C7` for `$F027`. Reserve BIOS inputs,
state, tables, and scratch in low RAM except for the listed noncontiguous `+3/+4` ranges. `$F027`
reads and copies those bytes but does not interpret them in the measured BIOS contract. A future
WhizLang compositor-record API must coordinate use of them. Larger values must not span the
reserved byte between pairs; the allocator treats each pair as an independent range. Consult the
[runtime API](../../bios/BIOS_RUNTIME_API_ANALYSIS.md) for individual services. These ranges are
not yet a complete access guarantee.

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

## Runtime access audit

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

## First allocator

Run the current allocator with:

```sh
python3 src/whizlang/allocator.py src/whizlang/lib/bios_calls.wl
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
same assembly block do not introduce unknown WhizLang calls. Immediate assembly expressions that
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
