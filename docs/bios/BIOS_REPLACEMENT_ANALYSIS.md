# BIOS replacement and boot-skipping analysis

This document evaluates what the authentic-BIOS entry-state sweep establishes about accelerated
boot, independently authored replacement firmware, and a true BIOS-free boot path. It records
derived behavior and aggregate state properties without publishing RAM/VRAM images, firmware bytes,
startup graphics, or a state snapshot that could substitute for either BIOS.

## Entry-state sweep

The sweep captured every combination of the 62-cartridge corpus and both recognized BIOS revisions.
Each capture occurred immediately after the BIOS set CPU PC to `$6020` and before the cartridge
executed its first instruction.

All 124 combinations reached `$6020`. Paired BIOS captures had identical RAM and VRAM hashes.
Mapper selections were zero at entry, and CPU registers and non-phase hardware configuration matched
the entry contract; the BIOS timing phase difference is described below. The table summarizes the
boundary. The detailed RAM sweep and field interpretation are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md). Captured state images remain local and
are not distributed.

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
In the current Brick Blaster boot, SWK and UMC have the same entry sample phase, tone and noise
state, but not the same envelope state: SWK's register-13 clear restarts the envelope.
Compare continuous, sample-aligned audio streams as well as frame hashes; instruction-boundary
overshoot can split identical samples across different frames.

## Revision-dependent phase

The BIOS revisions produce the same RAM, VRAM, CPU registers, hardware configuration, and cartridge
validation result, but arrive at different oscillator phases:

| Entry measurement | UMC/NCR BIOS | Bit Corporation BIOS |
| --- | ---: | ---: |
| Executed instructions | 5,645,786 | 5,645,788 |
| CPU cycles | 15,119,693 | 15,119,722 |
| Master clocks | 30,239,372 | 30,239,430 |
| Frame phase | 58,772 | 58,830 |
| LCD row-event / clock | 362 / 128 | 363 / 24 |

The 58-master-clock difference also leaves different AY oscillator/noise/envelope counters and audio
sample phase even though all AY registers are zero. It does not change IRQ phase at entry.

Both phases boot the complete cartridge set. Exact phase therefore does not appear to be a general
compatibility requirement, but it remains observable: progressive LCD and audio hashes can differ,
and Mini Golf and Money Maze previously demonstrated BIOS-dependent sampling at fixed diagnostic
frame numbers.

**Replacement policy:** UMC is the canonical reference for exact entry and subsequent timing phase.
Future replacement comparisons may use SWK and UMC alone; the previous Bit results remain historical
evidence, not a proof that every untested behavior is identical. Matching entry master clocks alone
does not establish matching LCD, AY, or audio-sample state.

## What the sweep makes feasible

### Accelerated authentic boot

The current intro-skip design remains the lowest-risk accuracy path: run the selected authentic BIOS
without frontend presentation until it naturally reaches `$6020`. This preserves validation,
firmware working state, resident interrupt code, display/audio phase, and unknown side effects. The
sweep strengthens the safety of using `$6020` as the stop condition but does not justify replacing
execution with a copied state template.

### Independently authored replacement firmware

A clean-room replacement now appears technically feasible. It can implement the documented
protection, header/checksum validation, entry point, callback ABI, and machine initialization from
behavioral requirements rather than reproduce authentic instruction sequences.

A separately built, limited resident prototype targets standalone Cube Up. The libretro core accepts
it as `gamate_bios_swk.bin`, through explicit SWK priority or fallback when neither authentic BIOS
is available; this does not establish compatibility beyond the prototype's tested scope.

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

## Experimental replacement implementation

The independent SWK firmware is a 4 KiB resident experiment, not a drop-in BIOS replacement.
It targets the 18 observed service slots, preserving ordinary cartridge-facing ABI behavior rather
than authentic instruction sequences or assets. The libretro core accepts `gamate_bios_swk.bin`
through explicit SWK priority or fallback only when neither authentic BIOS is available.

The build and test interface are:

```sh
cmake -S . -B build-bios -DSUPERWHIZKID_EXPERIMENTAL_BIOS=ON
cmake --build build-bios --parallel --target superwhizkid_libretro gamateboot gamatebiosprototypetest
ctest --test-dir build-bios --output-on-failure -R '^gamate-bios-prototype$'
GAMATEBOOT_EXPERIMENTAL_BIOS=1 build-bios/gamateboot \
  build-bios/gamate_bios_swk.bin path/to/cartridge.bin 1000
```

`GAMATEBOOT_EXPERIMENTAL_BIOS=1` enables diagnostic traps for unsupported services and NMI paths.
Each candidate BIOS must remain exactly 4 KiB. SWK's loading policy is frontend-only; reset retains
the loaded BIOS and content reload applies the selected priority.

Modern and legacy core options use UMC priority as the default. UMC priority tries UMC, Bit, then
SWK; Bit priority tries Bit, UMC, then SWK; SWK priority tries SWK, UMC, then Bit. Invalid values
fall back to UMC priority. Reset retains the BIOS loaded with the content. Loading SWK displays an
experimental-firmware notice and unsupported prototype service/NMI traps remain firmware halts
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
| Reset and entry state | Implemented | Serial protection, identity/checksum, low-RAM policy, cleared VRAM, silent AY entry, LCD state and `$6020` entry |
| Resident IRQ wrapper | Implemented | Periodic IRQ, `$00B/$00E-$011` counters, callback gating and `$6026` dispatch |
| Resident NMI wrapper | Implemented | `$4800` receive-byte copy, `$00A` result, `$6023` dispatch and in-flight receive-state save/resume |
| BRK/unsupported traps | Implemented | BRK and unsupported direct/absolute-JMP callback behavior with explicit `$F036/$F039/$F03C/$F03F` traps |
| Service ABI | Implemented subset | The 18 observed service slots below; no new slot is claimed outside this surface |
| Startup presentation | Open | Independently authored, nonblank presentation without authentic pixel reconstruction |
| Broad cartridge coverage | In progress | Long schedules, 4-in-1 selection, link/NMI activity, save-state and complete-playthrough validation |
| Canonical replacement phase | UMC selected; validation open | Match UMC boot/IRQ/LCD/AY/audio state and phase; future replacement comparisons may use UMC alone |

### Implemented function status

| Function | Status | Current implementation boundary |
| --- | --- | --- |
| `$F000` fixed bitmap | Partial | Independently authored 4-column/8-row/plane geometry; blank placeholder; 3,278-master-clock uninterrupted duration; authentic asset, event timestamp and interrupt interference remain open |
| `$F003` wait 8 IRQ | Exact | 42-clock ready path, 8-n IRQ wait, returned RAM/status and no direct LCD/VRAM effect |
| `$F006` counter wait | Exact | 42-clock ready path, 5-n IRQ wait and zeroed `$00B` |
| `$F009` long wait | Exact isolated; live phase partial | 42-clock ready path, 24-n IRQ wait and callback-modified X preserved; the previously divergent Brick Blaster IRQ 109 now matches UMC |
| `$F00C` plane clear | Exact controlled/lived scope | 247,326-master-clock uninterrupted duration, 12,800 VRAM writes and 13,602 LCD writes; Brick Blaster 7/8-IRQ calls match |
| `$F00F` fixed clear | Exact controlled | 775 VRAM writes, 829 LCD writes and 15,930 master clocks |
| `$F012` glyph run | Exact tested duration; phase partial | Exact tested selector, crossing, width and first Brick Blaster live call; LCD-write timestamps and wider callback contexts remain open |
| `$F015` bitmap copy | Exact tested durations; partial IRQ/write phase | 1x256-4x256 durations 19,822/39,410/58,998/78,586 retained; Brick Blaster IRQ 254 now matches UMC at call clock 3,812; broader IRQ phase and nonzero-height source wraps remain open |
| `$F018` pair stream | Exact tested duration; partial IRQ/write phase | Exact in 1,373 boundary/layout, 1,280 live-status and 131,072 decimal/flag cases; all five IRQs in Brick Blaster's first call now match UMC; broader event phase remains open |
| `$F01B` row stream | Exact tested | Brick Blaster LCD timestamps, duration, ports, registers and peripherals match; 1,200 synthetic cases pass |
| `$F01E` two-pass tile stream | Matching tested timing shape; fixed overhead | 34 clocks long in 838 boundary, 1,280 entry-status, 1,024 transparent/flag cases and 78 masked calls across four titles; event phase and callback mutation remain open |
| `$F021` literal row stream | Exact model scope | 406 authentic corpus calls and 450 synthetic cases match ports/return/RAM/peripherals |
| `$F024` record initialization | Exact controlled | 824 clocks and 32 `$FF` writes in D-clear synthetic calls; D-set/interrupt spans remain open |
| `$F027` compositor | Exact measured ordinary masked durations; partial IRQ/event phase | Brick Blaster IRQs 255/256 match UMC at call clocks 842/33,614; IRQ 257 remains six clocks late. Background reads now precede source fetches/shifts; small-object writes retain their 38-clock cadence. Record-7 size boundary remains open |
| `$F02A` plane-0 fill | Exact controlled | `126 + 58*c + 18*c*r`; 1×1/2×3/256×1/1×256 examples 202/350/19,582/4,792 |
| `$F02D` plane-1 fill | Partial | Ordinary formula and 256×1/1×256 19,574/4,784; 1×1 remains 194 SWK versus 196 authentic |
| `$F030` pseudorandom step | Exact uninterrupted | 174 clocks for nonzero input, 188 for zero |
| `$F033` packed formatter | Exact documented matrix | 526,848 input combinations match |

### Deficiency and callback status

| Area | Status | Numerical/functional boundary |
| --- | --- | --- |
| UART receive NMI and `$6023` | Cleared for synthetic scope | Disabled/direct/absolute-JMP synthetic calls take 66/110/116 clocks; all 64 P combinations and 256 stack pointers pass |
| BRK and `$6026` | Cleared for synthetic scope | 65,536 private-cartridge cases pass for P/S/callback/enabled form combinations |
| IRQ callback wrapper | Exact in measured synthetic carry/dispatch scope | Disabled durations 142/182/222/262/268 clocks across 0-3 carries and full wrap; enabled callback entry at 108/148/188/228/234 clocks |
| Runtime IRQ acceptance | Partial | First `$F018` matches all five IRQs, `$F015` IRQ 254 and `$F027` IRQs 255/256 match; first remaining drift is IRQ 257, frame 117, inside `$F027`: 8,422,070 UMC / 8,422,076 SWK post-entry clocks |
| `$F027` object record 7 | Open, pre-existing | Controlled shifted-object case: UMC 96 writes / 41,338 masked clocks; previous/current SWK 32 writes / 17,920 clocks. Object-size dispatch selects the small path; not changed by the IRQ correction |
| IRQ/NMI aliasing | Open | Arbitrary callback RAM/LCD/stream/scratch mutation, nested IRQ/NMI and physical timing are not modeled |
| Save/reset/UART lifecycle | Cleared emulator scope | Exact-size loads, failed-load immutability, reset clearing and paused `$6023` callback resume pass |
| Decimal/aliased sources | Open | D-set behavior and mutable I/O, scratch and stack aliases remain outside ordinary contracts |
| Startup presentation | Open | Independently authored blank VRAM; authentic asset/pixels are not copied |
| Startup boot timing/audio | Open | Brick Blaster entry sample/tone/noise phase matches UMC, but envelope state differs; first continuous audio mismatch occurs at frame 125 |
| Broad cartridge validation | In progress | 62-cartridge 100-frame sweep: 59 nonblank, all reached `$6020`, no unsupported trap |
| Complete gameplay/link | Open | Cube Up qualitative gameplay run; no complete playthrough or live link/network validation |

### Numerical timing residuals

| Target | Current result | Remaining |
| --- | --- | --- |
| `$F015` 256-row | Exact at 19,822/39,410/58,998/78,586 clocks for 1-4 columns | Nonzero-row repeated short-row wraps not classified by a fresh corpus |
| `$F015` IRQ phase | Captured call now accepts at 3,812 UMC/SWK rather than 3,814 SWK; 19,734-clock live duration retained; 1,549/5,839 deadline matches versus 1,252 previously | Absolute LCD writes still 6-38 clocks early in masked Brick Blaster replays; general IRQ phase is not exact |
| `$F018` | Exact 1,373 boundary, 1,280 live-status and 131,072 flag matrices; first Brick Blaster call's five IRQs and 152,264-clock duration match | General IRQ/event phase is not exact; wider deadline probes retain mismatches and some regressions |
| `$F027` replay | All 142 no-input and 195 controller-cycle UMC Brick Blaster snapshots retain exact masked/live durations, ordered LCD values, VRAM and checked non-stack state after background/source reordering; isolated captured-frame mismatches: 1 masked/2 live no-input, 0/0 controller-cycle | Remaining event phase/order, stack footprint, callback/NMI, alias, decimal and record-7 size edges; earlier 141-call Cube Up result retained, not rerun |
| `$F027` IRQ phase | IRQs 255/256 now accept at 842/33,614 UMC/SWK; 121,284/120,052-clock live/masked duration retained | Next two IRQs remain 6/10 clocks late; six-shape object probe regresses from 2,319 to 2,302/6,921 deadline matches despite corrected capture/source order |
| `$F01E` | Constant +34 clocks in the tested synthetic and 78-call corpus scopes | Remove fixed overhead without adding unverified caller-RAM clobbers; test event phase, aliases and live mutations |
| `$F02D` 1x1 | 2 clocks short: 194 SWK versus 196 authentic | Broader interrupt combinations |
| Reset/entry | Brick Blaster SWK and UMC at 30,239,372 master clocks with matching sample/tone/noise phase; Bit at 30,239,430 | Entry envelope differs; startup artwork and physical phase remain open |
| Brick Blaster excluding artwork | First IRQ drift advances to IRQ 257 in frame 117 (`$F027`, +6 clocks); audio remains frame 125, video frame 389 (1 pixel), frame-boundary VRAM frame 236 (3 bytes) | Next first drift is `$F027` IRQ 257; frame 389's compositor starts 32 clocks early, versus 160 previously |

#### Frame-389 causal checkpoint

| Measurement, master clocks unless noted | Before small-object correction | Current SWK | UMC |
| --- | ---: | ---: | ---: |
| Small-object consecutive row-write spacing | 30 | 38 | 38 |
| Plane-0 row-105 write, relative to the frame-387 `$F027` entry | 159,186 | 159,372 | 159,372 |
| Plane-1 row-106 write, same call | 159,954 | 160,086 | 160,086 |
| Absolute call-entry clock | 58,357,524 | 58,357,604 | 58,357,636 |
| Complete live call duration | 161,792 | 161,792 | 161,792 |
| Logo-neutralized matching video / frames 116-1,000 | 875/885 | 875/885 | Reference |
| Matching frame-boundary VRAM, same interval | 882/885 | 883/885 | Reference |

- Same UMC entry: current SWK and UMC produce the same frame 389; previous SWK differs.
- The uninterrupted SWK run now differs by one pixel at frame 389, versus five before background/
  source reordering; its compositor enters 32 clocks early, versus 160. Same-entry UMC-snapshot
  replay still matches. This does not justify a game-specific delay or changing the measured cadence.
- Next timing target: upstream IRQ acceptance inside runtime services and its propagation through
  `$F003`/`$F009`; a controlled counter-read probe matches UMC at clocks `6 + 16*n` for all three waits.
- The write-phase and event-order corrections do **not** complete the full-run frame-389 correction.
  The latest change improves video/VRAM matching counts from 874/881 to 875/883 of 885 frames,
  but frame 236's VRAM disagreement grows from one byte to three. Whole-call duration equality
  does not imply phase equality.

#### Runtime IRQ timing checkpoint

| Measurement, master clocks unless noted | Before IRQ correction | Current | UMC |
| --- | ---: | ---: | ---: |
| First `$F018`, call-relative IRQ acceptances | 12,160 / 44,932 / 77,702 / 110,470 / 143,246 | 12,160 / 44,928 / 77,702 / 110,470 / 143,240 | Same as current |
| Complete live `$F018` duration | 152,264 | 152,264 | 152,264 |
| First continuous IRQ difference | IRQ 249, frame 113 | IRQ 257, frame 117 | Reference |
| First remaining IRQ, post-entry clock | Not isolated | 8,422,076 | 8,422,070 |
| Exact acceptances, four high selectors x 221 deadlines | 321/884 | 337/884 | Reference |
| Exact acceptances, four-row/two-plane read probe | 733/2,551 | 729/2,551 | Reference |
| First continuous stereo difference | Sample 97,595, frame 125 | Unchanged | Reference |
| Continuous byte-FNV audio hash, 788,716 stereo samples | `E7ABF401` | `100C57CA` | `A5A77276` |
| Logo-neutralized video/VRAM matches, frames 116-1,000 | 874/881 of 885 | 875/883 of 885 | Reference |

- Pointer update: register increments replace four consecutive read-modify-write instructions;
  the measured complete-path budget and LCD write clocks are retained.
- Column reader: the fifth source fetch moves six clocks earlier; the other source-fetch phases,
  all eight LCD write phases, 32/34-clock write spacing and column duration are retained.
- Cleared captured `$F015` edge: second post-stream call enters at post-entry clock 8,319,950.
  Its IRQ becomes pending at call clock 3,810; both BIOSes now accept at 3,812, versus 3,814
  previously in SWK. The call still takes 19,734 clocks in both.
- Scope: three new synthetic regressions pass UMC/current SWK and reject previous SWK.
  The wider deadline counts explicitly **do not** establish a general IRQ phase match;
  the four-row probe loses four matches. No callback-mutation, NMI, physical-hardware or complete
  gameplay claim is added. Neither audio nor frame 389 is fixed by this checkpoint.

#### F015 fixed-budget redistribution

| Measurement | Before F015 correction | Current |
| --- | ---: | ---: |
| Captured IRQ acceptance, call-relative master clocks | 3,814 SWK / 3,812 UMC | 3,812 both |
| Complete live / masked call duration | 19,734 / 19,426 | Unchanged; both match UMC |
| Masked LCD-port lead over UMC, four Brick Blaster calls | 14-46 clocks | 6-38 clocks |
| Exact acceptances, five synthetic shapes / 5,839 deadlines | 1,252 | 1,549 |
| Ordinary / encoded-256-row focused regression edges | 3,814 / 10,004 | UMC's 3,812 / 10,002 |

- Four CPU cycles (eight master clocks) move from each return path to the common entry.
  Ordinary and encoded-256-row total durations, geometry, source reads and retained state are preserved.
- Matrix shapes: 1x16, 14x16, crossing 2x16, crossing 1x256 and crossing 4x8. The aggregate
  improves by 297 matches; the 2x16 and 4x8 shapes lose 33 and four matches respectively.
  This is a captured-edge correction and broader aggregate improvement, **not** general IRQ equivalence.
- Subsequent F027 corrections below clear IRQs 255/256. Next target: IRQ 257, six clocks late.
  First audio/video/VRAM difference frames remain unchanged; frame 389's entry deficit is now
  32 clocks and its pixel disagreement is one.

#### F027 selector-capture redistribution

| Measurement, call-relative master clocks unless noted | Before | Current | UMC |
| --- | ---: | ---: | ---: |
| IRQ 255 / 256 / 257 / 258 | 848 / 33,616 / 66,388 / 99,162 | 842 / 33,614 / 66,388 / 99,162 | 842 / 33,614 / 66,382 / 99,152 |
| Complete live / masked duration | 121,284 / 120,052 | Unchanged | Same |
| First selector high-address write | 282 | 260 | 226 |
| Final selector low-address write | 1,162 | 1,016 | 694 |
| First redraw VRAM-data write | 1,472 | 1,328 | 934 |
| Exact acceptances, four shapes / 4,800 deadlines | 1,405 | 1,416 | Reference |

- Large redraw uses Y as the capture-row cursor rather than repeated scratch-memory increments;
  72 saved CPU cycles move to its fixed return budget. Output-only row preparation follows capture.
- Column-major selector values, LCD event order/values, total duration and checked return state
  are preserved in all 674 masked/live replays of 142 no-input and 195 controller-cycle UMC
  snapshots. Small-redraw and object paths retain their placement and measured cadence.
- Two synthetic geometries, each with C/V clear and set and D clear, pass UMC/current SWK and
  reject previous SWK. They cover first/last large-record positions, wrapped destination coordinates,
  a source-page crossing, one IRQ/counter update, expected VRAM, duration and retained state.
- Wider probe: every two-clock deadline from 2 through 2,400; records 0/7 at ordinary/wrapped
  coordinates. Ordinary shapes lose 34/31 matches; wrapped/crossing shapes gain 49/27.
  The small aggregate gain does **not** establish general IRQ phase accuracy.
- The selector-only probe predates the object-order correction below. Its four redraw-only
  geometries and the corrected IRQ-255 boundary remain covered; it does not measure object shifts.

#### F027 background/source ordering and IRQ 256

| First-call measurement, masked master clocks unless noted | Before | Current | UMC |
| --- | ---: | ---: | ---: |
| IRQ 256 acceptance, live call-relative | 33,616 | 33,614 | 33,614 |
| First object background-capture control write | 33,518 | 14,572 | 14,486 |
| Source reads completed at that write | 272 | 208 | 208 |
| Complete live / masked duration | 121,284 / 120,052 | Unchanged | Same |
| Exact acceptances, six object shapes / 6,921 deadlines | 2,319 | 2,302 | Reference |

- Objects capture background before fetching/shifting source pixels. The helper's 15 CPU-cycle
  control-flow cost replaces 15 fixed-delay cycles in each large-zero, large-shifted and small
  path. A two-cycle per-shift delay moves ahead of the large shift loop, preserving its total cost.
- Existing composite/writer and later service placement, masked write clocks, row cadence,
  ordered LCD values, returned state and complete durations are preserved in the tested scopes.
- Four new synthetic cases pass UMC/current SWK and reject previous SWK: two large-object
  geometries x two C/V statuses, D clear; require background-before-source buffer updates,
  exact IRQ acceptance, modeled VRAM, duration, counters, registers/status and balanced stack.
- Wider deadline matches gain 22/41/10 in three shapes and lose 18/32/40 in three others.
  This is a captured-edge and measured event-order correction, **not** general IRQ equivalence.
- Remaining: IRQs 257/258 are 6/10 clocks late; the large object's later control write still
  follows source/composite work rather than preceding it (first-call event 449 is 22,630 clocks late).
  The reader adds one temporary two-byte stack frame; exact stack footprint, arbitrary callback
  mutation, NMI and D-set behavior remain outside the checked contract.

### Validation matrix

| Area | Synthetic/corpus scope | Result |
| --- | --- | --- |
| Reset/protection/IRQ/NMI | Boot, rejected boot, counter carry, gated callbacks, unsupported traps | Pass within purpose-written synthetic boundary |
| Glyph, stream and fill services | 256 selectors, ordered pairs, 256-tile/column/row, wrapped stack/stream and plane shapes | Pass where listed in the function table |
| `$F015` IRQ timing | Two synthetic geometries x two D/V statuses; five-shape/5,839-deadline probe; four authentic calls in 16 masked/live/entry-lag replays | Focused regressions pass UMC/current SWK and reject previous SWK; replay durations, ordered LCD values and final VRAM match; broader phase remains partial |
| `$F018` | 1,373 boundary/layout, 1,280 live-status, 131,072 flag cases | All matched non-timing behavior and duration |
| `$F027` | Synthetic selector/redraw/object matrix plus authentic-snapshot replays | Masked replay duration exact in the listed scopes |
| `$F027` IRQ timing | Redraw/object focused regressions; retained four-shape selector and new six-shape/6,921-deadline object probes; 674 masked/live authentic replays | Focused regressions pass UMC/current SWK and reject previous SWK; IRQs 255/256 cleared, IRQ 257 remains +6 clocks; general phase partial |
| Three-BIOS campaigns | Cube Up no-input, Start, menu and controller-cycle 1,000-frame runs | Same per-slot calls; input-driven frame-1,000 video/VRAM endpoint hashes matched |
| Cartridge sweep | 62 titles, 100 post-entry frames, no input | 59 nonblank, all reached entry, no unsupported trap |
| Interactive Cube Up | Qualitative rebuilt-core RetroArch run | Gameplay began; 12-minute 36-second session showed plausible score/piece behavior with no reported halt; no complete-playthrough or intermediate-frame claim |
| Physical/link/playthrough | Not covered | Open |

## Entry-VRAM perturbation result

The exact authentic startup image is not required for measured execution and final-video behavior
over the tested 1,000-frame windows. A controlled experiment replaced only the 16 KiB VRAM contents
at `$6020`, preserving CPU, RAM, LCD state and phase, mapper, interrupts, audio, peripherals, and
every other entry field.

Five entry policies were tested for 1,000 frames across the 62-cartridge corpus and both BIOS
revisions:
authentic contents, all zeroes, all `$FF`, alternating plane-oriented bytes, and a deterministic
address-derived pattern. Authentic and cleared runs were also compared with all buttons held.

| Comparison | Cases | Execution differences | Final-video differences | Final-VRAM differences |
| --- | ---: | ---: | ---: | ---: |
| Authentic versus cleared, no input | 124 | 0 | 0 | 0 |
| Authentic versus cleared, all buttons held | 124 | 0 | 0 | 0 |
| All five patterns, no input | 124 | 14 (7 titles under both BIOSes) | 4 (2 titles under both BIOSes) | 124 |

“Execution” compares final CPU/RAM/mapper/LCD-address state, audio and peripheral activity, controller
behavior, and relevant counters while deliberately excluding video and VRAM hashes. Clearing VRAM
produced no measured execution, final-video, or final-VRAM hash differences in either input condition.
The no-input matrix was repeated after an earlier report of eight final-VRAM differences; that
count could not be reproduced, and the original temporary reports are no longer available to
resolve the discrepancy. Hash equality at frame 1,000 does not imply identical entry VRAM or
intermediate displays.

The broader perturbations establish an important limit. Sixteen titles in the unattended run made
CPU VRAM reads before writing every byte they read; input-driven coverage found fifteen such titles.
Some read thousands of bytes, and Insect War read 12,800 distinct bytes before writing them. Arbitrary
garbage is therefore unsafe: nonzero patterns changed execution in Dinosaur Park, Galaxy Invaders,
Kill Shot, Mars Voyage, The Golden Pyramid, Tornado, and Witty Apee, while Galaxy Invaders and Tornado
also retained a different final displayed frame.

The supported replacement policy is consequently **clear VRAM**, not “VRAM contents do not matter.”
The authentic logo/image bytes may be omitted without copying or reconstructing them. This conclusion
applies to the current catalog and exercised paths; later gameplay or unknown cartridges could still
impose additional initialized-state requirements, but the exact authentic image is no longer a
blocker for clean-room replacement work.

## Entry-RAM perturbation result

Entry RAM cannot be replaced with a blanket fill. Zeroing or filling it with `$FF` changed 114 or
110 of 124 executions. The page, byte, inverse, and phase matrices are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md).

That analysis identifies a tested initialization policy: fill the 1 KiB WRAM with `$FF`, clear
`$000-$01F`, establish `$004=$47`, `$005-$00A=$FF`, `$000C=$01`, the periodic-IRQ counter and
nonzero `$F030` state, and set `$021=$00`. Using the authentic observed counter and LFSR phases,
this independently constructed RAM matched the authentic-entry execution signature, final video,
and final VRAM in all 124 no-input cases and all 124 all-buttons-held cases over 1,000 frames.
Whole-RAM hashes are deliberately excluded. Combining this RAM policy with cleared VRAM likewise
matched the measured execution signature and final video/VRAM hashes in both schedules.

For authentic-BIOS use, preserve WRAM; for a replacement, initialize state deliberately rather than
copy a captured RAM image. This candidate is tested sufficiency, not proof of all later gameplay
paths, a physical power-on guarantee, or a complete BIOS-free boot contract: all other machine
state and the resident BIOS remain authentic in these experiments. `$021` is BIOS-initialized in
all cases; `$022` instead retains the emulator's `$FF` reset fill. They are horizontal and vertical
position inputs in selected `$F027` contexts. Clearing `$022` changed Galaxy Invaders under both
BIOSes and input schedules, including final video and VRAM hashes; retaining `$FF` is a tested
compatibility policy, not measured physical power-on behavior. Targeted perturbations also found
effects from clearing `$00CE` in 13 titles and `$021F` in two titles. Neither byte is accessed
before entry in the 124 tested cases, so both
retain the emulator's `$FF` reset fill rather than a BIOS-written value. Cartridge IRQ traces
identify countdown-like use of `$00CE`, but the software purposes and physical power-on values
remain unresolved. Preserving that reset-fill policy is a compatibility choice, not a measured
hardware requirement. See
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md) for scope and limits.

## What should not be copied

The sweep is useful as a behavioral oracle, not as replacement payload data. The project should not:

- Embed the invariant authentic RAM image as an initialization template.
- Embed or reconstruct the authentic VRAM/logo image.
- Ship captured `entry.state` or `entry.ram` artifacts.
- Translate the authentic BIOS instruction sequence into source-like replacement code.
- Treat opaque firmware data or incidental working bytes as required without perturbation evidence.

An independently authored implementation should initialize named functional state, calculate
cartridge-derived values, and generate any presentation assets independently. This preserves a clear
line between compatibility behavior and firmware expression.

## Validation required before removing the BIOS requirement

The following work remains necessary:

1. Determine register, flag, RAM, and hardware semantics for the 18 executed service-table slots
   identified in [`BIOS_RUNTIME_API_ANALYSIS.md`](BIOS_RUNTIME_API_ANALYSIS.md).
2. Extend runtime coverage beyond the unattended 1,000-frame baseline with representative gameplay
   and link activity.
3. ~~Test deliberately different valid IRQ-counter and LFSR phases.~~ Complete: alternative phases
   boot, but carry-path timing and direct cartridge consumers make them observably nonequivalent.
4. ~~Test a clean RAM policy while preserving only documented callback/checksum state.~~ Complete:
   blanket fills and callback/checksum-only initialization are insufficient across the corpus.
5. ~~Test clearing or independently drawing VRAM instead of inheriting authentic startup graphics.~~
   Complete: cleared VRAM matches the measured execution signature and final video/VRAM hashes
   across the unattended and automated-input matrices; arbitrary nonzero contents are unsafe.
6. Validate the replacement against the selected UMC entry phase across the complete corpus,
   including LCD, AY and audio-sample state.
7. Verify reset, save-state, NMI, IRQ, UART, and frontend intro-skip behavior under replacement boot.
8. Keep replacement-firmware tests purpose-written and free of authentic byte sequences or assets.

Until post-entry BIOS calls and state dependencies are mapped, authentic BIOS support should remain
the default and a replacement should be experimental rather than described as drop-in equivalent.

## Evidence and limits

The exact local captures are gitignored and intentionally not distributable. Public conclusions were
derived from equality comparisons, field relationships, hashes, controlled execution, and the
project's independently authored save-state representation. Hash equality was supplemented by direct
byte comparison for RAM and serialized VRAM regions.

This analysis establishes the state produced by the current Superwhizkid model at one instruction
boundary. It is not a physical hardware trace, does not prove that every invariant byte matters, and
does not establish exact within-instruction bus timing. The publication boundary follows
[`BIOS_BOOT_BEHAVIOR.md`](BIOS_BOOT_BEHAVIOR.md) and
[`BIOS_DIFFERENCE_ANALYSIS.md`](BIOS_DIFFERENCE_ANALYSIS.md).

Historical implementation attempts, rejected timings, frame matrices and trial-specific numerical
data are recorded in
[`OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md`](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md). Per-service runtime
contracts and evidence remain in [`BIOS_RUNTIME_API_ANALYSIS.md`](BIOS_RUNTIME_API_ANALYSIS.md).

