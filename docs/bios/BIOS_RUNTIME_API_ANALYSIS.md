# Gamate BIOS runtime API analysis and specification

This document is the implementation-facing specification for the resident BIOS interface used after
cartridge entry at `$6020`. It defines callable service slots, interrupt callbacks, inputs, outputs,
side effects, timing formulas, and known interference behavior. Unless a section says otherwise,
contracts describe both recognized authentic BIOS revisions and use master clocks, where one CPU
cycle is two master clocks.

## Evidence and publication scope

The inventory records paths reached by controlled emulator runs, including an unattended
1,000-frame baseline. Later levels, alternate inputs, failure paths, and link sessions need
their own coverage. The tracer records crossings between cartridge and BIOS. BIOS-internal
calls are outside its view, and IRQ return destinations are separate from API entries.

Derived addresses and counts inform this specification. Raw reports and authentic images stay
local. The development log links each detailed contract to its tests and limits.

## BIOS documentation map

| Document | Canonical scope |
| --- | --- |
| This document | Post-`$6020` interrupt ABI and callable service contracts. |
| [`BIOS_BOOT_BEHAVIOR.md`](BIOS_BOOT_BEHAVIOR.md) | Reset, cartridge validation, failure paths, and transfer to `$6020`. |
| [`BIOS_DIFFERENCE_ANALYSIS.md`](BIOS_DIFFERENCE_ANALYSIS.md) | Structural and behavioral differences between the authentic revisions. |
| [`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md) | Low-RAM entry fields, derivation, perturbations, and cartridge consumers. |
| [`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md) | Complete `$6020` machine boundary, boot strategy, build instructions, and implementation status. |
| [`OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md) | Detailed service contracts, evidence, provenance, and development history. |

## Contract conventions

| Term | Meaning |
| --- | --- |
| Entry | CPU state immediately before the first instruction at the service slot executes. |
| Return | State after the service's `RTS` has returned to cartridge code. |
| Uninterrupted | No IRQ or NMI handler ran between service entry and return. |
| Preserved | Equal at entry and return; it does not imply the value was untouched internally. |
| Master clocks | The emulator's 4.433 MHz master-clock domain; divide by two for CPU cycles. |
| RAM address | Physical low-RAM offset. `$000-$3FF` mirrors through `$0000-$1FFF`. |
| VRAM address | The LCD controller's 13-bit byte address, with plane stated separately. |
| Zero loop count | Unless stated otherwise, an 8-bit decrement loop interprets zero as 256 iterations. |
| Status | Only listed flags are specified. Stored bit 5 remains set; the stored B bit is not a physical CPU signal. |

Timing formulas exclude interrupt-handler time. Time-dependent LCD, audio, IRQ, and UART state
continues to advance during every call even when a table says the service has no direct peripheral
effect. The authentic services do not generally mask interrupts; callers and replacement firmware
must therefore assume that shared registers, RAM, and hardware state can change at instruction
boundaries unless a linked detailed contract proves a narrower rule.

## Cartridge-facing interrupt ABI

| Event | BIOS work before callback | Enable condition | Cartridge callback | Final return |
| --- | --- | --- | --- | --- |
| Periodic IRQ | Increment big-endian counter `$00E-$011`; update the wait counter used by `$F003/$F006/$F009`. | RAM `$00C != 0` | `JSR $6026` | BIOS wrapper executes `RTI`. |
| Link-byte NMI | Read the completed UART byte into RAM `$00A`. | RAM `$00C != 0` | `JSR $6023` | BIOS wrapper executes `RTI`. |

Callback register behavior is observable ABI, not full context preservation:

| Path | A after callback | X after callback | Y after callback | P / PC / S |
| --- | --- | --- | --- | --- |
| IRQ callback enabled | Interrupted A restored | Callback X retained | Interrupted Y restored | Interrupted values restored in controlled probes. |
| NMI callback enabled | Interrupted A restored | Callback X retained | Callback Y retained | Interrupted values restored in controlled probes. |
| Callback disabled | Interrupted A restored | Interrupted X restored | Interrupted Y restored | Interrupted values restored in controlled probes. |

These rows cover normally returning callbacks. They do not specify callbacks that alter stacked
state, nest interrupts, or fail to return. `$00C` is boolean: zero suppresses dispatch and any
nonzero value enables it. Cartridges that do not use link reception can make `$6023` a no-op return.

## Service table quick reference

Every observed direct entry is one of these 18 three-byte slots. Each linked slot leads to its
authoritative detailed behavior, formulas, edge cases, and interruption notes in the development log.
For refined slots, primary outputs form the replacement contract. Secondary outputs record authentic
return behavior that the tested callers did not depend on. The linked evidence gives the scope of
each audit.

| Slot | Operation | Primary inputs | Primary outputs | Secondary outputs | Uninterrupted timing | Outputs Refined?
| --- | --- | --- | --- | --- | --- | --- |
| [`$F000`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#fixed-bitmap-writer-f000) | Fixed © BIT mark on authentic BIOSes; independent mark on SWK | RAM `$015` LCD control | 64 VRAM writes in both planes; LCD display modes from `$015`; preserve D/I and balance stack | A/X/Y=`$38/$40/$20`; C/N/V=0, Z=1; final VRAM address `$128B`, plane and increment mode; RAM and stack residue | 3,278 clocks | Yes |
| [`$F003`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#irq-gated-counter-wait-f003) | Wait until `$00B >= 8` | RAM `$00B` | `$00B=0`, Z=1, preserve X/Y and D/I, balance stack | A=`$00`, C=1, N=0, V preserved | 42-clock ready path; otherwise `8-n` IRQs | Yes |
| [`$F006`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#irq-gated-counter-wait-f006) | Wait until `$00B >= 5` | RAM `$00B` | `$00B=0`; preserve Y and D/I, balance stack; X follows IRQ callback ABI | A=`$00`, C/Z=1, N=0, V preserved | 42-clock ready path; otherwise `5-n` IRQs | Yes |
| [`$F009`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#irq-gated-counter-wait-f009) | Wait until `$00B >= 24` | RAM `$00B` | `$00B=0`; preserve Y and D/I, balance stack; X follows IRQ callback ABI | A=`$00`, C/Z=1, N=0, V preserved | 42-clock ready path; otherwise `24-n` IRQs | Yes |
| [`$F00C`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#two-plane-vram-zero-writer-and-lcd-control-service-f00c) | Clear both VRAM planes | RAM `$015` LCD control | Clear both planes; LCD modes and increment; X/Y results; preserve D/I and balance stack | A=`$40 \| $015`; C/N/Z, V, final VRAM address and plane, and `$01E` residue | 247,326 clocks | Yes |
| [`$F00F`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#fixed-plane-0-rectangle-clear-f00f) | Clear fixed 31×25-byte plane-0 rectangle | RAM `$015` | 775 VRAM writes; LCD modes and increment; A=0; `$018-$019`, `$01C`, `$0A8`; preserve D/I and balance stack | X/Y=0; C/Z=1, N=0, V preserved; final VRAM address and plane; `$01A/$01D` residue | 15,930 clocks | Yes |
| [`$F012`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#fixed-height-tile-run-contract-f012) | Draw an eight-row glyph run | X/Y, descriptor pointer `$000-$001`, `$015` | VRAM glyph run; X/Y; LCD state; preserve D/I and balance stack | A, C/Z/N/V; `$018-$01B` residue | Per-selector formula in linked contract | Yes |
| [`$F015`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#two-plane-bitmap-copy-contract-f015) | Copy a rectangle into both planes | X/Y, pointers `$000-$003`, `$015`, `$01C-$01D` | Two VRAM rectangles; X/Y; `$000-$001` pointer, `$01C-$01D`; LCD state; preserve D/I and balance stack | A, C/Z/N/V; `$018-$01B/$01E-$01F` residue | `234 + columns*(132 + 76*rows) + page penalties` | Yes |
| [`$F018`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#command-stream-tile-row-blitter-f018) | Draw a two-plane row/run command stream | Stream pointer `$000-$001`; plane bases `$006-$009` | Two-plane stream output; `$000-$001` pointer; LCD display modes; preserve D/I and balance stack | A/X/Y, C/Z/N/V; `$002-$003`, `$018-$01B` residue; final LCD address, plane and increment | See linked contract | Yes |
| [`$F01B`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#plane-0-row-run-stream-service-f01b) | Draw plane-0 row/run stream | Stream pointer `$000-$001`; `$015` | Plane-0 clear/run VRAM output; preserve D/I and balance stack | A/X/Y, C/Z/N/V; `$001/$01A`; final LCD state | `15362 + 140*rows + 134*pairs + 18*(bytes-pairs) + penalties` | Yes |
| [`$F01E`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#caller-supplied-two-plane-graphics-service-f01e) | Draw two-plane tile-literal stream | Stream pointer `$000-$001`; plane bases `$006-$009`; `$015` | Two-plane VRAM output; X=`$FF`; LCD row-increment mode; `$01B`; preserve D/I and balance stack | A/Y; C/Z/N/V; `$000-$003/$018-$01A`; final LCD address/plane | `144 + 260*rows + 392*selectors + data/penalty terms` | Yes |
| [`$F021`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#plane-0-row-literal-stream-service-f021) | Draw plane-0 literal-row stream | Stream pointer `$000-$001`; `$015` | Plane-0 clear/literal VRAM output; preserve D/I and balance stack | A/X/Y, C/Z/N/V; `$001`; final LCD state | `15362 + 140*rows + 66*bytes + penalties` | Yes |
| [`$F024`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#strided-ram-initializer-f024) | Initialize two fields in 16 records | D must be clear | Set `$023 + 8n` and `$028 + 8n` to `$FF` for `n=0..15`; Y=`$80`; preserve I and balance stack | A=`$80`, X=`$00`; C/N clear, Z/V set | 824 clocks | Yes |
| [`$F027`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#sprite-and-background-compositor-f027) | Redraw backgrounds and composite objects | Records `$021-$0A0`, graphics bases `$006-$009`, `$015` | VRAM composition; X/Y; LCD display and increment modes; `$39C-$3A3` buffer; preserve D/I and balance stack | A, C/Z/N/V; other scratch; final LCD address and plane | `6,326 + operation costs` | Yes |
| [`$F02A`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#plane-0-rectangle-fill-f02a) | Fill plane-0 rectangle | A/X/Y, `$01C-$01D` | Plane-0 VRAM rectangle; X=Y=0; `$0A8` plane selector; preserve D/I and balance stack | A preserved; C/N clear, Z set, V preserved; `$018-$01A`; final LCD address/plane/increment | `126 + 58*columns + 18*columns*rows` | Yes |
| [`$F02D`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#plane-1-rectangle-fill-f02d) | Fill plane-1 rectangle | A/X/Y, `$015`, `$01C-$01D` | Plane-1 VRAM rectangle; X=Y=0; `$0A8` plane selector; final LCD address/plane/increment; preserve D/I and balance stack | A preserved; C/N clear, Z set, V preserved; `$018-$01A` | `120 + 58*columns + 18*columns*rows` | Yes |
| [`$F030`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#pseudorandom-state-transition-f030) | Advance 16-bit pseudorandom state | RAM `$012-$013` | A=`$012`; new state in `$012-$013`; C from state bit 15; preserve X/Y/D/I and balance stack | N/Z; V preserved; `$014` scratch | 174 clocks; 188 for zero input | Yes |
| [`$F033`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#packed-digit-formatter-f033) | Format six packed nibbles | A/X/Y | `$0A1=$06`, six formatted characters in `$0A2-$0A7`; preserve D/I and balance stack | A=`$06`, X preserved, Y=first digit index; C/Z/N/V | `222 + 44*first`, with special cases in the linked contract | Yes |

The labels describe measured effects rather than original firmware names. A replacement should
implement the linked contract, not infer behavior from the short label alone.

`$F033` formats all nibble values, not only packed decimal: `$A-$F` become selectors `$3A-$3F`
(the default WhizLang font's `A-F`). It suppresses leading zeroes with `$20` selectors, and Y=`$FF`
is a special request for two trailing spaces, so it is not a general zero-padded hexadecimal formatter.

## `$F024` initialized addresses

With decimal mode clear, `$F024` sets these 32 physical RAM bytes to `$FF`:

```text
$023 $02B $033 $03B $043 $04B $053 $05B
$063 $06B $073 $07B $083 $08B $093 $09B

$028 $030 $038 $040 $048 $050 $058 $060
$068 $070 $078 $080 $088 $090 $098 $0A0
```

The first group is byte 2 and the second group is byte 7 of each eight-byte record beginning at
`$021`, `$029`, and so on through `$099`. These addresses are physical RAM offsets; their mirrors
through `$1FFF` refer to the same bytes. Calls spanning interrupts can also include callback writes.

For tracing methods, corpus coverage, and unresolved hypotheses, see the
[detailed runtime API evidence](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#detailed-runtime-api-evidence-and-contracts).

## WhizLang allocation access audit

A 2,000-frame controller-cycle audit of both authentic BIOS revisions across 62 cartridges found no
BIOS writes to the initial WhizLang candidate ranges. `$F012` calls did read some game-supplied RAM
within those ranges. The BIOS-executed access union, interrupt scope, attribution, and limitations
are recorded in the [RAM access audit](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bios-runtime-physical-ram-access-audit-for-whizlang).
The [WhizLang memory policy](../whizlang/compiler/MEMORY_ALLOCATION.md) gives the provisional allocator
ranges and callback convention.
