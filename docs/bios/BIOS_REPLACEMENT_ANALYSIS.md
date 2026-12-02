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
| `$F00F` fixed clear | Exact controlled | 775 VRAM writes, 829 LCD writes and 15,930 master clocks |
| `$F012` glyph run | Exact tested duration; phase partial | Exact tested selector, crossing, width and first Brick Blaster live call; LCD-write timestamps and wider callback contexts remain open |
| `$F015` bitmap copy | Exact tested durations; partial IRQ/write phase | 1x256-4x256 durations 19,822/39,410/58,998/78,586; Brick Blaster IRQ 254 matches UMC at call clock 3,812; broader IRQ phase and nonzero-height source wraps remain open |
| `$F018` pair stream | Exact tested duration; partial IRQ/write phase | Exact in 1,373 boundary/layout, 1,280 live-status and 131,072 decimal/flag cases; all five IRQs in Brick Blaster's first call match UMC; broader event phase remains open |
| `$F01B` row stream | Exact tested | Brick Blaster LCD timestamps, duration, ports, registers and peripherals match; 1,200 synthetic cases pass |
| `$F01E` two-pass tile stream | Matching tested timing shape; fixed overhead | 26 clocks long in 838 boundary, 1,280 entry-status, 1,024 transparent/flag cases and 78 masked calls across four titles; event phase and callback mutation remain open |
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
| Startup boot timing/audio | Open | Entry master-clock phase is preserved against the previous SWK build; continuous UMC audio comparison predates the startup-art change |
| Broad cartridge validation | In progress | All 62 cartridges completed 1,000 unattended frames under current SWK; the previous build failed in Dinosaur Park. Endpoint timing and audio differences remain |
| Complete gameplay/link | Open | Cube Up qualitative gameplay run; no complete playthrough or live link/network validation |

### UMC versus SWK: 62-cartridge input comparison

The following numerical comparison uses the current firmware at commit `3588468` and the same
emulator core for both BIOSes. Each cartridge independently boots to `$6020`, then runs for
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
“First match” is the first matching frame, “next diff” is the first differing frame after it,
and “equal” counts all matching frames out of 1,000. In each equal cell the number in parentheses
is a separate `$F000`-controlled run: both machines zero that service's VRAM data bytes after each
writing instruction, before advancing device clocks; interrupt-handler writes are unchanged. The
controlled run does not normalize boot artwork or entry phase, and altered VRAM can itself change
execution. It is a counterfactual, not a measure of correctness or proof that remaining differences
are unintentional. The other columns describe the raw run. “Max pixels” gives the largest
differing-pixel count and its first frame; “max VRAM” is the largest number of differing VRAM
bytes. Both maxima exclude frame 1; the other metrics include it. A dash means no such frame or
no maximum is available (as in a one-frame run). Pressed reads are controller reads while any
button is held, shown as UMC/SWK. These scripted inputs are not complete gameplay or physical-hardware
validation.

| Cartridge | First LCD match | Next LCD diff | First VRAM match | Next VRAM diff | LCD equal (F000) | VRAM equal (F000) | Max pixels (frame) | Max VRAM bytes | Pressed reads UMC/SWK |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) | 2 | 5 | 332 | 340 | 674 (996) | 668 (992) | 126 (6) | 698 | 165328/165323 |
| Bao Qing Tian | 2 | 6 | 9 | 40 | 980 (980) | 975 (975) | 384 (741) | 698 | 551/552 |
| Baseball | 2 | 8 | 6 | 7 | 768 (768) | 746 (746) | 1101 (702) | 698 | 82/82 |
| Basketball | 2 | 17 | 5 | 17 | 855 (855) | 786 (786) | 1400 (715) | 698 | 79149/79085 |
| Bomb Blaster (Alt) | 2 | 7 | 7 | 8 | 166 (843) | 161 (829) | 320 (795) | 698 | 55/55 |
| Bomb Blaster | 2 | 7 | 7 | 8 | 166 (844) | 161 (829) | 319 (809) | 698 | 55/55 |
| Boom | 2 | 5 | 5 | 6 | 859 (859) | 629 (629) | 114 (596) | 698 | 20/20 |
| Box Forum | 2 | 35 | 5 | 44 | 967 (967) | 974 (974) | 104 (717) | 698 | 35/35 |
| Brick Blaster | 2 | 116 | 5 | 114 | 716 (980) | 717 (983) | 123 (116) | 698 | 49/49 |
| Cosmic Fighter | 2 | 13 | 7 | 10 | 935 (935) | 923 (923) | 182 (337) | 698 | 3030/3028 |
| Cube Up | 2 | 6 | 326 | — | 681 (994) | 675 (989) | 123 (9) | 698 | 27/27 |
| Devil Castle | 2 | 7 | 6 | 7 | 892 (892) | 879 (879) | 377 (875) | 698 | 50/50 |
| Dino Ball | 2 | 45 | 5 | 44 | 980 (980) | 982 (982) | 281 (318) | 687 | 8/8 |
| Dino Bibo | 2 | 9 | 5 | 324 | 905 (905) | 941 (941) | 1005 (710) | 698 | 712/713 |
| Dinosaur Park | 2 | 22 | 5 | 13 | 878 (878) | 749 (749) | 1080 (334) | 698 | 32/32 |
| Enchanted Bricks | 2 | 8 | 6 | 8 | 239 (969) | 235 (980) | 139 (317) | 698 | 17/17 |
| Famous 7 | 553 | 563 | 555 | 562 | 446 (446) | 442 (442) | 1347 (2) | 698 | 16596/16595 |
| Fantasy Travel | 2 | 13 | 5 | 11 | 820 (820) | 957 (957) | 295 (388) | 698 | 5/5 |
| Fist of Thunder | 2 | 13 | 6 | 84 | 986 (986) | 971 (971) | 95 (56) | 698 | 197753/197761 |
| Flipuzzle | 2 | 5 | 6 | 195 | 960 (960) | 957 (957) | 886 (5) | 671 | 45/45 |
| Flying Goblin | 2 | 5 | 6 | 23 | 984 (984) | 977 (977) | 913 (23) | 683 | 208063/208082 |
| Fortress of Fierceness | 2 | 5 | 7 | 249 | 961 (961) | 969 (969) | 1288 (944) | 698 | 25/25 |
| Fortune 'n Luck | 2 | 6 | 9 | 17 | 958 (958) | 956 (956) | 444 (9) | 698 | 517/513 |
| Further Adventures of Hannibal The Cat | 2 | 6 | 9 | 44 | 966 (966) | 952 (952) | 606 (723) | 698 | 542/540 |
| GP Race | 2 | 6 | 5 | 6 | 978 (978) | 966 (966) | 368 (709) | 698 | 9131/9161 |
| Galaxy Invaders | 7 | 11 | 11 | 21 | 830 (830) | 858 (858) | 560 (347) | 698 | 34/34 |
| Hot Hero | 2 | 6 | 15 | 22 | 952 (952) | 931 (931) | 310 (328) | 698 | 542/545 |
| Incantational Couple | 2 | 8 | 5 | 6 | 942 (942) | 956 (956) | 342 (55) | 698 | 23/23 |
| Insect War | 90 | 93 | 88 | 89 | 723 (723) | 739 (739) | 1783 (78) | 724 | 537/538 |
| Jewelriss | 2 | 17 | 5 | 13 | 963 (963) | 967 (967) | 390 (741) | 693 | 68068/68130 |
| Kiki Inland | 2 | 6 | 6 | 44 | 929 (929) | 909 (909) | 520 (499) | 698 | 3539/3545 |
| Kill Shot | 2 | 9 | 5 | 9 | 984 (984) | 984 (984) | 288 (9) | 698 | 297933/297997 |
| Kung-Fu Fighter | 2 | 10 | 5 | 9 | 958 (958) | 950 (950) | 502 (618) | 695 | 26/26 |
| Legend of Dragon Knight | 2 | 19 | 173 | 174 | 756 (756) | 737 (737) | 576 (778) | 698 | 1/1 |
| Magic Jigsaw | 2 | 10 | 5 | 8 | 911 (911) | 952 (952) | 628 (321) | 698 | 52864/53170 |
| Marauder | 2 | 5 | 6 | 8 | 922 (922) | 924 (924) | 1883 (708) | 687 | 3/3 |
| Mars Voyage | 2 | 5 | 6 | 8 | 781 (781) | 858 (858) | 187 (163) | 698 | 45/44 |
| Mighty Boxer | 2 | 5 | 6 | 70 | 882 (882) | 921 (921) | 773 (571) | 698 | 43332/43333 |
| Mighty Tank | 2 | 7 | 5 | 31 | 969 (973) | 973 (978) | 123 (343) | 698 | 163713/163714 |
| Mini Golf | 2 | 65 | 5 | 61 | 970 (970) | 969 (969) | 305 (316) | 679 | 185688/185764 |
| Money Maze | 2 | 12 | 5 | 10 | 975 (975) | 962 (962) | 339 (331) | 698 | 47/46 |
| Monster Pitfall | 2 | 6 | 9 | 10 | 967 (967) | 972 (972) | 120 (391) | 695 | 40/40 |
| Myth of Asamia | 2 | 7 | 6 | 7 | 900 (900) | 929 (929) | 67 (537) | 698 | 42/42 |
| Nightmare of Santa Claus | 2 | 502 | 5 | 7 | 973 (973) | 978 (978) | 23 (951) | 698 | 8/8 |
| One Million Whys | 553 | 560 | 555 | 559 | 434 (434) | 432 (432) | 1347 (2) | 698 | 195548/195622 |
| Pharaoh Revenger | 2 | 13 | 6 | 320 | 966 (966) | 983 (983) | 1168 (383) | 679 | 195573/195859 |
| Pipemania | 2 | 6 | 5 | 6 | 887 (887) | 893 (893) | 647 (770) | 683 | 138154/138229 |
| Punk Boy | 4 | 12 | 4 | 11 | 925 (925) | 919 (919) | 1298 (2) | 349 | 61/61 |
| QuizFighter | 553 | 560 | 555 | 559 | 250 (250) | 206 (206) | 1327 (2) | 698 | 23/23 |
| Riddle of the Ancient Tomb | 2 | 6 | 10 | 88 | 947 (947) | 850 (850) | 584 (419) | 698 | 557/556 |
| Robin Hood | 2 | 12 | 5 | 12 | 874 (874) | 828 (828) | 175 (762) | 698 | 217/216 |
| Snowman Legend | 2 | 6 | 7 | 391 | 955 (955) | 964 (964) | 281 (390) | 698 | 24716/24715 |
| Tennis | 2 | 39 | 5 | 7 | 975 (975) | 986 (986) | 16 (48) | 698 | 275503/275504 |
| The Golden Pyramid | 2 | 6 | 8 | 9 | 970 (970) | 969 (969) | 98 (7) | 698 | 542/543 |
| Time Warrior | 2 | 7 | 6 | 7 | 606 (974) | 600 (971) | 229 (326) | 691 | 173214/173207 |
| Tornado | 2 | 7 | 5 | 6 | 972 (972) | 965 (965) | 96 (7) | 698 | 12/12 |
| Tough Guy | 2 | 6 | 10 | 324 | 976 (976) | 962 (962) | 264 (324) | 698 | 88/88 |
| Treasure Hunter | 2 | 163 | 5 | 708 | 975 (975) | 981 (981) | 31 (712) | 698 | 62/62 |
| Vindicators | 2 | 7 | 7 | 31 | 606 (968) | 612 (975) | 123 (343) | 698 | 34/34 |
| Volcano Panic | 2 | 20 | 5 | 9 | 908 (908) | 883 (883) | 356 (271) | 698 | 8/8 |
| Witty Apee | 2 | 11 | 5 | 18 | 792 (939) | 824 (974) | 137 (172) | 698 | 54079/54078 |
| World Cup Soccer | 2 | 5 | 7 | 714 | 972 (972) | 988 (988) | 568 (714) | 698 | 223528/224048 |

Across 62,000 sampled frames, 51,997 LCD frames and 51,662 VRAM frames matched in the raw runs;
the controlled runs matched 55,862 and 55,536 respectively. All 62
cartridges had matching LCD and VRAM frames; all 62 later diverged in LCD, and 61 later diverged
in VRAM. A [Bomb Blaster investigation](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#bomb-blaster-display-comparison-diagnosis)
found that the different BIOS marks dominate its raw mismatch count, with additional phase-sensitive
transient differences.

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
| `$F015` IRQ phase | Captured call accepts at 3,812 UMC/SWK; 19,734/19,426-clock live/masked duration; 1,549/5,839 deadline matches | Absolute LCD writes 6-38 clocks early in masked Brick Blaster replays; general IRQ phase is not exact |
| `$F018` | Exact 1,373 boundary, 1,280 live-status and 131,072 flag matrices; first Brick Blaster call's five IRQs and 152,264-clock duration match | General IRQ/event phase is not exact; wider deadline probes retain mismatches and some regressions |
| `$F027` replay | 142 no-input and 195 controller-cycle UMC Brick Blaster snapshots match masked/live durations, ordered LCD values, VRAM and checked non-stack state; captured-frame mismatches: 1 masked/2 live no-input, 0/0 controller-cycle | Event phase/order, stack footprint, callback/NMI, alias and decimal edges; Cube Up validation is not current |
| `$F027` IRQ phase | 121,284/120,052-clock live/masked first-call duration; capture-window probe matches 5,636/10,508 deadlines | IRQ 256 is four clocks late; exact capture bus cadence does not establish exact intervening instruction/IRQ boundaries |
| `$F027` background capture | Four ordinary/wrapped large/small shapes match every high/low write, VRAM read and buffer-store timestamp; first masked Brick Blaster capture and following control also match | IRQ boundaries and subsequent source/composite scheduling remain partial; arbitrary callbacks, NMI and aliases remain open |
| `$F027` composite phase | Descending buffer order and 30-clock plane-pair separation; large-object pair cadence matches UMC at 90 clocks | Small-object pair cadence is 90 SWK / 92 UMC; general callback, alias and stack behavior remains open |
| `$F01E` | Constant +26 clocks in the tested synthetic and 78-call corpus scopes | Remove remaining fixed overhead without adding unverified caller-RAM clobbers; test event phase, aliases and live mutations |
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
| First large-object source read / first buffer store | 9,878 / 9,892 | 9,632 / 9,642 |
| Large-object source read spacing / tile transition | 56 / 460 | 52 / 422 |
| First small-object source read / first buffer store | 6,978 / 6,988 | 6,862 / 6,872 |
| Large-object composite pair spacing | 90 | 90 |
| Small-object composite pair spacing | 90 | 92 |

- Background capture precedes object-source fetches/shifts. Large objects rewrite control 148 clocks
  after the final captured buffer store, before source reads; the next control precedes output.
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
3. Investigate remaining F027 and F00F event/IRQ phase differences when tied to an observed
   compatibility issue; preserve the established capture and duration contracts.
4. Validate record 7 across authentic snapshots and callback/IRQ mutation.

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

