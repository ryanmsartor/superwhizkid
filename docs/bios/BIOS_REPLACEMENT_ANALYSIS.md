# BIOS replacement strategy and implementation status

This document records the current boot strategy, implementation status, and validation of the
replacement BIOS. The [development log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md) owns historical
experiments and provenance. The [runtime API](BIOS_RUNTIME_API_ANALYSIS.md) owns the cartridge
service contracts.

## Evidence and publication scope

UMC is the reference for exact replacement timing. Boundary captures and scripted runs measure
Superwhizkid behavior at the stated inputs and checkpoints. Equal snapshots and total durations
leave intermediate event and audio phase open. Physical bus timing and full playthroughs require
separate evidence.

The replacement uses functional state fields, computed cartridge values, and independently
authored code and presentation. Perturbation evidence guides which opaque or incidental state
matters. Captured RAM/VRAM, boot artwork, authentic instruction sequences, and complete state
snapshots stay out of replacement code and published artifacts. Raw captures stay local.

## Entry-state reference

The reference boundary is `$6020`, before the first cartridge instruction. All 124 cases
(62 cartridges under both authentic BIOS revisions) reach entry with matching CPU and non-phase
configuration and zero mapper selections. Direct byte comparisons confirm paired RAM equality
and serialized VRAM equality. Detailed RAM requirements are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md); methods and supporting results are in the
[entry-state research log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#entry-state-research-informing-the-replacement).

## Common cartridge-entry contract

The following public facts are sufficient to describe the observed successful-entry boundary:

| State | Observed entry value or relationship |
| --- | --- |
| CPU PC | `$6020`, before its instruction executes |
| CPU A / X / Y | `$FF` / `$28` / `$FF` |
| CPU stack pointer | `$FF` |
| CPU status | `$A1`; IRQ polling is enabled |
| Callback flag | RAM `$000C` is `$01`, so `$6023/$6026` dispatch is enabled |
| Cartridge checksum work fields | RAM `$00E0-$00E1` and `$00E5-$00E6` both equal the stored header checksum |
| Protection | Passed, with no failed or pending reply state |
| Mapper banks | Upper and first-bank selections are zero |
| Controller | All active-low inputs released |
| UART | No in-flight transmit or receive byte |
| AY registers | All zero; no channel is producing a tone |
| LCD data position | Address `$18CE`, plane 1, row-increment mode |
| LCD presentation | X scroll `$00`, Y scroll `$5F`, window and plane swap off, display running and unblanked |
| IRQ/NMI | Neither pending; periodic-IRQ phase is 218 master clocks |

The table is an observed compatibility boundary, not a claim that every field must have exactly that
value for every game. Perturbation tests are required to distinguish required inputs from harmless
startup residue.

### Audio initialization policy

Controlled accepted-cartridge boots under both authentic BIOS revisions observed no writes to the
AY register interface before `$6020`. The all-zero AY register state at entry therefore reflects the
emulator's reset state rather than an observed authentic-firmware clearing loop. No startup sound or
BIOS audio service has been observed. Controlled runtime-service probes preserve AY state when
interrupts are excluded; AY changes inside longer calls can instead be produced by the cartridge's
periodic `$6026` callback.

The independent SWK firmware deliberately writes zero to all 16 AY registers during reset. This is
a compatibility policy that establishes a known silent entry state without assuming physical AY
power-on contents. It is not intended to reproduce authentic boot bus activity. Exact oscillator,
noise, envelope, and output-sample phase remains a separate boot-timing concern, and differing phase
can change diagnostic audio hashes even while the register state and cartridge sound program agree.
Post-entry continuous, sample-aligned comparisons are reported below. Boot audio and broader
gameplay remain open; instruction-boundary overshoot can split identical samples across frames.

## Revision-dependent phase

The BIOS revisions produce the same RAM, VRAM, CPU registers, hardware configuration, and cartridge
validation result, but arrive at different oscillator phases:

| Entry measurement | UMC/NCR BIOS | Bit Corporation BIOS |
| --- | ---: | ---: |
| Master clocks | 30,239,372 | 30,239,430 |
| Frame phase | 58,772 | 58,830 |
| LCD row-event / clock | 362 / 128 | 363 / 24 |

The 58-master-clock difference also leaves different AY oscillator/noise/envelope counters and audio
sample phase even though all AY registers are zero. It does not change IRQ phase at entry.

Both phases boot the complete cartridge set. Exact phase is not established as a general
compatibility requirement, but progressive LCD and audio output remain phase-sensitive.

**Replacement policy:** UMC is the canonical reference for exact entry and subsequent timing phase.
Replacement comparisons may use SWK and UMC alone; Bit comparisons do not establish every untested
behavior. Matching entry master clocks alone
does not establish matching LCD, AY, or audio-sample state.

## Boot strategy

### Accelerated authentic boot

The intro-skip design is the lowest-risk accuracy path: run the selected authentic BIOS
without frontend presentation until it naturally reaches `$6020`. This preserves validation,
firmware working state, resident interrupt code, display/audio phase, and unknown side effects. The
entry contract supports `$6020` as the stop condition, not replacing execution with a copied template.

### Independently authored replacement firmware

The independently authored resident firmware implements documented protection, header/checksum validation,
entry state, callbacks and runtime services from behavioral requirements, not authentic instruction
sequences. The implementation and validation tables below define its supported scope.

It does not need a separate boot recipe for each cartridge. Cartridge-dependent entry RAM is limited
to the header checksum, which the replacement can calculate or copy from the public header fields.
Mapper selection remains a core/cartridge responsibility rather than firmware content.

The replacement must remain resident after boot. Commercial software relies on BIOS interrupt
wrappers that update BIOS counters, receive link data, and conditionally call cartridge callbacks at
`$6023` and `$6026`. Several cartridges deliberately preserve or modify the callback flag at `$000C`.
A replacement that merely initializes state and jumps to `$6020` but provides no compatible
post-entry interrupt code is incomplete.

### True BIOS-free high-level boot

A high-level skip inside the emulator is possible in principle but has a larger semantic surface. It
would need to perform or explicitly replace all of the following:

1. Put cartridge protection into the successfully unlocked state.
2. Validate or define policy for the identity field and checksum.
3. Initialize CPU, RAM, mapper, LCD, AY, UART, interrupt, and timing state.
4. Establish the `$000C` callback contract and BIOS-maintained counters.
5. Provide functional NMI/IRQ dispatch after cartridge entry.
6. Handle any cartridge calls to other BIOS helpers.
7. Choose and document a display/audio phase policy.

Items 5 and 6 prevent a simple `PC = $6020` shortcut. Without firmware mapped at `$F000-$FFFF`, the
CPU vectors and any direct cartridge-to-BIOS calls need an independently implemented replacement
boundary. Options include a small clean-room resident firmware or explicit high-level vector/helper
interception. A resident replacement is easier to reason about with ordinary 6502 execution and less
likely to create special CPU paths.

## Replacement implementation

The independent SWK firmware is a 4 KiB resident replacement BIOS with broad tested cartridge
compatibility. Exact timing, complete gameplay, and live link compatibility are not established
for every case.
It targets the 18 observed service slots, preserving ordinary cartridge-facing ABI behavior rather
than authentic instruction sequences or assets. The libretro core embeds this firmware: explicit
SWK priority always selects the embedded image, and UMC/Bit selection falls back to it only after
the preferred and alternate authentic BIOS files are unavailable or invalid. External SWK files
are not read by the core.

The build and test interface are:

```sh
cmake -S . -B build-bios -DSUPERWHIZKID_REPLACEMENT_BIOS=ON
cmake --build build-bios --parallel --target superwhizkid_libretro gamateboot gamatebiosprototypetest
ctest --test-dir build-bios --output-on-failure -R '^gamate-bios-prototype$'
GAMATEBOOT_EXPERIMENTAL_BIOS=1 build-bios/gamateboot \
  build-bios/gamate_bios_swk.bin path/to/cartridge.bin 1000
```

`GAMATEBOOT_EXPERIMENTAL_BIOS=1` enables diagnostic traps for unsupported services and NMI paths.
The SWK BIOS image must remain exactly 4 KiB. Its loading policy is frontend-only; reset retains
the loaded BIOS and content reload applies the selected priority.

The startup mark occupies 32 bytes at `$F823-$F842`. The three bytes immediately before it,
`$F820-$F822`, are layout padding within the code segment. `$F843-$F844` hold the `$F01E` skip
vector and `$F845` starts a helper; they are not spare bytes. The linker leaves one byte at `$FFF9`
between the last code segment and the vectors. The interval `$F9F9-$F9FF` contains a timing helper.
The consolidated `$F036` unsupported/invalid-boot trap leaves nine reserved bytes at `$F039-$F041`;
invalid boot paths no longer stop at distinct `$F039`, `$F03C`, and `$F03F` addresses. Padding and
gaps elsewhere may protect timing or placement and are not automatically available. `$F024` uses
an exact-duration X loop in place of its former 11-NOP tail, shrinking its live code and reserving
three data bytes at `$F2C0-$F2C2` to preserve downstream addresses. The earlier two-byte CODE
reduction also leaves a linker gap immediately before the page-aligned compositor.

To regenerate a source-based layout and candidate inventory, run:

```sh
python3 tools/gamate-bios-space-audit.py
python3 tools/gamate-bios-space-audit.py --json
```

The tool assembles the independently authored SWK source in temporary storage and reports the
firmware hash, linked segment extents, linker gaps, `.res` blocks, and explicit all-NOP `.repeat`
blocks, and runs of two or more standalone NOP instructions. It does not establish reachability,
cycle equivalence, safe storage, or the effect of moving code; isolated NOPs and other potential
padding are not inventoried. The
[layout inventory baseline](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#layout-and-padding-inventory)
records the initial candidate measurements and validation needed before reusing any bytes.

Initial size trials left the firmware unchanged: two shortened `$F018` delays changed IRQ acceptance
and were rejected despite one improving aggregate audio. A nine-byte fragmented padding-data probe
passed the focused prototype test and reproduced the complete current comparison table, but needs
further reachability and asset-reader validation before those bytes can be treated as usable storage.
Trap consolidation now provides a separate contiguous nine-byte region at `$F039-$F041`; asset
accessors must preserve that region's currently non-executed status on valid boots.
The [candidate trial results](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#first-layout-size-candidate-trials)
record the gains, regressions, and scope.

### Current space-recovery candidates

The service contract now distinguishes primary outputs required by exercised callers from
secondary authentic residue. Space work may remove code that only reconstructs secondary return
values, but it must still preserve mandatory output, write order, total timing, IRQ/NMI boundaries,
callback-visible state already covered by contract, stack balance, and the observed corpus.

| Priority | Candidate | Potential recovery | Current assessment |
| --- | --- | ---: | --- |
| Complete | `$F024` delay tail | 3 bytes | Replaced the C/Z reconstruction with an X-counted delay and `BIT $00`. The 24-cycle duration and record output remain exact; three bytes at `$F2C0-$F2C2` are reserved data. Arbitrary callback observations of live status remain secondary and outside the exercised catalog. |
| Next | `$F000` epilogue | 3 bytes | Replace the explicit A/X/Y and C/Z/N/V residue setup with a cycle-equivalent loop or register sequence. The bitmap, LCD mode, D/I, stack, and 3,278-clock duration remain mandatory; returned register/flag residue does not. |
| Low | Trap/failure paths | Complete: 9 bytes | Consolidated invalid protection, identity, checksum, and unsupported-service paths at `$F036`, reserving `$F039-$F041`. |
| Low | Long boot-only delays | Variable | Prefer counted loops where no service callback-visible residue or per-instruction LCD write boundary is exposed. |
| Rejected | `$F01B/$F021` shared clear loop | None usable | A shared routine cost 16 bytes, added 24 clocks, added stack use, and moved existing clear-write timing. |
| Rejected | `$F018` 19/11-NOP delay loops and subroutine extraction | Up to 13 bytes theoretically | Matching aggregate cycles is insufficient. IRQ acceptance, stack depth, flags, helper placement, and corpus behavior regressed in trials. |
| Defer | Wait-service consolidation | At most a few bytes | `$F003/$F006/$F009` are already near-minimal. A shared tail or threshold loader would threaten their measured 42-clock ready paths and polling IRQ boundaries. |
| Defer | Active drawing/compositor NOP loops | Often 1–13 bytes individually | Short runs save little after state restoration; long runs are phase-sensitive. `$F027` and F018 writer timing have already shown regressions from instruction-boundary changes. |

The current prototype suite still asserts several secondary authentic residues alongside mandatory
behavior. Before each optimization, separate mandatory replacement-contract checks from optional
residue characterization so a safe change is not rejected merely for reproducing less authentic
incidental state. Keep the corpus comparison as the final gate.

Modern and legacy core options use UMC priority as the default. UMC priority tries UMC, Bit, then
SWK; Bit priority tries Bit, UMC, then SWK; SWK priority tries SWK, UMC, then Bit. Invalid values
fall back to UMC priority. Reset retains the BIOS loaded with the content. Loading SWK displays an
replacement-BIOS notice and unsupported service/NMI traps remain firmware halts
rather than frontend notifications.

For unattended three-BIOS comparisons:

```sh
build/gamatebioscompare path/to/cartridge.bin \
  path/to/gamate_bios_umc.bin path/to/gamate_bios_bit.bin \
  build/gamate_bios_swk.bin no_input 1000

build/gamatebioscompare path/to/cartridge.bin \
  path/to/gamate_bios_umc.bin path/to/gamate_bios_bit.bin \
  build/gamate_bios_swk.bin controller_cycle 1000
```

`gamatebioscalls` reports completed-service clocks relative to `$6020`, entry wait/timer state,
and boot IRQ boundaries. Temporary BOOT_IRQ_REPORT output contains derived metadata only.
`gamate-three-bios-diff.py` provides isolated UMC, Bit and SWK RetroArch sessions with paired
screenshots, replay input, and summary reports under `/tmp`.

The differential tool runs the same core, cartridge, geometry and replay/input schedule in isolated
system directories. Its terminal interface broadcasts directional and action keys, pause/resume,
frame advance, reset, screenshot and paused save-state capture. Replay-Event `.bsv` input can
replace live key broadcasting. ROM/BIOS inputs remain read-only and generated session artifacts
stay under temporary local storage.

### Implementation phases

| Phase | Status | Required result |
| --- | --- | --- |
| Reset and entry state | Implemented | Serial protection, identity/checksum, low-RAM policy, cleared VRAM with independent startup mark, silent AY entry, LCD state and `$6020` entry |
| Resident IRQ wrapper | Implemented | Periodic IRQ, `$00B/$00E-$011` counters, callback gating and `$6026` dispatch |
| Resident NMI wrapper | Implemented | `$4800` receive-byte copy, `$00A` result, `$6023` dispatch and in-flight receive-state save/resume |
| BRK/unsupported traps | Implemented | BRK, unsupported-service, and invalid-boot paths halt at the shared `$F036` trap; `$F039-$F041` is reserved data capacity |
| Service ABI | Implemented subset | The 18 observed service slots below; no new slot is claimed outside this surface |
| Startup presentation | Implemented; validation partial | Independently authored mark during boot and at entry; no authentic pixel reconstruction |
| Broad cartridge coverage | In progress | Long schedules, 4-in-1 selection, link/NMI activity, save-state and complete-playthrough validation |
| Canonical replacement phase | UMC selected; validation open | Match UMC boot/IRQ/LCD/AY/audio state and phase; future replacement comparisons may use UMC alone |

### Implemented function status

| Function | Status | Current implementation boundary |
| --- | --- | --- |
| `$F000` fixed bitmap | Partial | Independently authored 4-column/8-row mark in both planes; 3,278-master-clock uninterrupted duration; event phase and general interrupt interference remain open |
| `$F003` wait 8 IRQ | Exact | 42-clock ready path, 8-n IRQ wait, returned RAM/status and no direct LCD/VRAM effect |
| `$F006` counter wait | Exact | 42-clock ready path, 5-n IRQ wait and zeroed `$00B` |
| `$F009` long wait | Exact isolated; live phase partial | 42-clock ready path, 24-n IRQ wait and callback-modified X preserved; Brick Blaster IRQ 109 matches UMC |
| `$F00C` plane clear | Exact controlled/lived scope | 247,326-master-clock uninterrupted duration, 12,800 VRAM writes and 13,602 LCD writes; Brick Blaster 7/8-IRQ calls match |
| `$F00F` fixed clear | Exact tested write order and duration; partial event/IRQ phase | 775 VRAM writes, 838 ordered LCD writes and 15,930 master clocks. The 14-clock column-transition deficit is corrected in a masked synthetic call. Data writes lead UMC by 36 clocks. UMC live snapshots show the cleared region is later populated and read in patterned title paths; it is cartridge-ROM-backed or cartridge-generated content, not a universal scratch type. |
| `$F012` glyph run | Exact tested duration; phase partial | Selector, crossing, width and first Brick Blaster live-call durations match. In the Bomb Blaster frame-9 replay, the first four `$41-$60` glyph writes match UMC within two clocks; general LCD-write and callback phase remain partial |
| `$F015` bitmap copy | Exact tested duration; ordinary write phase matched | 1x256-4x256 durations 19,822/39,410/58,998/78,586 are exact. In the first frame-22 LDK call, all 73 UMC LCD-write timestamps and the 2,994-clock duration match with ordered writes and final VRAM. Synthetic 2-column/16-row phase coverage holds all 73 writes at the UMC-derived cadence. A/N/Z/C remain observed residue, not a caller requirement. The encoded 256-row helper accepts the bounded synthetic IRQ two clocks earlier than UMC; broader source-wrap, IRQ and callback phase remain open |
| `$F018` pair stream | Exact tested duration; partial event/IRQ phase | First Devil Castle and Brick Blaster call write timestamps are within eight clocks of UMC. All five IRQs in Brick Blaster's first call match. Broader IRQ acceptance remains partial |
| `$F01B` row stream | Exact tested | Brick Blaster LCD timestamps, duration, ports, registers and peripherals match; 1,200 synthetic cases pass |
| `$F01E` two-pass tile stream | Exact tested duration; partial live event phase | Address and data writes match UMC in the Insect War frame-502 replay. Tested matrices and callback cases retain A/X/Y/V/D/I. N/Z/C and final `$000-$003`/`$018-$01B` remain relaxed. Control and general live event timing remain partial |
| `$F021` literal row stream | Exact tested duration; IRQ phase partial | 320 synthetic streams and 27 authentic-entry calls per BIOS match UMC/Bit duration and checked output; callback and general IRQ contexts remain open |
| `$F024` record initialization | Exact in tested D-clear cases | 6,144 synthetic D-clear cases match UMC including selected IRQ and callback conditions; D-set cases differ |
| `$F027` compositor | Exact duration for measured ordinary masked calls; partial event/IRQ phase | Large background redraw matches UMC selector capture and writes tile rows at the measured 32-clock cadence before source page crossings. Tile starts differ by up to 86 clocks in the tested redraws. Large-object reads retain the 52-clock cadence and 32 clocks per selector group on each plane. The first large-object output write matches UMC in 896 masked cases. Column transitions still differ |
| `$F02A` plane-0 fill | Exact controlled duration; IRQ phase partial | `126 + 58*c + 18*c*r`; 1×1/2×3/256×1/1×256 examples 202/350/19,582/4,792; address/data write phase matches the measured Dinosaur Park call |
| `$F02D` plane-1 fill | Exact controlled duration; IRQ phase partial | `120 + 58*c + 18*c*r`; 1×1/2×3/256×1/1×256 examples 196/344/19,576/4,786; address/data write phase matches the measured Dinosaur Park call |
| `$F030` pseudorandom step | Exact uninterrupted | 174 clocks for nonzero input, 188 for zero |
| `$F033` packed formatter | Exact documented matrix | 526,848 input combinations match |

### Deficiency and callback status

| Area | Status | Numerical/functional boundary |
| --- | --- | --- |
| UART receive NMI and `$6023` | Cleared for synthetic scope | Disabled/direct/absolute-JMP synthetic calls take 66/110/116 clocks; all 64 P combinations and 256 stack pointers pass |
| BRK and `$6026` | Cleared for synthetic scope | 65,536 private-cartridge cases pass for P/S/callback/enabled form combinations |
| IRQ callback wrapper | Exact in measured synthetic carry/dispatch scope | Disabled durations 142/182/222/262/268 clocks across 0-3 carries and full wrap; enabled callback entry at 108/148/188/228/234 clocks |
| Runtime IRQ acceptance | Partial | Selected service and wrapper cases match; general acceptance and handler timing are not exact. Detailed boundaries are in the development log |
| `$F027` object record 7 | Fixed for controlled synthetic scope | Record 7 uses the 16-row large-object model: 96 writes and 34,200 masked clocks in the focused shift-3 case; record 8 remains on the 8-row path |
| IRQ/NMI aliasing | Open | Arbitrary callback RAM/LCD/stream/scratch mutation, nested IRQ/NMI and physical timing are not modeled |
| Save/reset/UART lifecycle | Cleared emulator scope | Exact-size loads, failed-load immutability, reset clearing and paused `$6023` callback resume pass |
| Decimal/aliased sources | Open | D-set behavior and mutable I/O, scratch and stack aliases remain outside ordinary contracts |
| Startup presentation | Partial | Independently authored mark during boot and at entry; interactive validation and broad gameplay remain open |
| Startup boot timing/audio | Partial | Synthetic entry timing matches UMC; post-entry continuous audio is compared below, but boot audio remains open |
| Broad cartridge comparison | Complete for current scripted scope | All 62 cartridges completed the current 1,000-frame controller-cycle comparison; the tables below report LCD, VRAM, audio and controller-read results. Longer gameplay is not covered |
| Complete gameplay/link | Open | No complete playthrough or live link/network validation |

### UMC versus SWK: current 62-cartridge input comparison

This comparison uses the current SWK firmware image with SHA-256
`a88214b0644550c358690880b62d073bb02d145e2a91d5e58ecf04aef74ead36` and the same emulator core
for both BIOSes. The table was refreshed after the trap and `$F024` space trials; the current
image retains the pre-trial aggregate video/controller results and has refreshed audio diagnostics.
Each cartridge independently boots to `$6020`, then runs for
1,000 frame boundaries with the same `controller_cycle` input schedule. Frame 1 is the first
boundary after entry and can contain part of the boot display. The input masks are active-high:
Up/Down/Left/Right/A/B/Start/Select are `$01/$02/$04/$08/$10/$20/$40/$80`. The schedule is
`80:0x01:12,120:0x02:12,160:0x04:12,200:0x08:12,240:0x10:12,280:0x20:12,320:0x40:60,400:0x80:20,460:0x11:12,500:0x18:12,540:0x21:12,580:0x28:12,700:0x40:60,800:0x10:12,840:0x20:12`,
where each entry gives the first frame, hexadecimal mask and duration in frames.

LCD equality compares all 160x150 progressively rendered pixel values exactly; VRAM equality
compares all 16,384 bytes at the frame boundary. The raw comparison does not remove or normalize
startup artwork: the different authentic and SWK logos can cause initial and persistent differences.
Startup artwork and entry phase are included in raw matches. The independent mark is not expected
to match either authentic BIOS logo.
“First match” is the first matching frame, “next diff” is the first differing frame after it, and
“equal” counts all matching frames out of 1,000. Multi-value cells use an intentional line break:
raw first-match, next-difference, and equality values are stacked above their parenthesized
artwork-controlled counterparts; maximum values are stacked above their bracketed frame.

In the artwork-controlled run, each machine reaches cartridge entry normally, then its entire VRAM,
progressive LCD accumulator and framebuffer are cleared. This removes the initial boot display and
any other entry VRAM contents, including partially scanned pixels; CPU, LCD scan position, clock
counters and entry phase are left as they were. Later `$F000` VRAM data writes are zeroed after
each writing instruction, before advancing device clocks; interrupt-handler writes are unchanged.
The altered display state can itself change execution. This is a counterfactual, not a correctness
metric or proof that remaining differences are unintentional.

The maximum columns describe the raw run. LCD and VRAM maxima begin only after that channel's first
matching frame; a large startup-only difference therefore does not enter either maximum. The lower
line identifies the first frame at which the maximum occurred. A dash means that no match,
difference or later maximum frame was found; zero is a measured maximum with no later differing
frame.

| Cartridge | First LCD match | Next LCD diff | First VRAM match | Next VRAM diff | LCD equal (controlled) | VRAM equal (controlled) | Max pixels [frame] | Max VRAM bytes [frame] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) | 2<br>(1) | 6<br>(—) | 5<br>(1) | 6<br>(—) | 676<br>(1000) | 670<br>(1000) | 123<br>[6] | 64<br>[6] |
| Bao Qing Tian | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Baseball | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Basketball | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Bomb Blaster (Alt) | 2<br>(1) | 8<br>(550) | 5<br>(1) | 8<br>(39) | 168<br>(942) | 172<br>(954) | 171<br>[802] | 68<br>[765] |
| Bomb Blaster | 2<br>(1) | 8<br>(550) | 5<br>(1) | 8<br>(39) | 168<br>(942) | 172<br>(954) | 171<br>[802] | 68<br>[765] |
| Boom | 2<br>(1) | 475<br>(475) | 5<br>(1) | 514<br>(514) | 973<br>(974) | 975<br>(979) | 8<br>[971] | 1<br>[514] |
| Box Forum | 2<br>(1) | 67<br>(67) | 5<br>(1) | 152<br>(152) | 993<br>(994) | 993<br>(997) | 10<br>[268] | 4<br>[714] |
| Brick Blaster | 2<br>(1) | 116<br>(793) | 5<br>(1) | 116<br>(236) | 729<br>(994) | 723<br>(992) | 123<br>[116] | 65<br>[236] |
| Cosmic Fighter | 2<br>(1) | 472<br>(472) | 5<br>(1) | 488<br>(488) | 989<br>(990) | 988<br>(992) | 8<br>[495] | 2<br>[488] |
| Cube Up | 2<br>(1) | 9<br>(581) | 5<br>(1) | 9<br>(325) | 685<br>(999) | 679<br>(999) | 123<br>[9] | 64<br>[9] |
| Devil Castle | 2<br>(1) | 418<br>(418) | 5<br>(1) | 10<br>(10) | 951<br>(952) | 971<br>(975) | 30<br>[875] | 4<br>[683] |
| Dino Ball | 2<br>(1) | 786<br>(786) | 5<br>(1) | —<br>(—) | 997<br>(998) | 996<br>(1000) | 5<br>[959] | 0<br>— |
| Dino Bibo | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Dinosaur Park | 2<br>(1) | 244<br>(244) | 5<br>(1) | 200<br>(200) | 995<br>(996) | 967<br>(971) | 6<br>[497] | 2<br>[497] |
| Enchanted Bricks | 2<br>(1) | 8<br>(8) | 5<br>(1) | 8<br>(13) | 240<br>(975) | 238<br>(988) | 133<br>[233] | 70<br>[761] |
| Famous 7 | 553<br>(1) | —<br>(—) | 555<br>(1) | —<br>(—) | 448<br>(1000) | 446<br>(1000) | 0<br>— | 0<br>— |
| Fantasy Travel | 2<br>(1) | —<br>(—) | 5<br>(1) | 334<br>(334) | 999<br>(1000) | 995<br>(999) | 0<br>— | 1<br>[334] |
| Fist of Thunder | 2<br>(1) | 731<br>(731) | 5<br>(1) | —<br>(—) | 997<br>(998) | 996<br>(1000) | 3<br>[731] | 0<br>— |
| Flipuzzle | 2<br>(1) | —<br>(—) | 5<br>(1) | 452<br>(452) | 999<br>(1000) | 995<br>(999) | 0<br>— | 1<br>[452] |
| Flying Goblin | 2<br>(1) | 49<br>(49) | 5<br>(1) | 70<br>(70) | 991<br>(992) | 992<br>(996) | 241<br>[769] | 40<br>[769] |
| Fortress of Fierceness | 2<br>(1) | 6<br>(6) | 5<br>(1) | —<br>(—) | 998<br>(999) | 996<br>(1000) | 12<br>[6] | 0<br>— |
| Fortune 'n Luck | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Further Adventures of Hannibal The Cat | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| GP Race | 2<br>(1) | 6<br>(6) | 5<br>(1) | 242<br>(242) | 995<br>(996) | 991<br>(995) | 16<br>[709] | 1<br>[242] |
| Galaxy Invaders | 7<br>(1) | 32<br>(32) | 10<br>(1) | 83<br>(83) | 960<br>(966) | 973<br>(982) | 13<br>[49] | 2<br>[100] |
| Hot Hero | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Incantational Couple | 2<br>(1) | 254<br>(254) | 5<br>(1) | 319<br>(319) | 993<br>(994) | 987<br>(991) | 8<br>[484] | 2<br>[504] |
| Insect War | 89<br>(1) | —<br>(—) | 88<br>(1) | —<br>(—) | 912<br>(1000) | 913<br>(1000) | 0<br>— | 0<br>— |
| Jewelriss | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Kiki Inland | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Kill Shot | 2<br>(1) | 409<br>(409) | 5<br>(1) | 381<br>(381) | 991<br>(992) | 988<br>(992) | 36<br>[409] | 9<br>[726] |
| Kung-Fu Fighter | 2<br>(1) | 89<br>(89) | 5<br>(1) | 64<br>(64) | 986<br>(987) | 988<br>(992) | 30<br>[611] | 2<br>[605] |
| Legend of Dragon Knight | 2<br>(1) | 98<br>(98) | 5<br>(1) | 173<br>(173) | 927<br>(928) | 932<br>(936) | 176<br>[778] | 19<br>[744] |
| Magic Jigsaw | 2<br>(1) | 20<br>(20) | 5<br>(1) | 19<br>(19) | 985<br>(986) | 985<br>(989) | 12<br>[869] | 3<br>[152] |
| Marauder | 2<br>(1) | 23<br>(23) | 5<br>(1) | 35<br>(35) | 964<br>(965) | 971<br>(975) | 150<br>[708] | 4<br>[711] |
| Mars Voyage | 2<br>(1) | 317<br>(317) | 5<br>(1) | 514<br>(514) | 997<br>(998) | 995<br>(999) | 48<br>[653] | 1<br>[514] |
| Mighty Boxer | 2<br>(1) | 98<br>(98) | 5<br>(1) | 294<br>(294) | 982<br>(983) | 990<br>(994) | 62<br>[503] | 1<br>[294] |
| Mighty Tank | 2<br>(1) | 333<br>(333) | 5<br>(1) | 231<br>(231) | 989<br>(994) | 984<br>(995) | 123<br>[343] | 64<br>[343] |
| Mini Golf | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Money Maze | 2<br>(1) | 210<br>(210) | 5<br>(1) | 151<br>(151) | 996<br>(997) | 992<br>(996) | 5<br>[210] | 1<br>[151] |
| Monster Pitfall | 2<br>(1) | 198<br>(198) | 5<br>(1) | 209<br>(209) | 993<br>(994) | 993<br>(997) | 10<br>[327] | 1<br>[209] |
| Myth of Asamia | 2<br>(1) | 70<br>(70) | 5<br>(1) | 447<br>(447) | 958<br>(959) | 970<br>(974) | 28<br>[447] | 7<br>[989] |
| Nightmare of Santa Claus | 2<br>(1) | 640<br>(640) | 5<br>(1) | 650<br>(650) | 987<br>(988) | 984<br>(988) | 12<br>[942] | 4<br>[978] |
| One Million Whys | 553<br>(1) | 764<br>(764) | 555<br>(1) | 760<br>(760) | 447<br>(999) | 445<br>(999) | 4<br>[764] | 1<br>[760] |
| Pharaoh Revenger | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Pipemania | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Punk Boy | 4<br>(1) | —<br>(—) | 4<br>(1) | —<br>(—) | 997<br>(1000) | 997<br>(1000) | 0<br>— | 0<br>— |
| QuizFighter | 553<br>(1) | 560<br>(345) | 555<br>(1) | 565<br>(263) | 362<br>(913) | 376<br>(928) | 15<br>[566] | 1<br>[565] |
| Riddle of the Ancient Tomb | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Robin Hood | 2<br>(1) | —<br>(—) | 5<br>(1) | 120<br>(120) | 999<br>(1000) | 994<br>(998) | 0<br>— | 1<br>[120] |
| Snowman Legend | 2<br>(1) | —<br>(—) | 5<br>(1) | 548<br>(548) | 999<br>(1000) | 995<br>(999) | 0<br>— | 1<br>[548] |
| Tennis | 2<br>(1) | 48<br>(48) | 5<br>(1) | 324<br>(324) | 973<br>(974) | 988<br>(992) | 16<br>[48] | 1<br>[324] |
| The Golden Pyramid | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |
| Time Warrior | 2<br>(1) | 331<br>(331) | 5<br>(1) | 332<br>(891) | 628<br>(997) | 624<br>(999) | 123<br>[332] | 64<br>[332] |
| Tornado | 2<br>(1) | 557<br>(557) | 5<br>(1) | 98<br>(98) | 994<br>(995) | 980<br>(984) | 24<br>[557] | 1<br>[98] |
| Tough Guy | 2<br>(1) | 515<br>(515) | 5<br>(1) | 9<br>(9) | 998<br>(999) | 990<br>(994) | 17<br>[515] | 2<br>[462] |
| Treasure Hunter | 2<br>(1) | —<br>(—) | 5<br>(1) | 770<br>(770) | 999<br>(1000) | 992<br>(996) | 0<br>— | 2<br>[949] |
| Vindicators | 2<br>(1) | 343<br>(825) | 5<br>(1) | 231<br>(231) | 632<br>(995) | 630<br>(999) | 123<br>[343] | 64<br>[343] |
| Volcano Panic | 2<br>(1) | 543<br>(543) | 5<br>(1) | 320<br>(320) | 977<br>(978) | 973<br>(977) | 23<br>[806] | 8<br>[704] |
| Witty Apee | 2<br>(1) | 18<br>(18) | 5<br>(1) | 23<br>(23) | 837<br>(985) | 837<br>(990) | 134<br>[172] | 65<br>[172] |
| World Cup Soccer | 2<br>(1) | —<br>(—) | 5<br>(1) | —<br>(—) | 999<br>(1000) | 996<br>(1000) | 0<br>— | 0<br>— |

Across 62,000 sampled frames, 55,438 LCD frames and 55,361 VRAM frames matched in the raw runs.
The controlled runs matched 61,307 and 61,445 respectively. All 62 cartridges matched at least one
LCD and VRAM frame. After their first raw match, 38 later diverged in LCD and 39 in VRAM. A
[Bomb Blaster investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bomb-blaster-display-comparison-diagnosis)
found that the differing BIOS marks account for many of its raw mismatches. Current residuals
include Galaxy Invaders (LCD frame 32, VRAM frame 83), Magic Jigsaw (LCD frame 20, VRAM frame 19),
Witty Apee (LCD frame 18, VRAM frame 23), and
Devil Castle (LCD frame 418, VRAM frame 10). Insect War first matches at VRAM frame 88 and LCD
frame 89, then stays matched through frame 1,000. Causal traces and service-level results are in the
[development log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md).

### Audio and controller-read comparison

These are the raw runs from the same comparison above. Audio is generated from reset at 48 kHz
stereo, including each BIOS's boot history and natural sample phase. Each frame compares the
number of samples and every signed stereo sample in order, without shifting or aligning the
waveforms. The first frame can contain only part of a frame after cartridge entry. “First audio
match”, “next audio diff”, and “audio equal” use the same definitions as the video columns; a
dash means no such frame was found. Equality includes silence and does not establish that
non-matching audio is audibly different or measure the offset between similar waveforms.
“Longest audio diff” counts the longest consecutive run of nonmatching frames, with its first
frame shown below in brackets; ties use the earliest run. Zero and a dash mean every frame
matched. This measures exact disagreement duration, not a time offset or perceptual difference.

“Audio active” counts frames containing at least one nonzero output sample for each BIOS,
including filter tails. Pressed reads count controller reads while any button is held. Both cells
show UMC above SWK. These counts describe the scripted input window, not complete gameplay.

| Cartridge | First audio match | Next audio diff | Audio equal | Longest audio diff [start] | Audio active UMC/SWK | Pressed reads UMC/SWK |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) | 1 | 352 | 588 | 298<br>[447] | 778<br>778 | 165328<br>165328 |
| Bao Qing Tian | 1 | — | 1000 | 0<br>— | 590<br>590 | 551<br>551 |
| Baseball | 1 | 42 | 73 | 453<br>[363] | 969<br>969 | 82<br>82 |
| Basketball | 1 | 717 | 802 | 90<br>[872] | 754<br>754 | 79149<br>79149 |
| Bomb Blaster (Alt) | 1 | 17 | 628 | 264<br>[572] | 835<br>835 | 55<br>55 |
| Bomb Blaster | 1 | 17 | 628 | 264<br>[572] | 835<br>835 | 55<br>55 |
| Boom | 1 | 502 | 560 | 436<br>[565] | 892<br>892 | 20<br>20 |
| Box Forum | 1 | 123 | 393 | 607<br>[123] | 729<br>729 | 35<br>35 |
| Brick Blaster | 1 | 122 | 766 | 23<br>[164] | 365<br>366 | 49<br>49 |
| Cosmic Fighter | 1 | 435 | 698 | 226<br>[507] | 632<br>632 | 3030<br>3030 |
| Cube Up | 1 | 343 | 875 | 29<br>[581] | 423<br>423 | 27<br>27 |
| Devil Castle | 1 | 464 | 681 | 122<br>[860] | 791<br>791 | 50<br>50 |
| Dino Ball | 1 | 970 | 998 | 2<br>[970] | 808<br>808 | 8<br>8 |
| Dino Bibo | 1 | — | 1000 | 0<br>— | 322<br>322 | 712<br>712 |
| Dinosaur Park | 1 | 157 | 354 | 96<br>[317] | 773<br>773 | 32<br>32 |
| Enchanted Bricks | 1 | 37 | 408 | 283<br>[55] | 630<br>629 | 17<br>17 |
| Famous 7 | 1 | — | 1000 | 0<br>— | 479<br>479 | 16596<br>16596 |
| Fantasy Travel | 1 | 348 | 805 | 67<br>[463] | 966<br>966 | 5<br>5 |
| Fist of Thunder | 1 | — | 1000 | 0<br>— | 188<br>188 | 197753<br>197753 |
| Flipuzzle | 1 | 797 | 998 | 2<br>[797] | 643<br>643 | 45<br>45 |
| Flying Goblin | 1 | 52 | 535 | 141<br>[179] | 575<br>575 | 208063<br>208082 |
| Fortress of Fierceness | 1 | — | 1000 | 0<br>— | 510<br>510 | 25<br>25 |
| Fortune 'n Luck | 1 | 17 | 16 | 984<br>[17] | 996<br>996 | 517<br>517 |
| Further Adventures of Hannibal The Cat | 1 | — | 1000 | 0<br>— | 292<br>292 | 542<br>542 |
| GP Race | 1 | 9 | 403 | 187<br>[704] | 603<br>602 | 9131<br>9132 |
| Galaxy Invaders | 1 | 33 | 506 | 226<br>[202] | 557<br>556 | 34<br>34 |
| Hot Hero | 1 | — | 1000 | 0<br>— | 681<br>681 | 542<br>542 |
| Incantational Couple | 1 | 215 | 223 | 412<br>[589] | 992<br>992 | 23<br>23 |
| Insect War | 1 | — | 1000 | 0<br>— | 558<br>558 | 537<br>537 |
| Jewelriss | 1 | 763 | 990 | 2<br>[763] | 402<br>402 | 68068<br>68070 |
| Kiki Inland | 1 | — | 1000 | 0<br>— | 516<br>516 | 3539<br>3539 |
| Kill Shot | 1 | 71 | 163 | 329<br>[421] | 918<br>918 | 297933<br>297889 |
| Kung-Fu Fighter | 1 | 85 | 327 | 462<br>[539] | 784<br>784 | 26<br>26 |
| Legend of Dragon Knight | 1 | 34 | 111 | 393<br>[302] | 943<br>943 | 1<br>1 |
| Magic Jigsaw | 1 | 17 | 403 | 334<br>[23] | 612<br>612 | 52864<br>52867 |
| Marauder | 1 | 36 | 324 | 195<br>[188] | 703<br>701 | 3<br>3 |
| Mars Voyage | 1 | 14 | 513 | 153<br>[14] | 686<br>686 | 45<br>45 |
| Mighty Boxer | 1 | 86 | 276 | 714<br>[86] | 799<br>799 | 43332<br>43332 |
| Mighty Tank | 1 | 46 | 619 | 221<br>[116] | 477<br>478 | 163713<br>163713 |
| Mini Golf | 1 | 329 | 706 | 290<br>[455] | 780<br>780 | 185688<br>185688 |
| Money Maze | 1 | 17 | 31 | 710<br>[204] | 999<br>999 | 47<br>47 |
| Monster Pitfall | 1 | 32 | 380 | 496<br>[32] | 996<br>996 | 40<br>40 |
| Myth of Asamia | 1 | 15 | 21 | 569<br>[15] | 993<br>993 | 42<br>42 |
| Nightmare of Santa Claus | 1 | 780 | 994 | 2<br>[780] | 661<br>661 | 8<br>8 |
| One Million Whys | 1 | 565 | 584 | 241<br>[760] | 553<br>553 | 195548<br>195549 |
| Pharaoh Revenger | 1 | 458 | 869 | 66<br>[487] | 933<br>933 | 195573<br>195573 |
| Pipemania | 1 | 926 | 932 | 36<br>[926] | 364<br>365 | 138154<br>138154 |
| Punk Boy | 1 | — | 1000 | 0<br>— | 539<br>539 | 61<br>61 |
| QuizFighter | 1 | 277 | 484 | 209<br>[277] | 510<br>510 | 23<br>23 |
| Riddle of the Ancient Tomb | 1 | — | 1000 | 0<br>— | 760<br>760 | 557<br>557 |
| Robin Hood | 1 | 871 | 911 | 21<br>[885] | 743<br>743 | 217<br>217 |
| Snowman Legend | 1 | — | 1000 | 0<br>— | 715<br>715 | 24716<br>24716 |
| Tennis | 1 | 22 | 532 | 148<br>[309] | 458<br>458 | 275503<br>275509 |
| The Golden Pyramid | 1 | — | 1000 | 0<br>— | 856<br>856 | 542<br>542 |
| Time Warrior | 1 | 31 | 658 | 174<br>[156] | 376<br>376 | 173214<br>173214 |
| Tornado | 1 | 325 | 751 | 146<br>[702] | 407<br>407 | 12<br>12 |
| Tough Guy | 1 | 208 | 531 | 328<br>[413] | 596<br>596 | 88<br>88 |
| Treasure Hunter | 1 | 797 | 990 | 3<br>[802] | 551<br>551 | 62<br>62 |
| Vindicators | 1 | 46 | 917 | 13<br>[152] | 479<br>479 | 34<br>34 |
| Volcano Panic | 1 | 139 | 164 | 663<br>[338] | 1000<br>1000 | 8<br>8 |
| Witty Apee | 1 | 11 | 813 | 166<br>[29] | 193<br>193 | 54079<br>54079 |
| World Cup Soccer | 1 | 733 | 957 | 41<br>[733] | 968<br>968 | 223528<br>223528 |

Across 62,000 sampled frames, 40,889 had exactly matching audio. All 62 cartridges had at
least one matching frame, and 13 matched for all 1,000 frames. Matching silence contributes to these
totals. Incantational Couple first reports a different continuous waveform at frame 215.
Nightmare of Santa Claus first reports a different audio buffer at frame 780, previously 953,
while all 788,716 continuous stereo samples still match UMC.

To regenerate both tables with the current source, build the replacement firmware and comparison
tool, then run the corpus driver. The directory must contain `gamate_bios_umc.bin` and the
cartridges; the driver prints Markdown to standard output and progress to standard error.

```sh
cmake -S . -B build-bios -DSUPERWHIZKID_REPLACEMENT_BIOS=ON
cmake --build build-bios --parallel --target gamate-replacement-bios gamatebioscompare
tools/gamate-bios-pair-sweep.sh path/to/cartridges build-bios/gamate_bios_swk.bin \
  1000 build-bios/gamatebioscompare > path/to/temporary/bios-pair-table.md
```

The driver compares all `.bin` cartridges in the directory and excludes BIOS images. It exits with
an error if a cartridge fails or its display name would duplicate a row. It emits numerical
summaries only; generate reports in temporary storage.

### Continuous post-entry audio comparison

At 48 kHz, 62 cartridges were compared against UMC for 2,000 post-entry frames each under
both no input and the standard controller-cycle schedule. The latter's scripted inputs end at
frame 851. Samples are aligned as continuous stereo streams, independent of frame buffer splits.
The current SWK firmware SHA-256 is
`a88214b0644550c358690880b62d073bb02d145e2a91d5e58ecf04aef74ead36`.

| Input | Cases | Stereo samples compared | Different samples | Cases with no differences | Unequal frame buffers |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 62 | 97,840,278 | 39,799,249 | 17 | 52,489 |
| Controller cycle | 62 | 97,840,278 | 32,923,818 | 16 | 43,783 |

All streams ended with no unmatched trailing samples. Of the matching cases, 16 in each
schedule contained nonzero audio. Some matching streams had unequal frame buffers: six without
input and five with controller input. Sample differences can include phase differences and are
not a count of audible defects. These tests exclude boot audio, complete playthroughs, live link,
and physical hardware. See the [development log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#continuous-audio-and-f024-boundary-campaigns) for the synthetic `$F024` results and method.

To reproduce the continuous campaign after building `gamatebioscompare` and the replacement BIOS:

```sh
python3 tools/gamate-bios-audio-sweep.py path/to/cartridges build-bios/gamate_bios_swk.bin \
  --comparator build-bios/gamatebioscompare --frames 2000 --jobs 4 > path/to/temporary/bios-audio.md
```

## Current gaps and next work

The 62-cartridge comparison shows the current output differences. Prioritize timing work when a
focused trace connects a visible difference to a service or entry-state cause. Exact contracts are
in the [runtime API](BIOS_RUNTIME_API_ANALYSIS.md); experiment history is in the
[development log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md).

| Area | Current gap | Next work |
| --- | --- | --- |
| `$F024` decimal mode | All 6,144 tested D-set calls differ from UMC in record contents, registers and duration; D-clear cases match in the tested matrix. | Investigate D-set callers and decide whether to reproduce this behavior, then validate any firmware change against the full corpus. |
| `$F027` output timing | The first large-object write now matches UMC at the same entry phase. Galaxy Invaders first differs again at LCD frame 32 instead of 22. Magic Jigsaw next differs in VRAM at frame 19 after its earlier call-entry offset is cleared. Incantational Couple first differs in continuous audio at frame 217 instead of 220. | Trace IRQ phase in the calls leading to the Magic Jigsaw and Incantational Couple differences. Match the remaining column transition timings. [First-write evidence](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#matching-the-first-large-object-write) |
| Tough Guy audio sync | The first audio difference moves from frame 372 to 208 after redraw retiming. | Trace the service and IRQ phase preceding the audible difference. |
| Box Forum audio and frame sync | Frame 67 differs at eight pixels. A four-clock IRQ acceptance delay in the preceding `$F027` moves the next call entry 20 clocks later. Within that call, object record 0 writes plane-0 VRAM `$03D0` two clocks later again, crossing the row-30 latch. The first audio difference is frame 123. | A temporary writer and control schedule clears frame 67 and delays Box Forum's first continuous audio difference to frame 194. Trace the IRQ phase before the call returning in frame 172 and the later sound update in frame 190. [Write schedule and live replays](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#matching-the-large-object-lcd-write-schedule) |
| IRQ phase entering `$F027` | Pipemania now matches the transparent tile IRQ in `$F01E`. The following page-loop IRQ still accepts six clocks early. A trial with both IRQs aligned lets the compositor writer match UMC's live write and IRQ, but introduces an earlier departure in Hot Hero. Mars Voyage still enters its first active compositor call with the IRQ timer ahead. | Align the selector-loop exit across callers and continue tracing Mars Voyage's IRQ differences before and within its first active compositor call. [Retained timing and remaining gaps](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#retained-tile-stream-irq-adjustments) |
| Mighty Tank frame-260 compositor pixels | Nine pixels differ at rows 126 and 129 although frame-boundary VRAM agrees. A same-entry `$F027` replay reproduces the captured-frame mismatch with IRQs enabled and masked; final VRAM and the ordered LCD control/address writes agree. Two plane-1 data writes cross the final LCD pass for their rows. | Adjust the `$F027` plane-1 data-write schedule around those two row samples while preserving write order, final VRAM, call duration, and LCD control/address events. Validate masked and live replays, then exercise other large-object callers before a corpus sweep. [Mighty Tank frame and VRAM timing](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#mighty-tank-frame-and-vram-timing) |
| Mighty Tank frame sync | The persistent 16-clock SWK lead starts at frame-17 `$F009` return; its matched-entry wait replay aligns all IRQ and callback-entry offsets. In the earlier frame-8 `$F027` replay from a shared state, SWK accepts two IRQs four and ten clocks early despite matching call duration and checked final outputs. A page-crossing trial aligned the first `$F027` IRQ and moved the second to four clocks early, but reduced corpus totals by 819 controlled LCD, 818 VRAM and 995 audio matches because its column-transition path gained two CPU cycles. Diagnostic phase alignment clears frame 333 but introduces four other LCD differences. No reads of the IRQ stack frame were observed in 336-frame traces of Mighty Tank, Devil Castle, or Galaxy Invaders. Two live one-shot phase trials aligned the selected eighth-frame IRQ at 524,128, but each lost about 6,100 controlled LCD matches, 6,200 VRAM matches, and 1,000 audio buffers. A BIT-trampoline layout retained row cadence but added up to 70 clocks of group-start drift and lost 6,848 LCD, 7,071 VRAM, and 1,347 audio matches. An absolute row-mask read aligned the selected live IRQ and retained 46-clock row cadence, but group-start drift reached 42 clocks and the full sweep lost 6,683 LCD, 6,899 VRAM, and 890 audio matches. The Mighty Tank instruction trace isolates a six-clock slowdown at the first plane switch; the later measured switch already matches UMC. | Target the first `$30` plane-switch route and preserve the final `$60` exit state; confirm the live IRQ and write timestamps before another corpus sweep. [Live IRQ and plane-switch trace](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#mighty-tank-live-plane-switch-instruction-trace) [Matched-entry compositor replay](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#mighty-tank-frame-8-compositor-matched-entry-replay) |
| Bomb Blaster frame-550 LCD phase | With entry display and `$F000` controlled, both dumps match LCD output through frame 549 and differ at frame 550. All 37 frame-550 `$F015` calls have matching order, duration, and IRQ counts; SWK enters them 16 clocks earlier, and neither BIOS calls `$F027` in that frame. The first IRQ-phase difference occurs in frame-7 `$F021`; IRQ-spanning `$F012` calls then move SWK's phase to 12 clocks ahead, and the frame-10 `$F003` wait returns 16 clocks early. A trial aligned the first `$F021` IRQ but added two clocks to the call and lost 19 controlled LCD, 25 VRAM, and 2,614 audio matches corpus-wide. | Trace the IRQ-spanning `$F012` boundaries and `$F003` poll/exit path; for `$F021`, seek a cycle-neutral boundary shift and verify the complete service duration before another corpus sweep. Then connect the upstream lead to the first differing frame-550 pixel/write. [Frame-550 upstream phase trace and `$F021` trial](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bomb-blaster-frame-550-service-inventory) [Earlier glyph sampling evidence](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bomb-blaster-frame-9-glyph-write-phase) |
| Service interrupt phase | `$F015`, `$F018`, `$F027`, and `$F00F` have measured IRQ-boundary or live-event residuals outside their exact tested cases. | Extend representative caller, source-wrap, IRQ, and callback cases where output depends on the boundary; do not infer success from isolated IRQ matches alone. |
| Callback and alias behavior | Arbitrary callback mutation, nested IRQ/NMI, D-set paths, and mutable I/O/stack aliases are not fully specified. | Add caller-shaped probes for demonstrated cases and document the supported boundary in each service contract. |
| Startup display and audio | The independent mark is implemented. Trap consolidation recovered nine contiguous bytes, but richer graphics, preferred on-screen scrolling, and small startup sound effects still need more budget than currently available for their readers and assets. The continuous comparison starts at cartridge entry and does not cover boot audio or complete gameplay. | Continue measured service-code compaction or sharing. Revalidate contracts and corpus comparisons, then add graphics, scrolling, and finally optional sound effects only within a verified budget. Validate startup and representative gameplay interactively, including audio during boot. |
| Gameplay and link | The 1,000-frame scripted comparison does not establish complete playthrough or live link behavior. | Extend representative gameplay, NMI/link, and long-run coverage before claiming drop-in equivalence. |

Authentic BIOS priority remains the default. SWK is available as a replacement BIOS; the open
service timing, presentation, and gameplay gaps above define the limits of the current evidence.

## Entry-memory policy

| Area | Current policy | Boundary |
| --- | --- | --- |
| Authentic boot | Preserve BIOS-produced WRAM/VRAM | Do not replace execution with a captured-state template |
| Replacement VRAM | Clear all 16 KiB, then draw the independent startup mark in both planes | Arbitrary nonzero contents are unsafe; retain this policy |
| Replacement WRAM | Fill 1 KiB with `$FF`, then clear `$000-$01F` | Blanket zero or `$FF` fill alone is insufficient |
| Functional low RAM | Set `$004=$47`, `$005-$00A=$FF`, `$000C=$01`, periodic-IRQ counter and nonzero `$F030` state | Use UMC entry-counter/LFSR phase; alternative valid phases are observably nonequivalent |
| Position inputs | Set `$021=$00`; retain `$022=$FF` | BIOS initializes `$021`; `$022` uses emulator reset fill. Both are inputs in selected F027 contexts |
| Reset-fill sentinels | Retain `$00CE=$FF` and `$021F=$FF` | No pre-entry access in 124 cases; later cartridge consumers are sensitive to these values |

Validation boundary: constructed RAM, alone or with cleared VRAM, matches the measured execution
signature and final video/VRAM hashes in 124 no-input and 124 all-buttons-held cases over 1,000 frames.
Whole-RAM hashes are excluded. Other machine state and the resident BIOS are authentic in these
experiments: this establishes tested sufficiency, not a complete BIOS-free boot contract, identical
intermediate displays, all later gameplay, or physical power-on values.

Methods, discrepant reports and title-specific results are in the
[VRAM research log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#cartridge-entry-vram-perturbation-sweep) and
[RAM research log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#cartridge-entry-ram-perturbation-and-access-sweep).
Detailed field, byte and phase requirements are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md); the software purposes of `$00CE` and
`$021F` remain unresolved.
