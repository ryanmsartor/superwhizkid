# BIOS replacement strategy and implementation status

This document records current boot/replacement strategy, implementation status, validation boundaries,
deficiencies and next steps. Historical experiments, before/after comparisons and rejected approaches
belong in the [development log](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md), not this status document.
No authentic RAM/VRAM images, firmware bytes, startup graphics or BIOS snapshots are distributed.

## Entry-state reference

The reference boundary is `$6020`, before the first cartridge instruction. Coverage is 62 cartridges
under both authentic BIOS revisions: all 124 cases reach entry with paired RAM/VRAM equality,
matching CPU/non-phase configuration and zero mapper selections. Detailed RAM requirements are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md); methods and historical results are in the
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
In the previously measured Brick Blaster boot, SWK and UMC had the same entry sample phase, tone and noise
state, but not the same envelope state: SWK's register-13 clear restarts the envelope.
Compare continuous, sample-aligned audio streams as well as frame hashes; instruction-boundary
overshoot can split identical samples across different frames.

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
Replacement comparisons may use SWK and UMC alone; Bit results remain historical
evidence, not a proof that every untested behavior is identical. Matching entry master clocks alone
does not establish matching LCD, AY, or audio-sample state.

## Boot strategy

### Accelerated authentic boot

The intro-skip design is the lowest-risk accuracy path: run the selected authentic BIOS
without frontend presentation until it naturally reaches `$6020`. This preserves validation,
firmware working state, resident interrupt code, display/audio phase, and unknown side effects. The
entry contract supports `$6020` as the stop condition, not replacing execution with a copied template.

### Independently authored replacement firmware

The experimental resident firmware implements documented protection, header/checksum validation,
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

The startup mark uses 32 of the previously reserved 36 bytes at `$F823-$F846`. Three contiguous
bytes remain there after the rectangle timing correction, and one byte remains at `$FFF9`; the former
seven-byte alignment gap at `$F9F9-$F9FF` now holds a timing helper. Other padding may protect timing
or placement and is not automatically available.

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
| Reset and entry state | Implemented | Serial protection, identity/checksum, low-RAM policy, cleared VRAM with independent startup mark, silent AY entry, LCD state and `$6020` entry |
| Resident IRQ wrapper | Implemented | Periodic IRQ, `$00B/$00E-$011` counters, callback gating and `$6026` dispatch |
| Resident NMI wrapper | Implemented | `$4800` receive-byte copy, `$00A` result, `$6023` dispatch and in-flight receive-state save/resume |
| BRK/unsupported traps | Implemented | BRK and unsupported direct/absolute-JMP callback behavior with explicit `$F036/$F039/$F03C/$F03F` traps |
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
| `$F00F` fixed clear | Exact tested write order and duration | 775 VRAM writes, 838 ordered LCD writes and 15,930 master clocks |
| `$F012` glyph run | Exact tested duration; phase partial | Exact tested selector, crossing, width and first Brick Blaster live call; LCD-write timestamps and wider callback contexts remain open |
| `$F015` bitmap copy | Exact tested duration; ordinary write phase matched | 1x256-4x256 durations 19,822/39,410/58,998/78,586 remain exact. The first frame-22 LDK call now matches all 73 UMC LCD-write timestamps and its 2,994-clock duration while retaining ordered writes and final VRAM. Synthetic 2-column/16-row phase coverage holds all 73 writes at the UMC-derived cadence. A/N/Z/C remain observed residue, not a caller requirement. The encoded 256-row helper accepts the bounded synthetic IRQ two clocks earlier than UMC; broader source-wrap, IRQ and callback phase remain open |
| `$F018` pair stream | Exact tested duration and improved LCD phase | First Devil Castle and Brick Blaster call write timestamps are within eight clocks of UMC. All five IRQs in Brick Blaster's first call still match. Broader IRQ acceptance remains partial |
| `$F01B` row stream | Exact tested | Brick Blaster LCD timestamps, duration, ports, registers and peripherals match; 1,200 synthetic cases pass |
| `$F01E` two-pass tile stream | Exact tested duration and improved LCD phase | Address and data writes match UMC in the Insect War frame-502 replay. Tested matrices and callback cases retain A/X/Y/V/D/I. N/Z/C and final `$000-$003`/`$018-$01B` remain relaxed. Control and general live event timing remain partial |
| `$F021` literal row stream | Exact tested duration; IRQ phase partial | 320 synthetic streams and 27 authentic-entry calls per BIOS match UMC/Bit duration and checked output; callback and general IRQ contexts remain open |
| `$F024` record initialization | Exact controlled | 824 clocks and 32 `$FF` writes in D-clear synthetic calls; D-set/interrupt spans remain open |
| `$F027` compositor | Exact measured ordinary masked durations; partial IRQ/event phase | Brick Blaster first-call IRQs 255-258 match UMC at clocks 842/33,614/66,382/99,152; second-call IRQs 259/260 match at 10,022/42,790. Background high/low address writes are eight clocks apart. Record-7 size boundary remains open |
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
| Runtime IRQ acceptance | Partial | Before the startup-art change, first `$F018` matched all five IRQs, `$F015` IRQ 254 and `$F027` IRQ 255 matched; first drift was IRQ 256, frame 116: 8,389,302 UMC / 8,389,306 SWK post-entry clocks |
| `$F027` object record 7 | Fixed for controlled synthetic scope | Record 7 now uses the 16-row large-object model: 96 writes and 34,200 masked clocks in the focused shift-3 case; record 8 remains on the 8-row path |
| IRQ/NMI aliasing | Open | Arbitrary callback RAM/LCD/stream/scratch mutation, nested IRQ/NMI and physical timing are not modeled |
| Save/reset/UART lifecycle | Cleared emulator scope | Exact-size loads, failed-load immutability, reset clearing and paused `$6023` callback resume pass |
| Decimal/aliased sources | Open | D-set behavior and mutable I/O, scratch and stack aliases remain outside ordinary contracts |
| Startup presentation | Partial | Independently authored mark during boot and at entry; interactive validation and broad gameplay remain open |
| Startup boot timing/audio | Partial | Constant-time checksum aligns synthetic cartridge entry timing with UMC; continuous UMC audio comparison predates the startup-art change |
| Broad cartridge validation | In progress | All 62 cartridges completed 1,000 input-driven frames in a UMC/SWK comparison after the checksum timing change. Some per-game match counts decreased; endpoint timing and audio differences remain |
| Complete gameplay/link | Open | Cube Up qualitative gameplay run; no complete playthrough or live link/network validation |

### UMC versus SWK: 62-cartridge input comparison

The snapshot below uses the current experimental SWK firmware and the same emulator core for
both BIOSes. The SWK image's SHA-256 is
`d334008d194cfed83ab0a76f177d424779ffebe8c33c1d3ee675c45486218514`.
Each cartridge independently boots to `$6020`, then runs for
1,000 frame boundaries with the same `controller_cycle` input schedule. Frame 1 is the first
boundary after entry and can contain part of the boot display. The input masks are active-high:
Up/Down/Left/Right/A/B/Start/Select are `$01/$02/$04/$08/$10/$20/$40/$80`. The schedule is
`80:01:12,120:02:12,160:04:12,200:08:12,240:10:12,280:20:12,320:40:60,400:80:20,460:11:12,500:18:12,540:21:12,580:28:12,700:40:60,800:10:12,840:20:12`,
where each entry gives the first frame, hexadecimal mask and duration in frames.

LCD equality compares all 160x150 progressively rendered pixel values exactly; VRAM equality
compares all 16,384 bytes at the frame boundary. The raw comparison does not remove or normalize
startup artwork: the different authentic and SWK logos can cause initial and persistent differences.
In four sampled titles, the first boundary also retains already-rendered boot pixels: at entry
the authentic framebuffer has 1,225 nonblank pixels where SWK's framebuffer is blank. Suppressing
SWK's late VRAM-clear writes did not remove this mismatch; see the
[startup presentation investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#independently-authored-startup-presentation).
“First match” is the first matching frame, “next diff” is the first differing frame after it, and
“equal” counts all matching frames out of 1,000. Multi-value cells use an intentional line break:
raw equality is stacked above the parenthesized `$F000`-controlled count; maximum values are
stacked above their bracketed frame; and pressed reads are stacked as UMC above SWK.

The `$F000`-controlled run zeros that service's VRAM data bytes after each writing instruction in
both machines, before advancing device clocks; interrupt-handler writes are unchanged. It does not
normalize boot artwork or entry phase, and altered VRAM can itself change execution. It is a
counterfactual, not a correctness metric or proof that remaining differences are unintentional.

The other columns describe the raw run. LCD and VRAM maxima begin only after that channel's first
matching frame; a large startup-only difference therefore does not enter either maximum. The lower
line identifies the first frame at which the maximum occurred. A dash means that no match,
difference or later maximum frame was found; zero is a measured maximum with no later differing
frame. Pressed reads count controller reads while any button is held. These scripted inputs are
not complete gameplay or physical-hardware validation.

| Cartridge | First LCD match | Next LCD diff | First VRAM match | Next VRAM diff | LCD equal (F000) | VRAM equal (F000) | Max pixels [frame] | Max VRAM bytes [frame] | Pressed reads UMC/SWK |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) | 2 | 6 | 5 | 6 | 676<br>(999) | 670<br>(996) | 123<br>[6] | 64<br>[6] | 165328<br>165328 |
| Bao Qing Tian | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 551<br>551 |
| Baseball | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 82<br>82 |
| Basketball | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 79149<br>79149 |
| Bomb Blaster (Alt) | 2 | 8 | 5 | 8 | 168<br>(940) | 172<br>(951) | 171<br>[802] | 68<br>[765] | 55<br>55 |
| Bomb Blaster | 2 | 8 | 5 | 8 | 168<br>(940) | 172<br>(951) | 171<br>[802] | 68<br>[765] | 55<br>55 |
| Boom | 2 | 475 | 5 | 514 | 973<br>(973) | 975<br>(975) | 8<br>[971] | 1<br>[514] | 20<br>20 |
| Box Forum | 2 | 35 | 5 | 45 | 979<br>(979) | 988<br>(988) | 23<br>[67] | 7<br>[77] | 35<br>35 |
| Brick Blaster | 2 | 116 | 5 | 116 | 718<br>(982) | 719<br>(985) | 123<br>[116] | 64<br>[116] | 49<br>49 |
| Cosmic Fighter | 2 | 472 | 5 | 488 | 982<br>(982) | 987<br>(987) | 16<br>[595] | 6<br>[524] | 3030<br>3030 |
| Cube Up | 2 | 9 | 5 | 9 | 685<br>(998) | 679<br>(995) | 123<br>[9] | 64<br>[9] | 27<br>27 |
| Devil Castle | 2 | 396 | 5 | 10 | 932<br>(932) | 960<br>(960) | 22<br>[418] | 8<br>[892] | 50<br>50 |
| Dino Ball | 2 | 786 | 5 | — | 997<br>(997) | 996<br>(996) | 5<br>[959] | 0<br>— | 8<br>8 |
| Dino Bibo | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 712<br>712 |
| Dinosaur Park | 2 | 244 | 5 | 200 | 995<br>(995) | 967<br>(967) | 6<br>[497] | 2<br>[497] | 32<br>32 |
| Enchanted Bricks | 2 | 8 | 5 | 8 | 237<br>(965) | 237<br>(980) | 139<br>[161] | 71<br>[39] | 17<br>17 |
| Famous 7 | 553 | — | 555 | — | 448<br>(448) | 446<br>(446) | 0<br>— | 0<br>— | 16596<br>16596 |
| Fantasy Travel | 2 | — | 5 | 334 | 999<br>(999) | 995<br>(995) | 0<br>— | 1<br>[334] | 5<br>5 |
| Fist of Thunder | 2 | 731 | 5 | — | 997<br>(997) | 996<br>(996) | 3<br>[731] | 0<br>— | 197753<br>197753 |
| Flipuzzle | 2 | — | 5 | 452 | 999<br>(999) | 995<br>(995) | 0<br>— | 1<br>[452] | 45<br>45 |
| Flying Goblin | 2 | 49 | 5 | 70 | 991<br>(991) | 992<br>(992) | 241<br>[769] | 40<br>[769] | 208063<br>208082 |
| Fortress of Fierceness | 2 | 6 | 5 | — | 998<br>(998) | 996<br>(996) | 12<br>[6] | 0<br>— | 25<br>25 |
| Fortune 'n Luck | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 517<br>517 |
| Further Adventures of Hannibal The Cat | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 542<br>542 |
| GP Race | 2 | 6 | 5 | — | 998<br>(998) | 996<br>(996) | 5<br>[6] | 0<br>— | 9131<br>9131 |
| Galaxy Invaders | 7 | 22 | 10 | 61 | 935<br>(935) | 961<br>(961) | 23<br>[49] | 13<br>[130] | 34<br>34 |
| Hot Hero | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 542<br>542 |
| Incantational Couple | 2 | 157 | 5 | 155 | 986<br>(986) | 980<br>(980) | 20<br>[288] | 14<br>[602] | 23<br>23 |
| Insect War | 89 | — | 88 | — | 912<br>(912) | 913<br>(913) | 0<br>— | 0<br>— | 537<br>537 |
| Jewelriss | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 68068<br>68070 |
| Kiki Inland | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 3539<br>3539 |
| Kill Shot | 2 | 387 | 5 | 380 | 992<br>(992) | 986<br>(986) | 36<br>[409] | 12<br>[724] | 297933<br>297902 |
| Kung-Fu Fighter | 2 | 89 | 5 | 64 | 984<br>(984) | 987<br>(987) | 30<br>[611] | 8<br>[649] | 26<br>26 |
| Legend of Dragon Knight | 2 | 98 | 5 | 173 | 932<br>(932) | 943<br>(943) | 176<br>[778] | 19<br>[744] | 1<br>1 |
| Magic Jigsaw | 2 | 14 | 5 | 13 | 928<br>(928) | 978<br>(978) | 99<br>[321] | 9<br>[88] | 52864<br>52882 |
| Marauder | 2 | 23 | 5 | 35 | 964<br>(964) | 971<br>(971) | 150<br>[708] | 4<br>[711] | 3<br>3 |
| Mars Voyage | 2 | 70 | 5 | 330 | 975<br>(975) | 979<br>(979) | 54<br>[678] | 1<br>[330] | 45<br>45 |
| Mighty Boxer | 2 | 82 | 5 | 81 | 971<br>(971) | 979<br>(979) | 62<br>[503] | 2<br>[722] | 43332<br>43333 |
| Mighty Tank | 2 | 260 | 5 | 31 | 985<br>(989) | 977<br>(982) | 123<br>[343] | 66<br>[347] | 163713<br>163714 |
| Mini Golf | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 185688<br>185688 |
| Money Maze | 2 | 210 | 5 | 115 | 989<br>(989) | 985<br>(985) | 18<br>[264] | 8<br>[191] | 47<br>47 |
| Monster Pitfall | 2 | 198 | 5 | 209 | 993<br>(993) | 993<br>(993) | 10<br>[327] | 1<br>[209] | 40<br>40 |
| Myth of Asamia | 2 | 70 | 5 | 447 | 960<br>(960) | 968<br>(968) | 28<br>[447] | 8<br>[750] | 42<br>42 |
| Nightmare of Santa Claus | 2 | 618 | 5 | 650 | 975<br>(975) | 978<br>(978) | 19<br>[959] | 8<br>[650] | 8<br>8 |
| One Million Whys | 553 | 764 | 555 | 760 | 447<br>(447) | 445<br>(445) | 4<br>[764] | 1<br>[760] | 195548<br>195549 |
| Pharaoh Revenger | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 195573<br>195573 |
| Pipemania | 2 | 969 | 5 | — | 997<br>(997) | 996<br>(996) | 5<br>[996] | 0<br>— | 138154<br>138154 |
| Punk Boy | 4 | — | 4 | — | 997<br>(997) | 997<br>(997) | 0<br>— | 0<br>— | 61<br>61 |
| QuizFighter | 553 | 560 | 555 | 565 | 362<br>(362) | 376<br>(376) | 15<br>[566] | 1<br>[565] | 23<br>23 |
| Riddle of the Ancient Tomb | 2 | 96 | 5 | 95 | 996<br>(996) | 981<br>(981) | 3<br>[96] | 1<br>[95] | 557<br>557 |
| Robin Hood | 2 | — | 5 | 120 | 999<br>(999) | 994<br>(994) | 0<br>— | 10<br>[120] | 217<br>217 |
| Snowman Legend | 2 | 630 | 5 | 472 | 998<br>(998) | 991<br>(991) | 4<br>[630] | 5<br>[772] | 24716<br>24716 |
| Tennis | 2 | 48 | 5 | 324 | 965<br>(965) | 982<br>(982) | 16<br>[48] | 2<br>[713] | 275503<br>275509 |
| The Golden Pyramid | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 542<br>542 |
| Time Warrior | 2 | 227 | 5 | 332 | 626<br>(994) | 620<br>(991) | 123<br>[332] | 64<br>[332] | 173214<br>173214 |
| Tornado | 2 | 479 | 5 | 98 | 987<br>(987) | 974<br>(974) | 32<br>[557] | 2<br>[556] | 12<br>12 |
| Tough Guy | 2 | 124 | 5 | 9 | 997<br>(997) | 989<br>(989) | 4<br>[515] | 1<br>[9] | 88<br>88 |
| Treasure Hunter | 2 | 770 | 5 | 765 | 983<br>(983) | 983<br>(983) | 14<br>[824] | 12<br>[859] | 62<br>62 |
| Vindicators | 2 | 304 | 5 | 44 | 625<br>(987) | 627<br>(992) | 123<br>[343] | 64<br>[343] | 34<br>34 |
| Volcano Panic | 2 | 433 | 5 | 229 | 971<br>(971) | 966<br>(966) | 23<br>[806] | 9<br>[937] | 8<br>8 |
| Witty Apee | 2 | 11 | 5 | 23 | 789<br>(937) | 823<br>(972) | 123<br>[172] | 65<br>[172] | 54079<br>54079 |
| World Cup Soccer | 2 | — | 5 | — | 999<br>(999) | 996<br>(996) | 0<br>— | 0<br>— | 223528<br>223528 |

Across 62,000 sampled frames, 55,147 LCD frames and 55,208 VRAM frames matched in the raw runs.
The controlled runs matched 59,201 and 59,307 respectively. All 62 cartridges had matching LCD
and VRAM frames. After the first match, 43 later diverged in LCD and 41 in VRAM. A
[Bomb Blaster investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bomb-blaster-display-comparison-diagnosis)
found that the different BIOS marks dominate its raw mismatch count, with additional phase-sensitive
transient differences.

For Insect War, VRAM first matches at frame 88 and LCD pixels at frame 89 as its startup display is
replaced. Both stay matched through frame 1,000. The `$F01E` timing correction removes the former
frame-502 VRAM and frame-504 LCD splits during the scripted Right+A press. See the
[Insect War investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#insect-wars-late-initial-match-and-input-triggered-frame-split).

For Devil Castle, the `$F018` timing correction removes the frame-7 LCD split and moves the first
LCD difference to frame 396. It has 932 matching LCD frames and 960 matching VRAM frames. The
frame-10 `$F021` VRAM split and the maximum differences observed during `$F027` remain.
[Devil Castle investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#devil-castles-lcd-and-vram-split-frames).

To regenerate the table with the current source, build the experimental firmware and comparison
tool, then run the corpus driver. The directory must contain `gamate_bios_umc.bin` and the
cartridges; the driver prints Markdown to standard output and progress to standard error.

```sh
cmake -S . -B build-bios -DSUPERWHIZKID_EXPERIMENTAL_BIOS=ON
cmake --build build-bios --parallel --target gamate-experimental-bios gamatebioscompare
tools/gamate-bios-pair-sweep.sh path/to/cartridges build-bios/gamate_bios_swk.bin \
  1000 build-bios/gamatebioscompare > path/to/temporary/bios-pair-table.md
```

The driver compares all `.bin` files in the directory, excluding the named UMC, Bit and SWK BIOS
images and the supplied SWK image, and exits with an error if a cartridge fails or its display name
would duplicate another row. Its results contain numerical summaries only; it does not retain BIOS,
cartridge, RAM, VRAM or pixel data. Use temporary storage outside the repository for generated
reports. When replacing the table, update its firmware revision and scope as well.

### Numerical timing residuals

Continuous Brick Blaster measurements in this table predate the startup-art change; isolated
service measurements characterize their tested inputs rather than current gameplay.

| Target | Current result | Remaining |
| --- | --- | --- |
| `$F015` 256-row | Exact at 19,822/39,410/58,998/78,586 clocks for 1-4 columns | Nonzero-row repeated short-row wraps not classified by a fresh corpus |
| `$F015` IRQ phase | Captured ordinary call accepts at 3,812 UMC/SWK; 19,734/19,426-clock live/masked duration; the first frame-22 LDK call matches all 73 UMC write timestamps | The encoded 256-row helper is two clocks early at one bounded IRQ boundary; general source-wrap, IRQ and callback phase remain partial |
| `$F018` | Exact duration in 1,373 boundary, 1,280 live-status and 131,072 flag cases. All captured frames match in the first Devil Castle call replay. First Brick Blaster call's five IRQs and 152,264-clock duration match | First-plane data is four clocks late in sampled streams. Exact IRQ acceptance matches fall from 1,957 to 1,705 across 5,250 synthetic deadlines |
| `$F027` replay | 142 no-input and 195 controller-cycle UMC Brick Blaster snapshots match masked/live durations, ordered LCD values, VRAM and checked non-stack state; captured-frame mismatches: 1 masked/2 live no-input, 0/0 controller-cycle | Event phase/order, stack footprint, callback/NMI, alias and decimal edges; Cube Up validation is not current |
| `$F027` IRQ phase | 121,284/120,052-clock live/masked first-call duration; capture-window probe matches 5,636/10,508 deadlines | IRQ 256 is four clocks late; exact capture bus cadence does not establish exact intervening instruction/IRQ boundaries |
| `$F027` background capture | Four ordinary/wrapped large/small shapes match every high/low write, VRAM read and buffer-store timestamp; first masked Brick Blaster capture and following control also match | IRQ boundaries and subsequent source/composite scheduling remain partial; arbitrary callbacks, NMI and aliases remain open |
| `$F027` composite phase | Descending buffer order and 30-clock plane-pair separation; large-object pair cadence matches UMC at 90 clocks | Small-object pair cadence is 90 SWK / 92 UMC; general callback, alias and stack behavior remains open |
| `$F01E` | Exact duration in 838 boundary, 1,280 status and 1,024 flag cases. Address and data timestamps match in both Insect War replays and all 18 masked Time Warrior replays. Full corpus gains 50 LCD and 50 VRAM matches | LCD control remains 24 clocks early in Insect War. General live event and IRQ timing, callback mutation, aliases and NMI remain open |
| `$F021` | Zero duration residual in 320 synthetic streams and 27 masked/live authentic-entry calls per BIOS; no regression in a single-shape IRQ deadline grid | General IRQ/NMI, callback mutations and aliases remain open |
| `$F02A/$F02D` fill | Matched address/data-write timestamps in one captured Dinosaur Park shape; 1x1 and 2x3 synthetic IRQ output comparisons improve without regressions in the tested deadline grid | Control write remains four clocks early; arbitrary callbacks, NMI and general IRQ acceptance remain open |
| Reset/entry | Brick Blaster SWK and UMC at 30,239,372 master clocks with matching sample/tone/noise phase in the earlier measurement; Bit at 30,239,430 | Entry envelope differs; current audio phase and physical phase remain open |
| Brick Blaster excluding artwork, before startup art | First IRQ drift: IRQ 256 in frame 116 (+4 clocks); first audio/video/VRAM differences: frames 136/389/615 (video 5 pixels, VRAM 2 bytes) | Source/composite scheduling and general IRQ acceptance; frame 387's compositor starts 112 clocks early |

### Brick Blaster timing before the startup-art change

These results predate drawing the SWK mark at boot and have not been remeasured for the new build.
Scope: no input, 1,000 post-entry frames, UMC reference. Video/VRAM comparison neutralizes only
the differing `$F000` artwork positions in both in-memory machines.

| Measurement, master clocks unless noted | SWK | UMC |
| --- | ---: | ---: |
| First `$F018` call-relative IRQ acceptances | 12,160 / 44,928 / 77,702 / 110,470 / 143,240 | Same |
| Complete live first `$F018` duration | 152,264 | 152,264 |
| First `$F027` call-relative IRQ acceptances | 842 / 33,618 / 66,388 / 99,160 | 842 / 33,614 / 66,382 / 99,152 |
| Complete live / masked first `$F027` duration | 121,284 / 120,052 | Same |
| Second `$F027` IRQ-259 acceptance, call-relative / post-entry | 10,026 / 8,487,616 | 10,022 / 8,487,612 |
| Second `$F027` IRQ-260 acceptance, call-relative / post-entry | 42,796 / 8,520,386 | 42,790 / 8,520,380 |
| First continuous IRQ difference | IRQ 256, frame 116 | Reference |
| First differing IRQ, post-entry clock | 8,389,306 | 8,389,302 |
| First continuous stereo difference | Sample 106,420, frame 136 | Reference |
| Continuous byte-FNV audio hash, 788,716 stereo samples | `4B9E4FDA` | `A5A77276` |
| First logo-neutralized video / frame-boundary VRAM differences | Frame 389, 5 pixels / frame 615, 2 bytes | Reference |
| Matching video / VRAM frames, frames 116-1,000 | 875 / 883 of 885 | Reference |
| Frame-387 compositor absolute entry | 58,357,524 | 58,357,636 |
| Complete live frame-387 compositor duration | 161,792 | 161,792 |
| Small-object row-write spacing | 38 | 38 |
| Plane-0 row-105 / plane-1 row-106 writes, byte column 5, relative to that entry | 159,372 / 160,086 | Same |

- Same-entry UMC-snapshot replay produces the same frame 389; the uninterrupted SWK compositor
  enters 112 clocks early. Equal complete durations do not establish equal internal event phase.
- `$F003`, `$F006` and `$F009` controlled counter reads match at `6 + 16*n` clocks. Do not change
  their polling loops or add a game-specific delay to hide upstream IRQ drift.
- Audio entry envelope state and runtime IRQ/callback phase remain separate deficiencies.

### Current F027 event-phase deficiencies

First-call measurements below use masked IRQs and call-relative master clocks, except where noted.

Witty Apee is the next measured target. After correcting `$F00F`'s LCD write order, its 1,000-frame
UMC/SWK comparison remains at 2 LCD-matching frames before the next difference at frame 11, and 6
VRAM-matching frames before the next difference at frame 23. Same-entry replay of Witty's third
`$F027` call (frame 8) gives equal masked duration (138,014 clocks), ordered LCD values (1,912
events), and VRAM output, but not event phase: the first control write is at 164 SWK / 166 UMC, the
first selector high-address write at 260 / 226, the final selector low-address write at 1,016 / 694,
and the first redraw data write at 1,328 / 934. Selector rows are spaced 84 SWK / 50 UMC clocks.
This call also produces a captured-frame mismatch in the masked same-entry replay. These results
make the large-redraw selector traversal the next correction target; they do not yet prove that it
alone causes the uninterrupted frame-11 divergence.

The correction should reduce work inside the selector-row traversal and move any balancing work
after the redraw writes, preserving the call duration, selector order, source reads, scratch effects,
IRQ-visible boundaries, and callback behavior. Validate the Witty replay plus existing large/small,
wrapped, selector, and IRQ-phase matrices before attributing any frame-level improvement to it.
The first cursor-only rewrite is rejected: it improved row spacing and first-data timing but left the
earliest Witty divergence unchanged, worsened maximum pixel difference, and missed a tested IRQ
boundary by two master clocks. A paired 62-cartridge, 1,000-frame-per-title corpus comparison
confirmed mixed results: aggregate raw LCD matches fell by 5 frames (5 titles improved, 6 regressed),
while raw VRAM matches rose by 6 (9 improved, 3 regressed). Under the `$F000`-controlled comparison,
LCD matches fell by 6 and VRAM matches rose by 8. Maximum pixel difference increased by 16 in Devil
Castle and by 11 in Witty Apee; Witty's earliest LCD/VRAM divergences stayed at frames 11/23. The
two-clock IRQ miss and these cross-title tradeoffs reject this rewrite. Full per-title totals are in
the development log. A follow-up must correct first-address setup timing and pass the IRQ grid before
another corpus sweep.

| Event | SWK | UMC |
| --- | ---: | ---: |
| First redraw control write | 164 | 166 |
| First selector high-address write | 260 | 226 |
| Final selector low-address write | 1,016 | 694 |
| Selector row spacing | 84 | 50 |
| First redraw VRAM-data write | 1,328 | 934 |
| First object background-capture control write | 14,486 | 14,486 |
| Source reads completed at that control write | 208 | 208 |
| Object-background high-to-low address spacing | 8 | 8 |
| Large-object background row / first and second column-transition spacing, uninterrupted | 82 / 102 / 96 | Same |
| Small-object background row / column-transition spacing, uninterrupted | 74 / 94 | Same |
| Object-background plane transition | 146 | 146 |
| Post-capture large-object control write, event 449 | 22,676 | 22,676 |
| First large-object source read / first buffer store | 9,836 / 9,850 | 9,632 / 9,642 |
| Large-object source read spacing / tile transition | 52 / 456 | 52 / 422 |
| First large-object data write (ordinary synthetic case) | 20,864 | 20,862 |
| Large-object data write spacing within a column | 46 | 46 |
| Large-object output column transitions | 78 / 78 / 82 / 78 / 78 | 76 / 70 / 76 / 76 / 70 |
| First small-object source read / first buffer store | 6,978 / 6,988 | 6,862 / 6,872 |
| Large-object composite pair spacing | 90 | 90 |
| Small-object composite pair spacing | 90 | 92 |

- Background capture precedes object-source fetches/shifts. Large objects rewrite control 148 clocks
  after the final captured buffer store, before source reads; the next control precedes output.
- The large-object source and writer timing correction closes Magic Jigsaw's frame-13 VRAM and
  frame-14 LCD differences. Its 1,000-frame UMC/SWK controller-cycle run next differs at frames
  80 and 20, respectively. The later differences warrant separate traces. Prioritize the
  remaining redraw and tile transition timing when a continuous replay ties them to output.
- For selector `$80`, the 16×16 loader reads source-address blocks in the order base+`$00-$07`,
  base+`$10-$17`, base+`$08-$0F`, base+`$18-$1F`, then repeats for plane 1. This supports
  advancing the second tile of each block from the first rather than re-running complete tile
  selection at every eight-row boundary.
- The background reader and fixed-budget timing helper use temporary two-byte stack frames.
  Exact stack footprint, arbitrary callback mutation, NMI, D-set behavior and aliases remain outside
  the checked contract.
- Wider IRQ phase remains partial: `$F018` probes match 337/884 and 729/2,551 deadlines;
  the F027 capture-window probe matches 5,636/10,508. Earlier redraw/object-window results are
  historical, not a fresh validation of this change.
  Shape definitions, regressions, before/after data and rejected variants are in the development log.
- Space for the reader is reclaimed from `$F00F`'s fixed ready delay. Its 15,930-clock masked duration,
  hardware-write phase and checked IRQ-return ABI are preserved, but its IRQ acceptance is not:
  the tail-window probe matches 142/465 UMC deadlines. This is a documented layout tradeoff, not a
  claim of improved `$F00F` interrupt phase.

### Next steps

1. Validate startup presentation interactively and extend gameplay, callback/NMI, alias and cartridge
   coverage before claiming drop-in equivalence.
2. Recheck continuous audio/video comparisons after the startup-art change, separating visible
   compatibility issues from isolated timing differences.
3. Broaden `$F015` validation across source wraps, encoded 256-row IRQ boundaries, NMI and callback
   mutation while preserving its ordinary write-phase lock.
4. Investigate remaining F027 and F00F event/IRQ phase differences when tied to an observed
   compatibility issue; preserve the established capture and duration contracts.
5. Validate record 7 across authentic snapshots and callback/IRQ mutation.

### Validation matrix

| Area | Synthetic/corpus scope | Result |
| --- | --- | --- |
| Reset/protection/IRQ/NMI | Boot, rejected boot, counter carry, gated callbacks, unsupported traps | Pass within purpose-written synthetic boundary |
| Glyph, stream and fill services | 256 selectors, ordered pairs, 256-tile/column/row, wrapped stack/stream and plane shapes | Pass where listed in the function table |
| `$F015` IRQ timing | Two synthetic geometries x two D/V statuses; five-shape/5,839-deadline probe; four authentic calls in 16 masked/live/entry-lag replays | Focused regressions pass UMC/SWK; replay durations, ordered LCD values and final VRAM match; broader phase remains partial |
| `$F018` | 1,373 boundary/layout, 1,280 live-status, 131,072 flag cases | All matched non-timing behavior and duration |
| `$F027` | Synthetic selector/redraw/object matrix plus authentic-snapshot replays | Masked replay duration exact in the listed scopes |
| `$F027` IRQ/event timing | Three redraw and three object IRQ deadlines with two entry statuses; 256 complete captured-row sequences across four shapes; three composite-order cases; four-shape/10,508-deadline capture-window probe; 674 authentic replays | Focused regressions pass UMC/SWK; capture bus schedule exact in tested scope; historical first continuous IRQ difference was IRQ 256 (+4 clocks); general phase partial |
| `$F00F` layout dependency | Masked control/status matrix; four late IRQ deadlines with two entry statuses; 465-deadline tail grid | Duration, hardware phase and checked return ABI preserved; IRQ acceptance partial |
| Cube Up campaigns | Not current for the latest timing changes | Scripted/qualitative gameplay evidence is in the development log; complete gameplay remains unvalidated |
| Cartridge sweep | 62 titles, previous/current SWK, no input, 1,000-frame target | All 62 current runs completed; the previous build failed in Dinosaur Park. Among the 61 completed pairs, sampled frame-1000 video and VRAM differed only in Baseball; PC, RAM and sampled audio also changed in some titles |
| Physical/link/playthrough | Not covered | Open |

## Entry-memory policy

| Area | Current policy | Boundary |
| --- | --- | --- |
| Authentic boot | Preserve BIOS-produced WRAM/VRAM | Do not replace execution with a captured-state template |
| Replacement VRAM | Clear all 16 KiB, then draw the independent startup mark in both planes | Arbitrary nonzero contents are unsafe; the earlier cleared-VRAM experiments do not establish equivalence of the new mark |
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

1. Close remaining register, flag, RAM, event-phase and hardware-semantic gaps for the 18 service slots
   identified in [`BIOS_RUNTIME_API_ANALYSIS.md`](BIOS_RUNTIME_API_ANALYSIS.md).
2. Extend runtime coverage beyond the unattended 1,000-frame baseline with representative gameplay
   and link activity.
3. Validate the replacement against the selected UMC entry phase across the complete corpus,
   including LCD, AY and audio-sample state.
4. Extend reset, save-state, NMI, IRQ, UART and frontend intro-skip validation beyond controlled tests.
5. Keep replacement-firmware tests purpose-written and free of authentic byte sequences or assets.

Until these gaps are closed, authentic BIOS support remains the default and SWK remains experimental
rather than drop-in equivalent.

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

