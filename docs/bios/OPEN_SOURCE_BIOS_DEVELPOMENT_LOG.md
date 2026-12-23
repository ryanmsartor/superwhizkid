# Open-source BIOS development log

This log records the history, provenance, and validation of the replacement Gamate BIOS.
See the [replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md) for current status and the
[runtime API](BIOS_RUNTIME_API_ANALYSIS.md) for the cartridge-facing contract.

## Evidence and publication scope

- Replacement research uses authentic BIOSes as black-box execution references. Local BIOS and
  cartridge files stay read-only. The replacement and its synthetic fixtures are independently
  authored from observed behavior without disassembling or translating the authentic BIOS.
  Published evidence consists of derived observations such as addresses, timing,
  counts, hashes, and field relationships. Original code, bytes, graphics, audio, and captured
  memory or machine state stay out of published artifacts. Some experiments use private in-memory
  copies or local captures for controlled replay.
- Runtime timings and event offsets come from Superwhizkid's CPU and bus model. Unless a source
  is explicitly identified as a physical measurement, these offsets describe emulator execution
  at instruction boundaries. Matching total clocks or final state leaves the intervening events open.
- Results cover the stated BIOSes, inputs, frame windows, and observations. Matching snapshots
  describe the sampled boundaries. Scripted runs provide bounded compatibility coverage, and
  interactive sessions cover the play observed. Unless explicitly measured, continuous audio,
  complete playthroughs, and physical-device equivalence fall outside those results.
  Uninterrupted service timing excludes IRQ and NMI handler work. Live call totals can include
  effects from cartridge callbacks.

## Continuous audio and F024 boundary campaigns

These local emulator experiments compare UMC and the independently authored SWK firmware as
black boxes. SWK SHA-256 was
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`.
They do not establish physical timing or complete game compatibility. No original firmware,
cartridge, or audio data is retained in the reports.

The continuous-audio comparator collects 48 kHz stereo output from cartridge entry and aligns
samples across frame-buffer boundaries. It reports aggregate sample differences, first mismatch,
frame-buffer differences, nonzero samples, maximum amplitude delta and unmatched trailing samples.
A 1,000-frame Brick Blaster SWK-versus-SWK control compared 788,716 samples without a difference.
For 62 local cartridges, 2,000 frames each under both no input and the standard controller cycle
(whose final input occurs at frame 851) produced the aggregate results in the
[current analysis](BIOS_REPLACEMENT_ANALYSIS.md#continuous-post-entry-audio-comparison).
The first difference under each schedule was detected by frame 9 in GP Race. Identical continuous
streams can have different frame-buffer splits; for example Tornado without input had 56 unequal
frame buffers but no sample difference. Differences can reflect phase and are not proof of audible
or gameplay impact. Boot audio, longer play, and physical devices remain untested here.

The separate synthetic `$F024` matrix varies all six C/Z/I/D/V/N flags, three stack pointers,
two register sets, two initial RAM patterns, four IRQ deadlines (none, 100, 400 and 800 master
clocks), and four callback behaviors: disabled, return, increment a record field, and increment
unrelated RAM. It executes 12,288 paired calls, all of which returned. The SWK-versus-SWK control
matched all measured outputs. Of the UMC-versus-SWK calls, all 6,144 D-clear cases matched in
non-stack RAM, record fields, registers, duration and IRQ count; 2,304 accepted an IRQ. All 6,144
D-set cases differed in record fields, non-stack RAM, registers and duration; IRQ counts matched
in 5,376. These are bounded synthetic callback and interrupt cases, not arbitrary mutation, nested
interrupt, or physical-hardware coverage. The prior corpus observations did not identify D-set
`$F024` entries.

## Layout and padding inventory

The independently authored SWK source was assembled and linked without modification using `ca65`
and `ld65`. The resulting 4,096-byte image has SHA-256
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`, matching the current
comparison image in the [replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md). The linker map shows
`CODE` at `$F042-$F9B4`, the page-aligned compositor at `$FA00-$FE27`, and one linker gap at
`$FFF9`. The current 32-byte startup mark is `$F823-$F842`; `$F820-$F822` are preceding `.res`
padding, whereas `$F843-$F844` are the `$F01E` vector and `$F845` starts executable helper code.

The source-based inventory reports eight nonempty `.res` blocks totaling 17 bytes and 28 explicit
all-NOP `.repeat` blocks totaling 182 bytes, and 23 runs of consecutive standalone NOPs totaling
50 bytes. These numbers are *candidates*, not a byte budget:
repeated NOPs can be executed timing delays, `.res` blocks can protect page layout, and the tool
has not established reachability or timing. It omits isolated NOPs and other possible padding. For example,
`$F70F-$F712` follow an unconditional jump in the source, and `$F820-$F822` follow another; neither
observation proves that all possible control-flow or address consumers leave those bytes unused.
The two NOPs at `$F8D6-$F8D7` follow a return.

A candidate timing substitution is the 19-NOP run at `$F90F-$F921` in the `$F018` high-index
path. Three `JSR`/`RTS` pairs plus one NOP would use 10 instruction bytes and 38 CPU cycles,
compared with 19 bytes and 38 cycles for the run, assuming an existing suitable return target.
This is arithmetic only, not a tested optimization: stack writes, interrupt acceptance, branch
pages, downstream addresses, and LCD write timing must be checked. Fixed-size regions can turn
shrunk code into padding rather than freeing a contiguous asset area.

The inventory is reproducible with `python3 tools/gamate-bios-space-audit.py`; `--json` supplies
structured output. Its inputs are the project-owned firmware source and linker configuration,
not authentic BIOS content. This baseline includes no executed comparison or firmware change;
the standard full-corpus UMC sweep is required after any comparison-affecting firmware change.

## First layout-size candidate trials

Two independently authored substitutions for the 19-NOP `$F018` high-selector delay were tested
against the same SWK baseline. Each preserves its 38 CPU cycles without interrupts, but changes
instruction boundaries and stack activity. Both were rejected and the original firmware was restored.
All four comparisons below use the same rebuilt comparator and the full 62-cartridge corpus, 1,000
post-entry controller-cycle frames per cartridge. Reports remain temporary. UMC is the canonical
reference; the ROMs and authentic firmware were read only and the UMC binary was treated as a black box.

- The first trial replaced the 19 NOPs with three calls to the existing return helper and one NOP,
  producing a nine-byte layout-padding block. Its SHA-256 was
  `e728f7ef610e83c6309c4f19f3a235c8689b72998764d42b4ceb7b4dcc9992fe`. A focused selector-128,
  one-row synthetic case accepted an IRQ at 328 master clocks instead of the established 324.
  In the full sweep, Treasure Hunter lost one raw and controlled VRAM match and one audio match;
  its maximum VRAM difference increased from two bytes to three. All other table rows matched the
  baseline. Aggregate raw/controlled VRAM matches fell from 55,361/61,445 to 55,360/61,444;
  audio fell from 40,644 to 40,643. LCD totals stayed 55,438 raw and 61,307 controlled.
- The second trial retained the first seven NOPs and replaced the remaining twelve with two calls,
  producing six bytes of layout padding. Its SHA-256 was
  `57710d40ba7ad88c42a73a6ff9e80eba5c86da18c728b01580f288c799935a13`. It passed the prior
  prototype suite, 1,373 masked stream cases, 1,280 open-interrupt cases, and 131,072 flags
  cases. A denser selector-128, one-row synthetic probe examined 73 IRQ deadlines from 286
  through 430 master clocks in two-clock steps. Acceptance differed from baseline at 16 deadlines.
  Against UMC, baseline matched 23 deadlines and the trial matched 20; baseline was closer in ten
  cases and the trial in three. For example, UMC and baseline accepted deadlines 358 and 362 at
  360 and 364 respectively, while the trial accepted both at 368. Those two reference-matching
  cases are now covered by the prototype regression test. The corpus LCD and VRAM tables were
  unchanged; 4-in-1 gained 87 audio matches, increasing the aggregate from 40,644 to 40,731.
  That gain does not offset the observed timing regressions, so the change was not retained.
- A separate probe replaced nine source-identified padding bytes at `$F70F-$F712`, `$F820-$F822`,
  and `$F8D6-$F8D7` with arbitrary purpose-written data while leaving all addresses and other
  firmware bytes unchanged. Its SHA-256 was
  `15465ae92f0d28fab512f56c8701fa1007142b0af44daee0dc762d3df52e296a`. The prototype suite
  passed and all video, VRAM, audio, and controller-read table entries matched the baseline. This
  supports those locations as asset candidates for the sampled cases, but does not prove general
  unreachability, that callers never read them, or that fragmented assets can be consumed without
  additional code and timing changes. The probe was not retained as firmware.

The restored firmware SHA-256 is
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`. Its fresh full sweep
reproduced the previous comparison table exactly: 55,438/61,307 raw/controlled LCD matches,
55,361/61,445 raw/controlled VRAM matches, and 40,644 audio matches out of 62,000 frames.
The firmware was rebuilt and its focused prototype test passed after restoration. These are
emulator-based observations; they do not establish every interrupt phase or physical behavior.

## Trap consolidation space recovery

The four failure/unsupported slots originally used separate three-byte absolute self-jumps at
`$F036`, `$F039`, `$F03C`, and `$F03F`. A retained consolidation changes invalid protection,
identity, and checksum branches to enter the existing `$F036` unsupported trap. The 12-byte trap
segment retains its extent, but `$F039-$F041` is now an explicit nine-byte reserved block.
All generated CODE and later segment addresses remain unchanged.

The focused prototype test was updated to expect the shared trap and passed. The 4,096-byte image
has SHA-256 `de93b4fb46a762e36f7450c069a81d2eb7dd20f0227879002fc101744e139443`. A complete
62-cartridge, 1,000-frame UMC comparison was run with both the prior
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69` image and the consolidated
image under the same rebuilt comparator; their Markdown reports were byte-identical. The aggregate
raw matches remained 55,438 LCD and 55,361 VRAM frames, and the controlled totals remained
61,307 and 61,445. Current audio comparison output contains 40,889 exact matches.

This recovers nine contiguous bytes, but not the original distinct diagnostic addresses
`$F039/$F03C/$F03F`. Any later presentation asset must consume the reserved region without moving
service code, changing its fill until a reader is present, or restoring executable failure paths.

## F024 delay-loop space recovery

A second retained trial replaces `$F024`'s 11-instruction NOP tail with an X-counted delay. The
sequence loads X with three, counts down to zero, restores Z with `CPX #$00`, clears carry, and
executes two final NOPs. It preserves the measured 824-master-clock service duration and the return
contract A/Y=`$80`, X=0, C/N=0, Z/V=1, stack balance, and record output.

The focused prototype and `$F024` synthetic interrupt matrix passed. The 4,096-byte image has
SHA-256 `2c225d1a0c8f5af7bf243ce0e86cce93503893846949c83c8b388d5a6984b358`. The resulting
CODE segment shrank from 2,419 to 2,417 bytes. The following bitmap segment moved two addresses
earlier, leaving a two-byte gap before the page-aligned compositor; all service table vectors and
post-CODE segment starts remain unchanged.

A 62-cartridge, 1,000-frame UMC comparison produced a report byte-identical to the
trap-consolidation baseline: 55,438/61,307 raw/controlled LCD matches, 55,361/61,445
raw/controlled VRAM matches, and 40,889 exact audio matches. The space comes from changing
callback-visible instructions inside the final delay: the synthetic matrix covers disabled and
small record/unrelated-RAM callbacks, but arbitrary callbacks that inspect live X are not proven.

The follow-up secondary-output trial removes the remaining C/Z reconstruction. It loads X with
four, counts down to zero, then uses `BIT $00` for the final three CPU cycles. The tail remains
24 CPU cycles and returns the same mandatory output, while three former code bytes are reserved at
`$F2C0-$F2C2` so all following service addresses remain fixed. The prototype test now checks
`$F024`'s mandatory record writes, Y, D/I preservation, stack balance and duration rather than
secondary A/X/flag residue.

This image has SHA-256
`a88214b0644550c358690880b62d073bb02d145e2a91d5e58ecf04aef74ead36`. The focused prototype and
`$F024` interrupt matrix passed. A complete 62-cartridge, 1,000-frame UMC comparison produced a
report byte-identical to the prior compact-delay baseline. `BIT $00` changes returned N/V according
to caller memory and leaves C as inherited incidental state; those flags are secondary for the
refined contract. The added `$0000` read is observable to future access diagnostics, so this result
remains bounded to the exercised services, callbacks, and callers.

## Space-recovery audit after service-output refinement

Recent caller and perturbation audits classified post-return values as primary or secondary for the
exercised catalog. The replacement implementation still performs some work solely to reproduce
secondary authentic residue. A current audit identified these candidate boundaries:

- `$F024`: the output RAM writes, Y=`$80`, D/I preservation, stack balance and 824-clock duration
  are primary. A/X and C/N/Z/V are secondary. The retained trials save two linker-gap bytes and
  reserve three additional bytes at `$F2C0-$F2C2` by dropping C/Z reconstruction. The follow-up
  candidate is no longer pending.
- `$F000`: VRAM, LCD modes, D/I, stack balance and 3,278-clock duration are primary. A/X/Y and
  C/N/Z/V are secondary. A three-byte tail reduction appears possible with five one-byte register
  decrements after a small X load, avoiding stack use and ROM access. It must be checked against
  all status inputs and IRQ deadlines.
- `$F024`, `$F000`, `$F00C`, `$F00F`, `$F030`, `$F033`, and other focused tests currently assert
  secondary residue in the same assertions as the mandatory contract. Future compaction should
  split those checks into replacement-contract assertions and explicitly optional authentic-residue
  characterization.
- `$F003`, `$F006`, and `$F009`: their shared loop shape is obvious, but the 42-clock ready paths
  and polling boundaries are already compact. Consolidation is expected to save only a few bytes
  and remains lower priority than residue removal.
- `$F01B` and `$F021`: sharing the clear loop was already rejected because the routine added stack
  use and 24 master clocks, shifting aligned LCD writes.
- `$F018`: the 19-NOP high-selector delay has a theoretical 13-byte loop/subroutine saving, but
  retained trials changed callback-visible stack depth, flags, IRQ deadlines, helper addresses and
  corpus output. A matching total cycle count was not sufficient.
- `$F015`, `$F012`, `$F027`, rectangle fills, and wait paths already have primary X/Y, pointer,
  increment-mode, buffer, or timing dependencies that consume much of their apparent residue work.
  They remain poor candidates for broad tail merging or NOP replacement.

Busy loops are preferred only for long boot-only or post-write delays with explicit preservation
or replacement-contract bounds. They are not automatically smaller for chains shorter than about
seven NOPs, and the 6502 loop changes register, flag and interrupt-boundary state. Short active
service delays should remain inline unless a focused trace shows that those secondary states cannot
be observed.

## Box Forum audio and display phase

### Frame 45 after large-object selector retiming

The current SWK firmware, SHA-256
`9bbee029d3b5b3edc87d08ed1919e607512c74708ac8214b8609daef977fed62`, was compared with UMC
using the standard controller-cycle schedule through 50 post-entry frames. No buttons are pressed
in that interval. The controlled run clears entry display state and controls later `$F000` writes.
The call entering in frame 44 starts at 3,146,494 master clocks after entry in both machines,
returns at 3,243,308, and takes two IRQs. Audio matches at frames 44–46. At frame 45 the LCD
differs at eight pixels in row 16 and two in row 19, with equal frame-boundary VRAM. Frame 46
matches again.

The two plane-0 writes responsible for those pixels remain on opposite sides of the progressive
scan. The UMC and SWK writes to `$0211` occur at 3,156,556 and 3,156,950, while row 16 is sampled
at 3,156,766. Writes to `$0272` occur at 3,157,998 and 3,158,302, while row 19 is sampled at
3,158,224. At those writes, SWK is in the large background-redraw tile loop, before the
large-object source traversal changed in the recent firmware work. The two runs issue 578 VRAM
data writes during frames 44–45, with matching destination and plane order. The first and 145th
data writes are both 394 clocks late under SWK; the 172nd is 304 clocks late. The offset changes
within the redraw and later writes to the same addresses are within 12 clocks. These measurements
identify a distributed redraw write-phase difference rather than a single call-entry offset.
The source is the emulator's instruction-boundary LCD trace, and the absolute intervals are not
physical hardware measurements. Matching destination order and frame-boundary VRAM does not prove
the timing of arbitrary callbacks or later gameplay.

### 3x3 selector-capture boundary

A second trace watched writes to the redraw routine's nine-byte selector scratch area while leaving
both firmware images opaque. In the Box Forum call beginning at 3,146,494 clocks after entry, the
first 3x3 selector group is stored in the same order on both sides and all nine observed selector
bytes are `$00`. UMC's stores occur at offsets 250, 300, 350, 430, 480, 530, 610, 660, and 710
clocks from call entry. SWK's stores occur at offsets 304, 388, 472, 586, 670, 754, 868, 952, and
1,036 clocks. The per-selector interval is 50 clocks for UMC and 84 for SWK within each column;
the interval at each column wrap is 80 and 114 clocks, respectively. Thus SWK adds 34 clocks per
selector interval and reaches a 326-clock lag by the ninth store, with a 54-clock initial lag.

The call takes two IRQs. The IRQs occur at offsets 32,052 and 64,820 clocks from call entry in the
UMC trace, and at 32,052 and 64,822 clocks in SWK. Neither IRQ crosses this first selector-capture
group. This establishes an early, repeatable capture-path timing difference for the observed
Box Forum call, before the later tile-data writes that straddle the frame-45 scan. It does not yet
identify the matching selector-group schedule for nonzero selectors, address wrapping, or other
IRQ phases. This remains an emulator trace against black-box UMC behavior, not a physical hardware
measurement.

### Selector patterns, wrapping, and IRQ-phase coverage

A synthetic `$F027` probe was run independently against UMC and SWK firmware with one large
background-redraw record, with the IRQ mask set and clear. It populated the 3x3 map with either
nine zero selectors or selector boundaries `$1F,$20,$3F,$40,$7F,$80,$DF,$E0,$FF`, then repeated
the boundary pattern with destination coordinates `$F8,$F8`. The two firmwares preserve the same
selector order, tile destination order, plane order, final VRAM, and total call duration in these
cases: 15,662 clocks for zero selectors and 17,666 clocks for the boundary pattern. Destination
wrapping changes the addresses as expected but does not change either timing profile.

The internal render phase does not match despite equal call totals. For the zero-selector case,
SWK's first data-write group is 394 clocks later than UMC's; the group-start residuals across the
18 tile/plane groups are `+394,+358,+322,+324,+288,+252,+254,+218,+182,+150,+94,+38,+22,-34,
-90,-106,-162,-218` clocks. For the selector-boundary pattern they are
`+394,+382,+370,+418,+452,+506,+644,+768,+892,+860,+780,+700,+638,+512,+366,+214,-2,-218`.
Thus the time already represented by selector-dependent tile traversal is being placed at
different tile boundaries, and the existing end padding only makes the aggregate duration match.
Changing a single entry or return delay cannot align these intermediate writes.

IRQ-phase probes used enabled IRQs with deadlines 260, 550, and 1,300 clocks after call entry.
At deadline 260, both accept the IRQ at clock 274; UMC has stored the first selector at clock 250,
while SWK has not stored any selector yet and reaches its first store after the handler at clock
446. At deadline 550, UMC has stored six selectors by its accepted IRQ at clock 566; SWK has
stored three by its accepted IRQ at clock 564. At deadline 1,300, both complete capture before
the IRQ, accepted at clocks 1,316 (UMC) and 1,324 (SWK). These cases finish with matching total
duration and output counts, but their intermediate scratch state at the interrupt boundary is
different. The mask-set control run accepts no IRQ. These observations make selector-store
boundaries, not just the final redraw output, part of the timing target.

### Proposed redraw-retiming approach

1. Calibrate the nine selector-store boundaries in the 3x3 capture loop to UMC's column-major
   schedule, including the distinct row-to-column wrap interval. Preserve the observed selector
   values, LCD address/read order, final scratch state, flags, and IRQ-visible state. The current
   Box Forum zero-selector trace supplies initial targets; add the same measurement for selector
   and destination wrap cases before changing code.
2. Give background redraw its own selector-to-source timing path instead of reusing the object
   fetch path where practical. Match the UMC first-write and per-tile group boundaries for the
   zero and boundary selector patterns, including plane transition, while keeping the call's
   total clocks fixed. Keep the object drawing path unchanged unless the probes demonstrate a
   shared requirement.
3. Add synthetic regressions for every selector-group boundary, destination wrap, source-page
   low-byte values `$00,$01,$7F,$F8,$FF`, and IRQ deadlines before, within, and after capture. Check
   LCD write timestamps, selector scratch contents at IRQ acceptance, plane/address/write order,
   final VRAM, return registers, and total duration.
4. Compare the Box Forum frame-45 scan-crossing writes and its audio/video hashes, then run the
   required full 62-cartridge, 1,000-frame UMC pair sweep. Keep both gains and regressions in the
   analysis table and development log before accepting a firmware change.

The synthetic probes establish a retiming target and test surface, not a claim about physical
hardware. UMC remains an opaque timing reference; no firmware internals were inspected.

### Retiming the large background redraw

The replacement now captures the three selector rows in each column with the measured 50-clock
spacing and 80-clock column transitions. The first selector store is at clock 250 in the isolated
record 0 probe, and the last is at 710. The LCD control and map address writes also match their
measured offsets. At the 260- and 550-clock IRQ deadlines, SWK and UMC accept at clocks 260 and 552
with one and six selectors stored, respectively. The wrapped record 7 case accepts at clock 822
with five selectors stored. IRQ acceptance in the render setup still differs by up to six clocks
in the probed cases.

Each redraw tile now uses the 32-clock write cadence, with the extra two clocks for a source page
crossing where applicable. Each selector group contributes 32 clocks per plane, so the residual
between UMC and SWK tile starts is independent of the tested selectors and source page crossings.
For an isolated record, the first-write residuals are +62, +74 and +86 clocks in the three plane 0
columns. On plane 1 they range from +76 to -76 clocks. The total call time and final VRAM match
the isolated reference. The shared large-object page stepping still uses its existing entry.
The 4 KiB layout moves the full-page bitmap helper within its page and the IRQ and small-object
segments back one byte. The all-service synthetic suite covers the replacement's tested timing
contracts, including the full-page bitmap path and small redraw.

In Box Forum, the controlled frame 45 now matches UMC with entry phase preserved. The SWK writes
at `$0211` and `$0272` occur at 3,156,618 and 3,158,072 post-entry clocks, 148 and 152 clocks
before the respective row samples. UMC writes 62 and 74 clocks earlier than SWK. The live
`$F027` call still takes 96,814 clocks and two IRQs on each side. The frame 42 and 44–46 audio
samples match. The evidence is from the same emulator traces against the local opaque UMC BIOS
and the purpose-written synthetic cartridge used by the prototype suite.

The 62-cartridge, 1,000-frame controller-cycle sweep used SWK firmware SHA-256
`08c1aac614d343bdead1a43a2082561cfe50b18f669ab8e1107521ea7fd6230f`. Raw LCD and VRAM matches
gain 70 and 27 frames. With startup display and `$F000` controlled, they gain 75 and 28 frames.
Box Forum gains seven LCD matches and one VRAM match, with the first LCD difference moving to
frame 67 and 393 audio matches at the same first difference, frame 123. Galaxy Invaders gains
27 controlled LCD matches, Witty Apee gains 17, and Devil Castle loses 17. Mighty Tank's first
VRAM difference moves from frame 44 to 160, while its LCD difference at frame 260 persists.

Exact audio matches drop from 41,122 to 40,956. Tough Guy loses 127 matches and first differs at
frame 208 instead of 372. Devil Castle loses 21 matches, Galaxy Invaders loses 20, and Witty Apee
loses 14. Magic Jigsaw gains 22 matches. These are frame audio comparisons under scripted inputs.
The differing redraw and interrupt boundaries in those games need separate traces to identify
the source of each audio change. The current tables record the per-cartridge outcomes.

### Box Forum frame-67 row-30 write boundary

The next controlled LCD difference after frame 45 is eight pixels at screen x=128–135, row 30.
Frame-boundary VRAM still matches. The first row-30 latch occurs at 4,767,370 master clocks after
entry in both runs. The initial trace recorded the end of the instruction containing the event as
4,767,376. For screen x=128 with zero X scroll, the sampled byte is VRAM address `$03D0` in plane 0.
The UMC `$F027` write to that byte occurs at 4,767,368, two clocks before pass 0. SWK writes it at
4,767,390, twenty clocks after pass 0. The 22-clock separation puts the writes on opposite sides
of the same LCD latch and accounts for the eight-pixel row difference. The following byte
`$03D1` is written at 4,768,134
by UMC and 4,768,158 by SWK, after the pass-0 latch.

The source is active object record 0, whose copied bytes are `$80,$18,$68,$00,$00,$88,$18,$6C`.
It places a large object at x=128, y=24 with source selector `$68`, spanning the differing row.
The write occurs in the object-composite portion of `$F027`, after the background redraw. UMC and
SWK enter the full `$F027` call at 4,719,474 and 4,719,494 clocks after entry, respectively. Both
calls last 96,814 clocks and take two IRQs. The call-entry difference accounts for 20 of the
22 clocks of write separation; the remaining two clocks arise within the service. Both phases
matter to the latch crossing. The trace does not establish a physical hardware interval.

The next attack should isolate record 0 in a synthetic `$F027` probe with this selector, then
measure its plane-0 byte writes against LCD pass 0 across source low-byte and shift cases. Retiming
should target the per-row object-composite phase that places `$03D0` before the row latch, while
checking all later plane writes, the total call duration, and IRQ state. A Box Forum replay should
then confirm the frame-67 pixels and its frame-123 audio boundary before another corpus sweep.

The isolated record probe was extended across eight X shifts, eight source-selector groups, and
five source low-byte values (`$00,$01,$7F,$F8,$FF`) under each BIOS. For every one of the 320
paired cases, writes to row-30 bytes `$03D0-$03D2` show the same SWK-minus-UMC residual sequence
of `+2,+4,+12` master clocks on plane 0 and `+18,+20,+28` on plane 1. The call duration and write
count match between the BIOSes for every pair. The residual is independent of selector group,
horizontal shift, and source low-byte wrap, so selector lookup and source-page crossing do not
cause the frame-67 boundary.

The measured sequence narrows the timing source to the fixed output phase in the large-object
writer: the first byte has a two-clock offset, then the column-to-column spacing accumulates
additional whole CPU-cycle differences, with a further fixed offset entering plane 1. The
candidate code to retime is `draw_object`'s `@write_column` / `@column_done` transition and the
plane handoff immediately before it. Keep source selection and the 23-cycle repeated-row cadence
fixed initially. A focused regression should assert all six UMC-derived byte timestamps for the
320 cases plus the row-30 latch, then cover full destination order, final VRAM, flags, total call
duration, and IRQ acceptance before trying another Box Forum replay.

An instrumented isolated large-object phase probe confirms that this is a boundary-phase issue,
not a drift within the repeated row stream. For a synthetic 16-row object, every group of 16 data
writes has the same 46-master-clock spacing in both BIOSes. The SWK-minus-UMC timestamp residual
is constant inside each group and changes only at its first write: `+2` for data writes 0–15,
`+4` for 16–31, `+12` for 32–47, `+18` for 48–63, `+20` for 64–79, and `+28` for 80–95.
Thus the tested column/plane groups introduce successive phase changes of `+2,+8,+6,+2,+8`
clocks after the initial `+2` offset. The `+6` change at write 48 is the plane handoff, where the
large writer reloads the saved LCD row; the other transitions take the ordinary column path.
This synthetic trace uses a different object position from Box Forum, so the frame-67 row-30
replay remains the end-to-end confirmation point. The result rules out repeated-row cadence as the
first target and narrows the next experiment to the timing of each 16-byte boundary path. Retain
per-write timestamps for all 96 bytes in the regression so that a local boundary improvement
cannot silently move the later columns or plane handoff in the wrong direction.

Comparing the inter-write gaps makes the schedule targets explicit. At boundaries after data
writes 15, 31, 47, 63, and 79, UMC has gaps of 76, 70, 76, 76, and 70 master clocks; SWK has
78, 78, 82, 78, and 82. The candidate's row-data store instruction is four CPU cycles at every
position, and its between-store path is unchanged within each 16-byte run. The mismatch therefore
lies in the boundary path. For the first, second, fourth, and fifth boundaries, SWK uses the same
ordinary `@column_done` route; the third additionally reloads the saved row for the plane handoff.
UMC remains a black-box timing reference. A future candidate should first reproduce the five
measured boundary gaps and the initial write phase, then check the full 96-write stream and
Box Forum's row-30 latch before changing total service duration.

The same phase probe's two small-object controls match UMC at every data write, including the
boundary between their 16-byte groups. The large-object result repeats for both wrapped and
unwrapped source/address shapes. This confines the observed boundary drift to the large-object
writer path and makes the small writer a useful regression control for any shared setup changes.

A temporary candidate with the large writer's pre-loop `NOP` removed advances every large-object
data write by four master clocks while leaving the 46-clock row cadence and the inter-write gaps
unchanged. The first-write residual moves from `+2` to `-2`; later run residuals move from
`+4,+12,+18,+20,+28` to `0,+8,+14,+16,+24`. Small-object timestamps remain unchanged. This
rejects removing that two-CPU-cycle `NOP` as the initial-phase correction: it over-advances by two
master clocks and translates the whole large-object stream together. The first write needs a
one-CPU-cycle phase adjustment, with separate boundary-path changes for the accumulating later
residuals. This was a temporary firmware experiment and was not retained in the repository.

Two further temporary candidates changed the large writer's pre-loop padding from `BIT` zero page
plus `NOP` to absolute `BIT`, advancing its data stream by one CPU cycle. The isolated first write
then matches UMC and the six residuals become `0,+2,+10,+16,+18,+26` clocks. The first candidate
also shortens the call by two clocks. Over 1,000 controlled Box Forum frames, its first LCD
difference moves from frame 67 to 258 and controlled LCD matches remain 993, but the first audio
difference moves from frame 123 to 17 and audio matches fall from 393 to 313. A second candidate
restores the cycle after the write stream by using an absolute store for the same scratch byte.
Its isolated call duration matches UMC and its Box Forum first LCD difference returns to frame 67;
controlled VRAM matches fall from 996 to 995, while audio returns to 393 matches with its first
difference at frame 123. Neither candidate is retained. These results show that call-duration and
interrupt phase effects need live replay alongside per-write alignment; simply moving this cycle
does not resolve the frame-67 crossing while preserving the observed audio behavior.

A live trace shows why the shorter candidate crosses the latch: its frame-67 `$F027` begins at
4,719,474 clocks after entry, 20 clocks earlier than the baseline and equal to UMC's entry time.
Its plane-0 `$03D0` write is at 4,767,368, equal to UMC. The duration-preserving candidate enters
at the baseline time and writes at 4,767,388, still after the latch. In the shorter candidate,
earlier calls from frame 13 onward finish four clocks sooner in this live workload, which changes
the later caller phase. At frame 17 the compared audio buffers contain 789 and 790 samples, so the
early frame-audio mismatch includes a frame-boundary sample-count difference.

Another temporary candidate moves the large writer's `$00` and `$01` scratch initialization after
the data stream and adjusts padding to preserve isolated and live call duration. In the isolated
probe, its six write-group residuals versus UMC are `-22,-20,-12,-6,-4,+4` clocks, with the
small-object controls unchanged. In Box Forum the disputed write advances to 4,767,366, before the
row latch, while the call still enters at 4,719,494 and lasts 96,814 clocks. Over 1,000 frames,
the controlled LCD and VRAM match counts improve from 993/996 to 995/997, the first controlled
LCD difference moves from frame 67 to 196, and audio matches improve from 393 to 401 with the
first difference still at frame 123. This candidate changes the timing of scratch writes visible
to interrupt callbacks and deliberately advances isolated object writes relative to UMC; these
tradeoffs require evaluation across callers before adopting it. The existing large-object phase
test also rejects the changed write timestamps, as designed.

The complete 62-cartridge, 1,000-frame pair sweep for that temporary candidate gains 17
controlled LCD matches in aggregate, loses one controlled VRAM match, and loses 31 audio matches.
Six cartridges gain and eight lose controlled LCD matches; five gain and seven lose controlled
VRAM matches. Five gain and six lose audio matches. Devil Castle gains 15 controlled LCD, six
controlled VRAM, and nine audio matches, while Kill Shot loses 43 audio matches and Cosmic
Fighter loses 20 audio matches. The candidate is rejected: its output phase diverges from the
same-entry UMC measurements and its scratch-write timing changes callback-visible state, alongside
the measured cross-cartridge regressions. The next investigation should trace the earlier caller
and IRQ phase that accounts for the 20-clock Box Forum entry offset, while retaining the measured
large-object boundary timings as separate targets.

#### Tracing the previous call's IRQ and the frame-67 latch

In the baseline, the third IRQ in the preceding `$F027` is accepted at 4,030,582 clocks after
entry under UMC and 4,030,586 under SWK. Both calls return at 4,031,530. The IRQ timer restarts
on acceptance, so the four-clock difference changes where the caller resumes its polling loop.
The next `$F027` starts 20 clocks later under SWK. In a diagnostic replay, advancing SWK's IRQ
age by four clocks immediately after that IRQ restores the later caller and `$F027` entry times.
The disputed write still takes place at 4,767,370, coinciding with the first row-30 latch. Aligning
both the earlier IRQ phase and the two-clock delay in the writer puts the write before the latch.
The diagnostic age adjustment is evidence about causality.

A temporary firmware candidate moves one CPU cycle from the large-source setup to the writer's
final scratch store, and reads the fifth and sixth record bytes before advancing X twice. The copy
keeps the same byte addresses and total duration. This restores the IRQ at 4,030,582 and the next
`$F027` entry at 4,719,474. The `$03D0` write occurs at 4,767,368, matching UMC, and the first
controlled LCD difference moves to frame 196. The 1,000-frame Box Forum comparison yields
993 controlled LCD, 994 controlled VRAM, and 547 frame-audio matches, up from 393 audio matches.
Frame 88 is the first frame-audio difference because one sample moves between adjacent frame
buffers. With samples compared in continuous order, the first differing stereo sample moves from
95,934 (frame 123) to 151,987 (frame 194). Each run produces 788,716 stereo samples.

The 62-cartridge sweep rejects that candidate. Controlled LCD matches fall by 47, controlled
VRAM matches fall by 96, and audio matches fall by 642. Mars Voyage loses 488 audio matches and
Nightmare of Santa Claus loses 179. Legend of Dragon Knight loses 39 controlled LCD and 83 controlled
VRAM matches. Two existing synthetic IRQ deadlines also regress, from 15,604 to 15,608 and
20,432 to 20,444 master clocks on the tested calls. Restoring one cycle at the start of the
large-object shift loop, and removing it at the end, recovers the latter deadline. In three
41-deadline windows around the existing tests, that variant matches 56 of the reference IRQ
acceptance times versus 47 for the baseline, with the first checkpoint still four clocks late.

In a further trial, six clocks move out of the source setup and the source write to work RAM
precedes the Y increment. The large-object shift receives equivalent padding before the loop, and
the remaining balance is spent before composition and at the writer return. With the revised
record copy, this trial accepts the last IRQ of the preceding Box Forum call at 4,030,582 and
writes `$03D0` at 4,767,368. The calls ending in frames 57 and 67 retain their baseline durations.
The synthetic firmware suite passes after updating the two first-write expectations
to the values independently measured under UMC, 20,862 and 24,468 clocks. Across the three
41-deadline windows, the trial matches 52 IRQ acceptance times versus 47 for the baseline. In
Box Forum it moves the first controlled LCD difference from frame 67 to 196 and gains two
controlled LCD matches. Controlled VRAM stays at 996 matches and frame-based audio stays at 393
matches, with its first difference at frame 123. Removing the record-copy change from this trial
still clears frame 67, but accepts the earlier IRQ four clocks before UMC and brings the first
frame-audio difference forward to frame 82.

The full 62-cartridge, 1,000-frame sweep rejects the revised candidate. Controlled LCD and VRAM
matches fall by 11 and 26, and frame-audio matches fall by 519. Devil Castle gains ten controlled
LCD, five controlled VRAM, and 15 audio matches. Mars Voyage loses 22 controlled LCD, 14 controlled
VRAM, and 488 audio matches, and Kill Shot loses 46 audio matches. The Mars Voyage regression
includes waveform differences. At frame 314, both runs emit 789 samples, but the candidate's
matching AY register writes occur 16 clocks before UMC and 233 samples differ. The baseline AY
write times and all samples on that frame match UMC. In continuous order across the run, Mars
Voyage matches 221,366 of 788,716 samples with the candidate versus 601,732 with the baseline.

The record-copy trace exposes a remaining state difference at the aligned IRQ. UMC has written
through `$0302` and the candidate has written through `$0304` when each accepts the IRQ. With
synthetic isolated records, UMC writes the eight bytes at 36-clock intervals, while SWK writes
them 20 or 26 clocks apart in the baseline. The first byte is copied 42 clocks later under SWK.
An indexed-loop prototype reproduces all 64 byte timestamps for records 0–7 in both wrapped and
unwrapped shapes. The next 64 writes are 44 clocks early, starting at record 8. The prototype
preserves total call duration and clears Box Forum frame 67, but delays the first background
capture control write by 60 clocks and advances the large-object output stream by 34 clocks.
The synthetic capture check fails and Box Forum audio drops to 329 matches, with its first
difference at frame 28. This establishes a copy cadence to preserve while placing the transition
between the record groups and balancing the active-record capture and output phases.

#### Splitting the object scan at record 8

A temporary indexed-copy implementation moves 44 clocks from the service tail to the transition
between large and small records and balances the ordinary loop and active-record paths. A local
black-box UMC comparison with selector `$80` covers all 16 record slots, eight X shifts, and two
source and destination wrap shapes. The version with the capture control and source phase changes
matches all 32,768 record-write timestamps and all 256 call durations. In the Box Forum replay
of the copy change alone, both BIOSes reach the frame-57 IRQ with writes through `$0302` complete.
The SWK call starts 20 clocks later and accepts that IRQ two clocks later. The first controlled
LCD difference moves from frame 67 to 196, but the first frame-audio difference moves from
frame 123 to 28. The synthetic background phase check detects capture starting late.

Moving the capture control write before geometry preparation aligns it for large objects and places
it two clocks late for small ones. The subsequent capture reads still run late. This control
change by itself gives identical results across the six 1,000-frame cartridge replays. Combining
it with the source-fetch phase changes restores Tough Guy's frame-208 audio departure and its
531 matching audio frames. Mars Voyage retains all 1,000 controlled VRAM matches and gains five
audio matches over the baseline, while introducing a controlled LCD difference at frame 89.
Incantational Couple's frame-audio comparison departs at frame 153 because one sample moves
between frame buffers. The continuous waveform departs at frame 217 while the baseline departs
at frame 220. At frame 217, the candidate's AY writes occur 30 clocks before UMC while the
baseline writes match UMC's timestamps.

Redistributing 22 large-object clocks and 56 small-object clocks from capture setup to later work
advances the capture reads while preserving the full call durations. The first capture address
write is still 38 clocks late for large objects and 48 clocks late for small ones. The first
controlled LCD difference in Box Forum moves to frame 89. Moving a further six clocks to the small
writer's return aligns all 32 isolated data-write times in each small-object probe and preserves
the tested duration. Neither change restores the Box Forum or Incantational Couple
audio prefixes. A separate trial moves the large capture Y increment before its work-RAM store,
leaving LCD access timestamps unchanged. On the control and source candidate it restores the
first frame-13 IRQ and the frame-42 audio in Box Forum, but the first frame-audio difference is
frame 82 and Tough Guy's moves from frame 208 to 53. These are temporary experiments. Exact
record-copy timing is now established across the tested slot and geometry matrix. The active
record's capture, source, and write phases still require a compatible schedule.

#### Aligning the background capture addresses

A temporary firmware replaces the shared capture setup with separate large and small paths.
Each uses the record's row and size directly to prepare the first LCD address, then rejoins
the existing column cadence. A split in the linker layout keeps the existing branch page
boundaries. Delays moved after capture preserve the tested call durations. With selector
`$80`, all 256 synthetic cases match UMC on all 32,768 capture address writes and all
32,768 record-copy writes. The cases span every record slot, eight X shifts, and the two
source and destination wrap shapes. All 128 small-object data streams also match. The first
large-object data write is still 38 clocks early and the residual reaches 12 clocks early at
the last column. The stock prototype suite reaches that writer check and stops there.

Moving the remaining 38 clocks of pre-control padding after the second large-object LCD
control write aligns that write with UMC. This adjustment preserves the first source read
and the later writer phases. It gives the same results in all six 1,000-frame cartridge
comparisons as the fast capture paths alone. Moving 20 or 40 large-object clocks and 30
or 50 small-object clocks from the capture-to-source interval to after the source reads
changes the live IRQ chain further. The 40-clock large-object change recovers Mars Voyage's
1,000 controlled VRAM matches and 759 audio matches, but brings Box Forum's first audio
difference forward to frame 42. The first source reads before those changes are 134 clocks
late for large objects and 164 late for small ones in the tested selector-`$80` cases.

With the aligned capture paths and the original post-capture padding, Box Forum's first
controlled LCD difference is frame 196. Its frame-88 audio difference comes from splitting
the samples across different frame buffers. In a raw continuous comparison, the first unequal
sample is still 95,934, in frame 123, and the candidate matches 314,672 of 788,716 samples
versus 311,420 for the firmware baseline. Tough Guy preserves its comparison results.
Incantational Couple still has an earlier continuous waveform difference at frame 217
versus baseline frame 220. The six-cartridge comparison is a focused screen. These trial
images remain temporary.

The Mars Voyage frame-89 departure in the capture candidate is two pixels at x=104 and 106,
row 67, while frame-boundary VRAM matches. The plane-1 write to `$086D` occurs at 6,389,326
clocks after entry in UMC, after the 6,389,314 latch. The baseline SWK write also falls after
the latch at 6,389,328. The candidate writes at 6,389,272, before the latch. Its call starts
32 clocks early and the write within that call is 22 clocks early. A diagnostic replay delays
only the candidate call entry by those 32 clocks. This removes the frame-90 VRAM departure
at plane-1 `$024D`, but the `$086D` write still lands ten clocks before the row latch and both
pixels still differ. The experiment separates the caller phase from the large-object write
schedule. Matching the earlier capture phases alone leaves both downstream timing targets.

#### Matching the large-object LCD write schedule

An independently written trial reuses one row loop for the first two columns of each plane and
uses a separate loop for the third. The branch paths give the five intercolumn gaps measured
from UMC, 76, 70, 76, 76, and 70 master clocks. The 46-clock spacing within each column holds.
The trial also moves two scratch writes into the setup so the call completes on schedule.
Splitting a few small-object row writes into a helper fits both paths in the 4 KiB image.

The masked matrix matches all 16,384 LCD data writes per selector, including their values,
addresses, planes, and timestamps, and all 256 call durations. It covers the 16 record slots,
eight X shifts, two wrap shapes, and seven selectors (`$00,$1F,$20,$40,$7F,$80,$FE`). The
existing prototype test expects the current SWK's first large data write at 20,864 in case 0
and stops on the trial's 20,862, which the UMC probe also measures. This is a controlled object
matrix. Source fetch and live IRQ timing still differ.

The writer restores Box Forum's plane-0 write to `$03D0` at clock 4,767,368 and clears frame 67.
In Mars Voyage it eliminates the 22-clock error within the frame-89 call. The write remains
32 clocks early in absolute time because the caller enters 32 clocks early. A diagnostic
same-entry replay then hits the UMC write at 6,389,326 and removes both the frame-89 LCD difference
and the frame-90 VRAM difference. Mars Voyage's first sound-register update in frame 14 remains
14 clocks early in the trial. The first live IRQ split is already visible in the preceding
`$F01E` stream in frame 5, and the offset grows during the first active `$F027` call.

A follow-up moves the third large-object LCD control write 92 clocks later, matching UMC on
all three large control writes in the selector-`$80` matrix while preserving the address, data,
and return times. A separate version restores the earlier small-object timing and reproduces
the same Box Forum audio result. The writer alone leaves Box Forum's first different continuous
stereo sample at index 95,934 (frame 123). With the control change, the frame-123 sound-register
writes land on the UMC clocks and the first different sample is index 151,987 (frame 194).
The frame-88 audio-table difference is a buffer split. The control trial raises equal continuous
samples from 311,420 to 443,477 of 788,716 and moves the first controlled LCD difference to
frame 196. It still introduces an earlier continuous difference in Incantational Couple
(frame 217 versus 220), and Mars Voyage falls from 601,732 to 221,585 matching samples with
the first difference still in frame 14.

Moving the final small-object control write 126 clocks later also matches its UMC timestamp
while preserving the measured object data and call durations. The first small-object control
write remains two clocks late. This extra change gives the same six-title comparison as the
version with the earlier small-object timing.

In the control trial, Box Forum's first continuous difference in frame 194 follows a frame-190
sound update whose register writes are 26 clocks late. That call to `$F027` enters 20 clocks
late, takes 96,814 clocks on both BIOSes, and leaves the subsequent IRQ 26 clocks late. The
entry offset is already present in the call returning in frame 172. Vindicators' new frame-31
VRAM difference is one byte at plane-0 `$1036`. Its call enters 16 clocks late and the traced
write within the call matches UMC relative to entry. Delaying UMC's entry by those 16 clocks
in a diagnostic replay makes the frame boundary agree.

Both the writer-only trial and the large-control trial with the original small-object control
phase were swept across 62 cartridges for 1,000 frames per cartridge. Controlled LCD matches
were 61,230 for the current firmware, 61,216 for the writer trial, and 61,220 for the control
trial. Controlled VRAM matches went from 61,403 to 61,375 in both trials. Matching audio frames
were 40,956, 40,569, and 40,725 respectively. The biggest audio loss is Mars Voyage (488 fewer
matching frames). Continuous comparison also confirms earlier waveform departures in Brick Blaster
(136 to 125), Incantational Couple (220 to 217), and Pipemania (926 to 913). Nightmare of Santa
Claus goes from fully equal continuous audio to a first difference at frame 513. Vindicators
and Kill Shot lose matching samples after their existing first differences. These are
temporary firmware trials, so the current comparison tables still describe the firmware
in the source tree.

A small-object source trial moves 162 clocks out of preparation before the first plane and
adds 272 clocks between the planes. It pays for the remaining 110 clocks from the final
source delay. With selector `$80`, the first plane's reads move from 164 clocks late to two
clocks late, and the second plane's reads move from 110 clocks early to exact across all
128 small-object cases. The capture addresses, output data and call duration still match.
The second-plane read timestamps also match for selectors `$00,$1F,$20,$40,$7F,$FE`. The
first-plane residual across these seven selectors is `-88 + 90*b7 + 46*b6 + 24*b5` master
clocks, where `b7` through `b5` are the selector's high bits. This identifies which
selector-dependent work must move between the planes while holding their combined duration.
The six-title screen recovers Incantational Couple's first continuous audio difference at
the original sample 172,940 in frame 220. Box Forum and Mars Voyage repeat the control
trial's results. An additional audio screen still finds the earlier departures in Brick
Blaster, Nightmare of Santa Claus, and Pipemania.

#### Separating caller IRQ phase from the object writer

These diagnostic replays use UMC as a black box and the standard 1,000-frame controller
schedule. They adjust only the SWK IRQ timer age at a specified service entry or return.
The replays establish whether an IRQ phase correction at that boundary is sufficient.
The timer changes are diagnostic and do not represent firmware fixes.

In Pipemania, the frame-903 `$F027` has the same entry clock and call duration on both
BIOSes. SWK arrives with its IRQ timer six clocks ahead. The writer trial accepts the
IRQ at 65,703,958, before writing plane-0 `$0F47`. UMC writes at 65,703,958 and accepts
the IRQ eight clocks later. Matching the timer at call entry makes the trial match both
that write and the IRQ, plus the next write at 65,704,378. The current firmware with the
same timer correction writes and accepts the IRQ four clocks late.

The timer is already eight clocks ahead on return from the preceding `$F01E`, after a
439,164-clock call on both BIOSes. Correcting only the timer at that return gives the
same matching write and IRQ in the writer trial. The first continuous audio difference
returns from frame 913 to 926, and 740,011 of 788,716 samples match versus 739,999 for
the unmodified current firmware. This isolates an upstream `$F01E` timing dependency
for the writer correction. The observed SWK IRQ phase starts to diverge inside the
tile stream in frame 900.

Nightmare of Santa Claus and Brick Blaster already reproduce their earlier waveform
departures on the capture and record-copy trial that precedes the writer rewrite. In
Nightmare, the frame-504 `$F027` enters and returns at matching clocks, with equal IRQ
phase before entry and a six-clock timer lead on return. Matching the return timer
restores all 788,716 continuous samples in the writer trial. In Brick Blaster, matching
the return timer after either the frame-118 or frame-120 `$F027` restores the original
frame-136 first difference, with fewer total matching samples than current firmware
(564,255 versus 590,612). Incantational Couple's first difference similarly returns
to sample 172,940 in frame 220 after matching the timer at the frame-208 `$F027` return.
These cases leave live timing work within the compositor.

In Mars Voyage, the two-clock IRQ error in the opening `$F01E` cancels at the next IRQ.
Further IRQ differences precede the first active `$F027`. Correcting the six-clock timer
lead at that call's entry moves the frame-14 sound update from 14 clocks early to eight
clocks late and the first continuous difference to frame 22. It recovers 286,115 matching
samples out of 788,716, compared with 221,585 for the unadjusted trial and 601,732 for current firmware. A
separate return-only timer correction leaves the frame-14 mismatch in place because
the sound update occurs during the call. The entry correction isolates part of the
loss and leaves additional live timing differences to trace.

#### Retiming the upstream tile stream

A temporary `$F01E` patch changes two instruction boundaries in Pipemania's frame-900
tile stream. The transparent tile path increments the stream index before a five-cycle
indirect jump. This moves an IRQ from 65,507,338 to UMC's 65,507,342 while reaching the
same next selector read. In the selector page loop, moving two existing NOPs ahead of
the page increment moves the next IRQ from 65,540,110 to UMC's 65,540,118. The last
three IRQs in the call then match, and the eight-clock timer lead at return
disappears. Two earlier IRQs within the call still differ by two clocks in opposite
directions.

The 439,164-clock call preserves all 6,101 ordered LCD port values. It matches 6,100
UMC port timestamps before and after the patch, with the control write 24 clocks
early in both. In the combined firmware, the later `$F027` write to plane-0 `$0F47`
and the following IRQ land exactly on UMC's clocks without a diagnostic timer change.
Pipemania's first continuous audio difference returns from frame 913 to 926, with
740,011 matching samples. Applying only the `$F01E` patch to current firmware leaves
the later compositor write and IRQ four clocks late and shifts the first audio
difference to frame 925.

A synthetic two-tile row, containing one transparent tile and one opaque tile, was
run at 900 even IRQ deadlines for each of the eight selector groups. Matching IRQ
acceptance counts out of 7,200 were 3,755 on current firmware, 3,803 with the
transparent-path change alone, and 4,195 with both changes. The ordered LCD address
and data writes and call durations matched in all 7,200 cases in each version.
The standalone trial passes the firmware prototype checks and the existing 838
boundary, 1,280 entry-status, and 1,024 flag cases.

The page-loop change also introduces a real Hot Hero regression. The transparent
change alone preserves all 788,716 continuous audio samples. The page-loop change
moves the first different sample to frame 15 and the first controlled VRAM difference
to frame 66. The frame-11 IRQ in the last page iteration accepts ten clocks late
under the trial. Pipemania reaches that iteration with the same SWK timer age,
but starts it on a different UMC schedule. The two live contexts have selector group
counts of two and three respectively. Moving all three NOPs ahead of the increment
preserves Hot Hero's audio and accepts Pipemania's IRQ six clocks early, leaving
the combined writer's frame-913 departure in place. Moving one NOP ahead leaves
Pipemania's IRQ four clocks early and retains the Hot Hero audio regression.

The full sweeps cover 62 cartridges at 1,000 controller-cycle frames each. Against
current firmware, the standalone trial changes controlled LCD, controlled VRAM,
and audio match totals by −6, +7, and +86. The combined writer trial changes them
by −16, −21, and −119. In both trials, Hot Hero loses 577 matching audio frames
and Riddle of the Ancient Tomb gains 687. The firmware variants remain temporary.
The next measurement is the UMC selector-group phase across loop entries and
exits, including the last iterations in both live callers.

#### Retained tile-stream IRQ adjustments

The retained `$F01E` schedule moves all three existing NOPs before the source page
increment and keeps the transparent tile advance from the earlier trial. It keeps
the per-group cycle budget and the next selector-read clock. UMC observations came
from black-box emulator runs of the local user-supplied firmware and cartridges.
The replacement schedule uses the observed timings and was written independently.

In Riddle of the Ancient Tomb, the previous firmware returns to the wait loop with
its IRQ chain 16 master clocks late. With the retained schedule the IRQ at 720,720
matches UMC, as does the next `$F009` entry at 786,808. The title gains 687 matching
audio frames, three controlled LCD matches, and 15 controlled VRAM matches. Its
788,716 continuous stereo samples all match, up from 286,715. Hot Hero preserves
all 788,716 matching samples. Time Warrior still first diverges in continuous audio
at sample 23,511 in frame 31, with 20,199 fewer matching samples over the full run.
Across 62 cartridges at 1,000 controller-cycle frames each, controlled LCD and VRAM
matching frames increase by three and 15, and audio matches increase by 664. The
audio change consists of Riddle's 687-frame gain and Time Warrior's 23-frame loss.
No cartridge has an earlier first controlled LCD, controlled VRAM, or audio
departure. The transparent change on its own leaves all comparison rows unchanged.

The two-tile synthetic IRQ matrix improves from 3,755 to 3,915 exact acceptance
matches out of 7,200 while retaining exact ordered address and data events and call
durations. Two regression checks cover a deadline during the transparent advance
and another before the group-two source page increment. The earlier firmware fails
the transparent-advance check.

In Pipemania, the transparent tile IRQ now matches at 65,507,342. The following
selector loop IRQ accepts at 65,540,112, six clocks before UMC. The current compositor
keeps its frame-926 continuous audio departure. The experimental compositor writer
still diverges in frame 913 when paired with this schedule.

#### Further selector-loop schedules

Six temporary schedules distribute the existing three NOPs before the page increment,
inside the increment/decrement pair, and between the decrement and branch. The synthetic
7,200-deadline grid retains the same ordered LCD address/data events and call durations
for all six. Exact IRQ acceptance matches range from 3,803 to 4,195, versus 3,915 for
the retained firmware. The 4,195-match schedule puts two NOPs before the increment and
one after the decrement. It reproduces Hot Hero's audio departure at frame 15; Riddle of
the Ancient Tomb retains complete continuous audio agreement, while Pipemania first
diverges at frame 925 instead of 926.

Two other schedules preserve Hot Hero's 788,716 matching stereo samples, but Riddle
first diverges at frame 16 or 23 instead of matching throughout. These three candidates
were checked for 1,000 controller-cycle frames in Hot Hero, Pipemania, Riddle of the
Ancient Tomb, and Time Warrior. These are sample-aligned audio comparisons; they do not
establish the complete video or corpus impact. None of the schedules is retained. The
results show that moving the existing NOPs alone does not resolve the caller-phase tradeoff;
a final-iteration restructuring remains a hypothesis to investigate.

Three further temporary schedules replace the three NOPs with two zero-page loads,
distributed around the page increment. An equivalent one-byte shortening later in the
opaque path accommodates the extra byte. All three preserve the synthetic grid's LCD
events and durations, but each matches 3,691 of 7,200 IRQ acceptance points, down from
3,915. In 1,000-frame continuous-audio comparisons across the same four games, two
preserve Hot Hero while Riddle first differs at frame 16 or 23; the third loses Hot Hero
at frame 15 and Riddle at frame 23. Pipemania first differs at frame 925 or 926. Time
Warrior's first difference remains frame 31. These experiments do not establish callback
behavior or full-corpus results and were not retained. They vary instruction boundaries
within the shared loop; they do not yet separate the final iteration.

A separate-final-iteration experiment decrements the group count before dispatch,
then uses separate nonfinal and final paths with the original per-iteration cycle
budgets. Three temporary layouts vary placement of the nonfinal padding. On the same
7,200-deadline grid they match 4,069, 3,859, and 3,775 UMC IRQ acceptance points,
respectively, versus 3,915 for the retained firmware; all 7,200 LCD signatures and
call durations match. These are synthetic, disabled-callback results.

The expanded loop does not fit in the current firmware layout. To run this experiment,
the temporary image moves other code and replaces a compositor helper with a stub; it
is unsuitable for game comparisons or retention. The final path also temporarily
changes the accumulator during the loop, so callback-visible state would require
further examination. The first layout is a promising boundary result, not yet an
implementation: fit and live-caller behavior remain unresolved.

A subsequent temporary layout fits the separate-final path into the existing image by
moving opaque-path delay into three bytes of previously unused space, shortening a
register load, and rewriting the transparent advance. The best of three final-loop
schedules matches 4,101 of 7,200 synthetic IRQ deadlines, versus 3,915 retained;
all LCD signatures and durations match. The other two match 3,891 and 3,807.

In 1,000-frame controller-cycle runs of Hot Hero, Pipemania, Riddle of the Ancient
Tomb, and Time Warrior, the best schedule keeps the first three titles' complete
comparison rows unchanged. Time Warrior gains one controlled LCD match and 27
matching audio frames, but its first later controlled VRAM difference moves earlier,
from frame 891 to 811. Continuous audio remains fully matched for Hot Hero and Riddle;
Pipemania first differs at frame 926, and Time Warrior at frame 31. The other two
schedules also retain complete continuous audio agreement in Hot Hero and Riddle.

This image is an experiment, not a candidate for retention: its space-saving opaque
delay changes carry residue, its transparent advance can change carry on column wrap,
and the final loop changes the accumulator temporarily. Callback-visible state and the
earlier Time Warrior VRAM departure need investigation. No full-corpus campaign was run.

An isolation run compares the retained firmware with the fitted experiment's opaque
delay and transparent advance individually, and both together, before adding the new
selector loop. In Time Warrior, the opaque-delay change alone moves the first later
controlled VRAM difference from frame 891 to 811; adding the transparent change does
not change that result. The transparent change alone leaves the entire comparison row
unchanged. The full loop experiment also has its first later controlled VRAM difference
at frame 811. These are 1,000-frame controller-cycle pair comparisons.

A direct retained-versus-opaque-delay trace enters the same `$F01E` call at clock
1,779,742 in frame 26. The next two IRQ acceptance clocks match; the following one
in frame 27 is six clocks later with the relocated delay. This identifies an earlier
phase divergence in the changed service, but does not establish whether the eventual
frame-811 VRAM difference is caused by IRQ phase, changed flag residue, stack depth,
or a combination. Moving the delay into a subroutine adds a return address on the
stack during its execution. The IRQ wrapper restores interrupted A and Y after the
callback, but a callback can observe the live X and Y, the stack, and preserved flags;
the proposed final loop decrements Y earlier than the retained loop. These observations
need callback-enabled verification before an implementation can be retained.

A callback-enabled version of the 7,200-deadline synthetic grid records callback-entry
Y, X, stack pointer, carry, and overflow. Comparing the temporary opaque-delay-only
image with retained SWK at deadlines where IRQ acceptance clocks agree, 20 cases
have different stack pointers and 165 have different recorded flag values. Adding
the separate-final loop also changes callback-entry Y in 280 such cases. These are
field counts, not necessarily distinct deadlines. They demonstrate observable state
differences; they do not establish how any commercial callback uses that state.
The probe's callback changes registers and this run does not prove output equivalence.
The final-loop image remains unsuitable for retention, and the space problem remains
open without moving the opaque delay or otherwise changing observable behavior.

A direct Pipemania intervention tests whether this upstream IRQ phase affects the
experimental compositor writer. At clock 65,540,100, during the long `$F01E` call,
the diagnostic subtracts four clocks from SWK's IRQ age. The unmodified writer takes
the next IRQ at 65,540,112; the intervention moves acceptance to 65,540,122, while
UMC accepts at 65,540,118. This is a diagnostic perturbation of emulated state, not
a firmware implementation or an exact reproduction of the UMC boundary.

Over 1,000 controller-cycle frames, the writer's first continuous audio difference
moves from sample 719,611 in frame 913 to sample 729,557 in frame 926. The retained
firmware first differs at sample 729,945 in frame 926. The writer's total matching
continuous stereo samples decrease from 742,912 to 735,951 under the intervention;
the retained firmware has 739,999. In this trace all captured video and VRAM frames
match UMC for both writer runs. The intervention occurs in frame 900, so earlier
frames are unaffected. Frame-buffered audio mismatch counts are 65 without the
intervention and 71 with it; sample-aligned counts above avoid conflating buffer splits
with waveform differences. Applying the same intervention to the retained compositor
moves its first continuous audio difference from frame 926 to frame 925. This supports
an interaction between upstream phase and the writer, rather than a generally safe
phase adjustment. It does not establish a callback-safe `$F01E` fix or corpus impact.

Following the Pipemania writer intervention above, the IRQs in frame 913 are six
clocks late at the first sound update, and all twelve corresponding AY writes are
six clocks late. A second diagnostic intervention adds six clocks to SWK IRQ age at
66,457,636. The next IRQ and all twelve writes then occur at the UMC clocks.
The first continuous audio difference moves from sample 729,557 in frame 926 to
sample 738,061 in frame 936, with 758,796 of 788,716 stereo samples matching instead
of 735,951. All 1,000 captured video and VRAM frames still match. This modifies
emulated IRQ state and demonstrates sensitivity; it is not a proposed emulator fix.

A later intervention just before the next frame-913 IRQ can change its acceptance
but does not improve the frame-926 first audio difference. Correcting phase before
the sound update is therefore consequential in this trace. The earlier phase offset
persists through matched-duration `$F027` calls in frames 902, 903, and 909; the
frame-909 calls both take 41,318 clocks and one IRQ. The evidence does not isolate
which preceding service or callback causes the residual offset, or establish corpus
behavior. The next target is the first divergence of IRQ acceptance and relevant
caller state between the frame-900 intervention and that sound update.

A further Pipemania diagnostic adjusts IRQ age by four clocks at 65,572,870, after
the frame-900 intervention. It aligns the next `$F01E` IRQ acceptance at 65,572,886.
The `$F021` call begins at 65,590,492 on both sides; its next IRQ differs by four
clocks, but the subsequent cartridge IRQ realigns. IRQs remain aligned through the
frame-903 compositor call and until frame 909. The frame-909 `$F027` calls both
start at 66,147,854 and return at 66,189,172, yet SWK accepts their IRQ at
66,162,734, four clocks before UMC. In the independently authored writer prototype,
the interrupted boundary is inside the large-object background capture row, immediately
before its timing padding. An earlier attribution to small-object source loading was
incorrect: it confused equal offsets in different firmware segments. The paired UMC
address is only a black-box observation and is not interpreted as firmware implementation.

A third diagnostic change delays the frame-909 acceptance to 66,162,740, two clocks
after UMC. This leaves frame-913 sound writes six clocks late and the first audio
difference at sample 729,557 in frame 926. Aligning the frame-909 IRQ precisely has
not yet been achieved by this perturbation: tested adjustments jump over the desired
instruction boundary. These interventions establish a concrete independent
compositor boundary to investigate, not a game-specific fix.

In the writer prototype, moving the large background-capture row's `PHA` between
`INX` and `INY` preserves the row's total instruction time and LCD access order. With
the two preceding Pipemania IRQ interventions, it moves frame-909 acceptance from
66,162,734 to 66,162,736, versus UMC at 66,162,738. The following IRQ and the
frame-913 sound-update IRQ then match UMC; the first continuous audio difference
moves from frame 926 to 936, and matching stereo samples rise from 740,011 to 758,796.
All 1,000 captured video and VRAM frames match UMC. This result remains conditional
on diagnostic IRQ adjustments and uses the unretained compositor prototype.

Without interventions, the Pipemania pair-comparison row is unchanged by the reorder.
Six additional 1,000-frame title comparisons (Box Forum, Mars Voyage, Tough Guy,
Incantational Couple, Magic Jigsaw, and Kung-Fu Fighter) show unchanged first controlled
LCD, VRAM, and audio differences and unchanged controlled LCD, VRAM, and audio match
counts compared with the writer prototype. This subset does not establish full-corpus
or callback equivalence. The reordered stack operation changes callback-visible state
at some instruction boundaries and requires further assessment before retention.

The capture reorder also assembles against the current retained firmware without
moving other code. A 2,000-deadline synthetic large-object case with a callback that
returns immediately changes IRQ acceptance at 114 deadlines. Both versions match
UMC acceptance at 1,042 deadlines, with no matching cases gained or lost; all call
durations match UMC. At deadlines where the two SWK versions accept IRQ at the same
clock, the recorded callback-entry X, Y, stack pointer, carry, and overflow do not
differ. This single shape and callback do not establish complete callback equivalence.

With the two Pipemania phase interventions described above, both retained firmware
and the stand-alone reorder first differ in continuous audio at sample 728,830 in
frame 925, with 732,976 matching samples. Thus the demonstrated improvement at this
boundary depends on the experimental writer, and the reorder alone has not yet shown
a game-level benefit. Six 1,000-frame standalone comparisons (Box Forum, Mars Voyage,
Tough Guy, Incantational Couple, Magic Jigsaw, and Kung-Fu Fighter) have unchanged
reported controlled LCD, VRAM, and audio metrics versus retained firmware.

The complete 62-cartridge, 1,000-frame UMC pair sweep of the stand-alone reorder
changes the reported rows for three titles. Cosmic Fighter loses two controlled VRAM
matches (995 to 993) and 24 audio matches (721 to 697), with unchanged first later
departures. Galaxy Invaders loses 27 controlled LCD matches (972 to 945) and five
controlled VRAM matches (985 to 980), while gaining 19 audio matches (487 to 506);
its maximum pixel, VRAM, and audio differences increase. Treasure Hunter gains two
audio matches (982 to 984) and its first later audio difference moves from frame 797
to 801, with unchanged video row. The other 59 titles' video and audio report rows are
unchanged. These are aggregate row comparisons, not proof that every underlying frame
is identical. No earlier first departure is introduced in these reported rows. The
reorder is not retained: the small Treasure Hunter gain and conditional writer result
need to be weighed against the observed downstream losses and other timing work.

Galaxy Invaders' first controlled LCD frame lost by the standalone capture reorder
is frame 453: retained SWK matches UMC, while the reorder has three different pixels.
The first IRQ divergence between the two SWK versions occurs in a frame-67 `$F027`
background capture: UMC accepts at 4,784,246, retained SWK at 4,784,242, and the
reorder at 4,784,244. The next IRQ in the same call is UMC 4,817,016, retained SWK
4,817,010, and reorder 4,817,020. These two acceptance points are closer to UMC with
the reorder, although that alone does not establish that all capture timing improves.

At the frame-453 call, UMC enters `$F027` at 32,917,898; retained SWK enters 32 clocks
later and the reorder 112 clocks earlier. All three calls take 41,924 clocks and
finish the frame with matching VRAM. A diagnostic pause of 80, 112, or 144 master
clocks at the reordered call entry clears the three-pixel difference; a 32-clock pause
does not. The 112-clock pause aligns entry with UMC. This advances hardware without
executing CPU instructions, and is not a firmware fix. It establishes that the lost
frame is sensitive to call timing and progressive display sampling, not a persistent
frame-end VRAM difference; it does not prove which earlier event caused the phase shift.

Matching the reordered run's IRQ age to retained SWK at the frame-69 return temporarily
realigns subsequent IRQs, but a new divergence occurs within another `$F027` call in
frame 170. Both calls begin and end together; their differing acceptance clocks are
12 and eight clocks late relative to UMC, respectively. The frame-453 loss remains
after this intervention. The capture reorder can affect repeated calls, so a single
phase correction cannot isolate the whole downstream chain. These observations favor
continuing to study capture IRQ boundaries and caller phase together; they do not
justify retaining this specific reorder without broader timing and callback evidence.

Galaxy Invaders' retained and reordered SWK IRQ streams diverge in the frame-67
capture, realign by frame 85, diverge again in frame 170, and realign in frame 178.
They also realign after a frame-216 difference. The streams diverge again in frame 285,
then progressively separate through later calls and cartridge execution. This is not
a single phase shift carried unchanged from frame 67. At frame 453 the reordered call
is 144 clocks earlier than the retained call, matching the difference in their offsets
from UMC. These observations compare IRQ acceptance times, not entire machine state.

The last equal UMC/retained IRQ before frame 285 occurs in frame 220 at 15,958,774.
The next IRQ is two clocks late under SWK. Both enter the following frame-221 `$F027`
call at 15,992,980 with identical A, X, Y, and status, but SWK's IRQ age is two clocks
less. The first IRQ inside that call is two clocks early, and the five-IRQ call returns
at the same clock on both sides with SWK's IRQ age six clocks greater. A diagnostic
adjustment to match IRQ age at entry does not change that first acceptance: SWK's
instruction boundaries straddle UMC's acceptance clock. A separate diagnostic delay
of that IRQ by two or four clocks changes its acceptance from 16,024,316 to
16,024,320, two clocks after UMC, but the frame-453 LCD match remains. These are
state interventions, not production changes, and do not establish a complete fix.

During frames 348–423 the trace records 160 paired `$F02A`/`$F02D` calls, all entering
at the same absolute clocks under UMC and reordered SWK, while IRQ acceptance phase
differs. In a separate synthetic 31-column by 100-row fill, 128 IRQ deadlines per
plane, spaced 256 master clocks apart, produce identical first IRQ acceptance, timed
LCD address/data signatures, and complete duration between UMC and retained SWK.
Callbacks were disabled. This sample supports treating the incoming IRQ phase as the
current lead; it does not prove rectangle-fill timing for all shapes and deadlines.

#### Matching the first large-object write

In Galaxy Invaders, the first controlled LCD difference was two pixels on row 130 in
frame 22. UMC writes plane-1 VRAM address `$104B` at clock 1,535,614, 18 clocks before
the LCD sample. SWK wrote the same value at 1,535,632, coinciding with the sample.
Earlier writes in the same object were two clocks late at the start, and the column
and plane transitions increased the lag. The retained correction clears V directly in
the large writer setup and spends the saved CPU cycle on its final scratch store.
SWK now writes the disputed byte at 1,535,630 and matches the frame. The next controlled
LCD difference is frame 32. The experimental capture reorder still loses frame 453
when combined with this change. The retained firmware matches UMC at frame 453.

The first output write matches UMC in 896 masked synthetic runs of the 16-row path.
These cover 128 combinations of record, horizontal shift, and source/position wrap
for each of seven tile selectors. All 1,792 large- and small-object cases have matching
total durations. The prototype test checks the revised first-write clocks of 20,862
and 24,468 and all 96 write timestamps in the two large cases. Within-column cadence
is 46 clocks. Column transition gaps remain 78/78/82/78/78 clocks versus UMC's
76/70/76/76/70. UMC timings come from observable emulator events using the local
user-supplied firmware and cartridges.

The complete 62-cartridge, 1,000-frame controller-cycle sweep changes reported rows
for 16 titles. Raw LCD/VRAM matches are 55,357/55,332, down six and one. Controlled
matches are 61,226/61,415, down seven and three. Audio matches rise by 16 to 41,636.
Galaxy Invaders loses six controlled LCD and three controlled VRAM matches overall
while gaining 20 audio-buffer matches. Its continuous first audio difference
stays at sample 25,134, with 75 fewer matching stereo samples. Devil Castle gains
three controlled LCD, seven controlled VRAM, and 15 audio matches. Cosmic Fighter
gains three controlled LCD matches and loses 20 audio-buffer matches, while gaining
1,868 matching continuous samples at the same first waveform difference. Treasure
Hunter clears its sole later LCD difference and gains two audio matches. Box Forum
has the same first departures and match counts, with larger maximum later video
differences. Pipemania's report and checked continuous samples are unchanged.

Magic Jigsaw's first later VRAM difference moves from frame 88 to 13. In frame 13
one byte at plane-0 address `$05AD` crosses the frame boundary. The call starts 20
clocks ahead of UMC and has the same 107,034-clock duration. A diagnostic 20-clock
pause at call entry clears the byte difference. The frame pixels agree even without
the pause. Incantational Couple's first continuous waveform difference moves from
sample 172,940 (frame 220) to 170,345 (frame 217), with 637 more matching stereo
samples overall. The first IRQ shift between the two SWK runs occurs inside the
large writer in frame 153. Nightmare of Santa Claus reports two fewer matching audio
buffers and a frame-780 first buffer difference, previously frame 953. Its entire
continuous waveform still matches UMC. These regressions leave caller phase and
column timing open. The firmware SHA-256 is
`df8bac0e12ee2db666da64c358b9f3aed5c4392d4a8ccbf0863da039e6758eee`.

#### Magic Jigsaw capture IRQ timing

Moving an existing NOP ahead of the stack pair in large-object background capture
changes instruction boundaries while preserving the ordered LCD accesses and total
row duration. In Magic Jigsaw, the frame-9 compositor IRQ moves from two clocks
early to two clocks late compared with UMC. By the next frame the IRQ and cartridge
execution align. The frame-12 compositor enters at UMC's clock and frame-13 VRAM
matches. The next controlled VRAM difference moves from frame 13 to 19. Controlled
LCD and VRAM matching frames rise by 53 and seven. Continuous audio first differs
at sample 17,043 in frame 23, instead of sample 12,778 in frame 17. Matching stereo
samples increase from 331,609 to 335,781 out of 788,716.

The complete 62-cartridge, 1,000-frame UMC sweep yields 61,287 controlled LCD and
61,426 controlled VRAM matches, gains of 61 and 11. Raw LCD and VRAM matches are
55,418 and 55,342. Audio-buffer matches fall by 26 to 41,610. Mighty Tank's first
later LCD and VRAM differences move from frames 260 and 160 to 333 and 231. Box
Forum gains one controlled LCD and VRAM match. Devil Castle gains eight LCD and two
VRAM matches. Cosmic Fighter loses two matches in each video measure. Kill Shot
loses 43 audio-buffer matches with its first difference unchanged at frame 71.
No title has an earlier reported first later LCD, VRAM, or audio difference. These
are per-frame comparisons and include silence. The firmware SHA-256 is
`77659a604ee5c900515623dc10155616b87707eee3f0430ab22089e8974e7218`.

#### Fortune 'n Luck audio phase

In the 1,000-frame controller-cycle UMC/SWK comparison, all 1,000 controlled LCD
and VRAM frames match. Audio first differs at frame 17, and 16 frame buffers match.
A continuous stereo comparison first differs at sample 12,070 and finds 12,424 of
788,716 samples equal. The entry clock and audio sample phase match. These are exact
sample comparisons and do not measure perceptual similarity.

The frame-17 sound update follows an IRQ accepted 20 master clocks early under SWK.
All nine corresponding AY writes also occur 20 clocks early, with matching register
numbers and values. The preceding `$F027` calls enter and return at the same clocks
under both BIOSes, but their IRQ acceptance differs. For example, the frame-10 call
returns at clock 669,320 with SWK's IRQ two clocks early. Later calls and cartridge
execution accumulate more IRQ phase difference before the first audible mismatch.

As diagnostic interventions, subtracting two clocks from SWK's IRQ age at the
frame-10 compositor return, or subtracting 12 clocks at the frame-15 compositor
entry, aligns the frame-17 IRQ and all nine AY writes. Both interventions move the
first continuous audio difference to sample 64,585 in frame 83 and increase matching
samples to 124,448. Other tested interventions at the frame-13 return and frame-16
entry give the same result. These temporary IRQ-age changes establish sensitivity
to the incoming phase and do not establish a firmware fix. Four temporary large
capture instruction schedules leave the complete Fortune 'n Luck report row unchanged.
The next divergence at frame 83 and the IRQ boundaries in the earlier calls remain
open. The experiment used UMC as a black box and retained no generated traces.

The first Fortune 'n Luck compositor IRQ discrepancy occurs in the frame-10 call
while SWK scans background records. Both calls enter at clock 655,034 and return at
669,320. UMC accepts the IRQ at 655,214 and SWK at 655,212. Four temporary schedules
moved one to four existing NOPs from the end of `$F027` to before the redraw scan.
The four-NOP schedule moved Fortune's first differing audio buffer from frame 17 to
51 and raised matching audio buffers from 16 to 184, while keeping all controlled
video and VRAM frames equal. It also moved Magic Jigsaw's first LCD difference from
frame 20 to 14 and Galaxy Invaders' first LCD and audio differences from frames 32
and 33 to 22 and 17. The other schedules also caused earlier departures in these
callers. These are 1,000-frame controlled comparisons of four titles.

A further temporary schedule moved a NOP from the scan helper before the redraw scan
and balanced the code layout using later padding. It produced 30 matching Fortune
audio buffers, with the first difference still at frame 17. Galaxy Invaders lost 14
controlled LCD and two VRAM matches. None of these schedules was retained. The scan
boundary remains a concrete target, and future work must preserve the observed redraw
and output event phases across callers. No full-corpus sweep was run for these rejected
experiments.

- Local experiment: Box Forum, UMC versus SWK firmware SHA-256
  `cdca56189349bf5f844b294d418b4e9513be590dbb41cc46fbdd97552ee88561`, the standard
  controller-cycle schedule, 50 post-entry frames. No buttons are pressed in this window. Both
  reach entry at the same master clock, frame and IRQ phase. The display trace uses the current
  entry-display and `$F000` controls; the raw audio first mismatch is also reproduced. Times below
  are master clocks relative to entry, not physical measurements. Temporary traces contain derived
  event metadata and are not retained in the repository.
- The first audio mismatch is frame 42, stereo sample index 351 (zero-based); 438 of that frame's
  789 stereo samples differ. Frame-boundary audio matches through frame 41. The first differing
  AY write timestamps occur in frame 28: matching cartridge writes are six clocks earlier under
  SWK. In frame 35 the corresponding channel-B period and mixer writes are 14 clocks earlier;
  in frame 42 the matching writes are also 14 clocks earlier. Channel B has already acquired a
  different oscillator phase before it becomes audible at the frame-42 mismatch.
- In the `$F027` call returning in frame 35, both runs start at 2,359,976 and return at 2,456,790,
  taking 96,814 clocks and two IRQs. The second IRQ is accepted at 2,424,818 under UMC and
  2,424,804 under SWK, leaving IRQ ages of 31,972 and 31,986 at the common return. As a diagnostic
  intervention, setting only SWK's IRQ age to UMC's at that return aligns the frame-35 and frame-42
  AY write timestamps and leaves every audio sample equal through frame 50. The same intervention
  at the previous `$F027` return in frame 24 also leaves audio equal through frame 50. Separately,
  aligning the frame-42 IRQ by adding 14 clocks aligns its AY writes but does not fix the audio;
  additionally matching channel B's oscillator counter and level at that IRQ does. These private
  state interventions demonstrate sensitivity, not a proposed machine or firmware fix.
- The controlled LCD output first differs at frame 45: ten pixels on rows 16 and 19 differ while
  frame-boundary VRAM matches. The `$F027` call starts at 3,146,494 under UMC and 3,146,474 under
  SWK, and both finish after 96,814 clocks. At plane-0 VRAM address `$0211`, the respective writes
  occur at 3,156,556 and 3,156,930, straddling the row-16 scan at 3,156,766. At `$0272`, writes
  occur at 3,157,998 and 3,158,282, straddling the row-19 scan at 3,158,224. These two scan crossings
  account for the eight and two differing pixels. The corresponding writes have the same destination
  order; SWK's internal write phase differs despite the matched total call duration.
- A diagnostic 20-clock delay at SWK's frame-44 `$F027` entry leaves the ten pixels different.
  Matching IRQ age at the frame-35 return aligns the next `$F027` entry exactly and removes the
  frame-42 audio mismatch, but still leaves the same ten pixels at frame 45. Thus the observed
  audio path runs through `$F027` IRQ acceptance and later sound/oscillator phase, while the video
  path also depends on the service's internal write schedule. They share a service and timing
  context, but the interventions do not establish that fixing either phase alone fixes both. No
  firmware change was made; caller-shaped timing work and a full corpus comparison remain needed.

### Rejected large-object boundary adjustments

- A zero-shift large-object trial moved one CPU cycle from the post-source phase into source setup,
  keeping the uninterrupted total duration and the existing synthetic firmware suite unchanged. It
  changed instruction boundaries generally, without adding a game-specific delay. In Box Forum's
  1,000-frame controller-cycle run, the first audio mismatch moved from frame 42 to 190 and matching
  audio frames rose from 337 to 546. Its raw LCD matches fell from 986 to 985; VRAM matches stayed
  at 990, but the post-match maximum VRAM difference increased from four bytes to eight.
- The full 62-cartridge, 1,000-frame UMC/SWK comparison used candidate SHA-256
  `6407b1970638a9ffd29b2a91fa265a05d16734e345832c328c36eaecd33bbfbe`; the current baseline is the
  hash above. Aggregate audio matches fell from 40,913 to 40,749: six cartridges gained and eight
  lost, including Mars Voyage 764 to 341 and Devil Castle down 88. Nightmare of Santa Claus gained
  157, in addition to Box Forum's 209. Raw LCD matches rose from 55,283 to 55,286, while VRAM
  matches fell from 55,266 to 55,264. Mars Voyage lost 21 LCD and 13 VRAM matching frames and
  gained visible and VRAM differences after having no later differences in the baseline. Controlled
  LCD and VRAM totals changed from 61,152/61,350 to 61,155/61,348. These are output tradeoffs,
  not evidence of universally improved timing.
- A synthetic large-object, zero-shift IRQ deadline sweep compared UMC, baseline and the candidate
  at 501 deadlines from 12,000 through 22,000 clocks in 20-clock steps. The candidate was closer
  to UMC in 93 cases, farther in 109 and unchanged in 299. At deadline 12,060, UMC and the candidate
  accepted at 12,064 clocks while baseline accepted at 12,062; other deadlines regressed. This
  finite probe confirms mixed interrupt-boundary effects despite passing the existing cases.
- An unconditional large-object trial, SHA-256
  `2274a7171c6727109d7f100b53ea54b86e474c25ca92d89034fda783bd120fb6`, failed an existing synthetic
  IRQ boundary and reduced aggregate audio matches to 40,613; Mars Voyage lost 502 audio matches.
  A second-plane variant also failed that boundary. A zero-shift trial moving timing in the other
  direction passed the synthetic suite and raised Box Forum audio matches only to 401, while Mars
  Voyage still fell to 341 in a 1,000-frame targeted comparison. None of these trials is retained.
- As a more informative next target, an identical-entry, IRQ-masked synthetic large-object replay
  compared ordered source reads. In the baseline, the first source read occurs 204 clocks after
  UMC's corresponding read; offsets at reads 8, 16, 24 and 32 are 238, 288, 322 and 614 clocks
  late, respectively (zero-based indices). The zero-shift candidate moves those reads another two
  clocks later. Both complete the synthetic call in the same measured duration as UMC. Matching
  the distribution of source traversal work, rather than adding another isolated IRQ-boundary
  adjustment, is the next evidence-driven route; event phase, all caller shapes and the full corpus
  still need validation.

### Large-object tile fetch timing

The optional byte selector in `gamatebiosf027phase` varies the synthetic object while preserving
the default `$80` probe. Use a local UMC image as the reference. The diagnostic records address and
clock events from black-box execution and does not inspect the authentic implementation.

| UMC boundary in the synthetic large-object probe | Base master clocks |
| --- | ---: |
| Service entry to first plane-0 tile, ordinary fixture | 9,504 |
| Service entry to first plane-0 tile, wrapped fixture | 11,544 |
| Each subsequent plane-0 tile | 658 |
| Last plane-0 tile to first plane-1 tile | 676 |
| Each subsequent plane-1 tile | 680 |

Each interval ends at the first source read of its destination tile. Add 32 master clocks per
group of 32 in that tile's wrapped eight-bit selector. For intervals between tile starts, also add
two master clocks per indexed page crossing among the previous tile's eight source reads. The
tile order is `s, s+2, s+1, s+3` on each plane. The fixture's initial offsets include the
different record indices and capture geometry. The model predicted all 4,080 tile starts, covering
255 active selectors in each of the two IRQ-masked fixtures. A starting selector of `$FF` disables
the record and is excluded. A later tile selector can still wrap through `$FF`.

A trial cleared both spill columns after both source fetches and moved the saved time to the
post-fetch interval, preserving the tested call duration. With selector `$80` it narrowed the
first plane-1 read's lateness from 614 to 218 clocks, but the final plane-1 tile started 264 clocks
early. This exposes the cost distribution within each plane, which moving the spill clear alone
cannot reproduce.

The version that passed the existing firmware prototype suite brought Box Forum's frame-35
IRQ from 14 clocks early to six clocks early, after which the next cartridge IRQ matched UMC.
The first audio mismatch moved from frame 42 to 82 and audio matches rose from 337 to 352 over
1,000 controller-cycle frames. The ten differing LCD pixels in frame 45 remained. Mars Voyage
fell from 764 to 341 matching audio frames and developed controlled LCD and VRAM differences at
frames 363 and 343. A variant preserved Mars Voyage's audio count at 764 but still introduced
LCD and VRAM differences and missed an existing synthetic IRQ boundary by four clocks.
No spill-clear change was retained.

The prototype-passing trial (SHA-256
`8b4bdc2340b085bfa04664ad74330d530ed9708e557929e95978249302ef7447`) completed all 62 cartridges
for 1,000 controller-cycle frames against UMC. Audio matches fell from 40,913 to 40,686, with
eight titles gaining and five losing. Nightmare of Santa Claus gained 159 and Magic Jigsaw gained
68, while Mars Voyage lost 423 and Devil Castle lost 88. Raw LCD/VRAM matches moved from
55,283/55,266 to 55,269/55,258 and controlled matches from 61,152/61,350 to 61,138/61,342.
Magic Jigsaw gained 20 LCD and four VRAM matches, while Mars Voyage lost 21 and 13, respectively.

### Distributing the large-object selector cost across both planes

A separate large-object prototype uses the selector's upper three bits to advance the graphics
page once per 16 CPU cycles on either plane. It clears the two spill columns after the fetches and
redistributes fixed work before the composite and writer. Small objects and background redraws
still use their existing tile lookup. The split helper fits into gaps in the 4 KiB layout.

An initial loop was two CPU cycles short for every nonzero selector group because both the entering
branch and the final iteration took the shorter path. Balancing those exits removed the
selector-dependent timing error. The prototype then matched total duration and ordered source reads
and VRAM writes in the four IRQ-masked synthetic shapes for all 255 active selectors. For the
ordinary large object, the eight tile-start offsets became independent of selector. With the
subsequent IRQ timing adjustments they are +102, +82, +78, +58, +82, +40, +14 and −28 master clocks
relative to UMC. For comparison, the baseline ranges from +132 to +614 at selector `$80`.

Two follow-up adjustments moved a setup boundary by two master clocks and moved six clocks from
after the horizontal shift to its single entry. Placing the latter adjustment inside the repeat
loop initially changed the per-shift duration and failed the combined compositor test. Moving it
outside the loop preserved that duration and passed all existing firmware prototype tests,
including the large-object IRQ cases at 15,604 and 20,432 master clocks.

In 1,000-frame controller-cycle runs, the revised prototype moved Box Forum's first audio
difference from frame 42 to 123 and raised matching frames from 337 to 393. Box Forum lost one
LCD match and gained one VRAM match. Mars Voyage retained its raw and controlled display
matches and lost six audio matches (764 to 758). From identical UMC call entries, the existing
impact diagnostic produced identical baseline and candidate reports for all 128 masked/live
Box Forum replays and all 16 Mars Voyage replays. Those reports cover ordered LCD activity,
captured display and checked return state. They do not measure IRQ acceptance timestamps or
audio during continuous execution.

All three firmware variants completed the 62-cartridge, 1,000-frame controller-cycle sweep.
The first timing variant lost 420 matching audio frames, including 497 in Mars Voyage. The
variant with only the source setup adjustment gained 121 audio matches overall but missed the
20,432-clock synthetic IRQ boundary. The final version passes that boundary and is retained.
Its SHA-256 is `9bbee029d3b5b3edc87d08ed1919e607512c74708ac8214b8609daef977fed62`.

The retained version increases matching audio frames from 40,913 to 41,122. Seven cartridges
gain and nine lose. Nightmare of Santa Claus gains 161, Box Forum gains 56 and Kill Shot gains
52, while Devil Castle loses 81. Raw LCD/VRAM totals rise from 55,283/55,266 to 55,290/55,291
and controlled totals from 61,152/61,350 to 61,155/61,375. Brick Blaster gains eight raw LCD
matches and Galaxy Invaders loses eight. The prototype regression checks that an increase of
four selector groups adds 128 clocks per tile on both planes. It passes with the new firmware
and fails with the baseline. The remaining ordinary tile-start offsets and cross-title output
differences leave fixed setup and general IRQ phase open.

## Entry display neutralization in paired comparisons

The paired UMC/SWK comparison now clears VRAM and progressive LCD history at cartridge entry in
both controlled machines, in addition to controlling later `$F000` artwork writes. This preserves
each machine's entry timing and scan phase but also removes any non-artwork entry VRAM contents.
It is a changed diagnostic counterfactual, not a firmware change or an accuracy improvement.

Across all 62 cartridges for 1,000 controller-cycle frames, raw video and audio results were
unchanged. Controlled LCD matches rose from 59,344 to 61,152 and VRAM matches from 59,367 to
61,350; all 62 cartridges gained matches in each measure, with no losses. The earlier figures
controlled `$F000` only and remain valid for that narrower experiment. The current method and
per-cartridge results are in the [replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md#umc-versus-swk-current-62-cartridge-input-comparison).

## Historical Witty Apee `$F00F` write-order correction and rejected cursor experiment

- Compared UMC and SWK with Witty Apee using `gamatebiosprobe`, `gamatebioscalls`, and
  `gamatebioscompare`.
- Witty Apee's first `$F00F` call showed 838 UMC LCD writes versus 829 in SWK, despite equal
  15,930-master-clock duration and 775 cleared VRAM bytes. The ordered UMC behavior is one control
  write with row increment enabled, then 31 columns, each selecting row `$E6` and its column before
  25 zero data writes. This covers plane 0, rows `$E6-$FE`, columns 0-30 and ends at `$1FFE`.
- SWK now emits that ordered sequence and retains the measured VRAM coverage, scratch results,
  return state and 15,930-clock duration. The synthetic prototype test checks all 838 register
  events and their order. The UMC/SWK Witty 1,000-frame comparison did not improve: it still matches
  LCD through frame 2 before differing at frame 11, and VRAM through frame 6 before differing at
  frame 23. Therefore `$F00F`'s prior ordering discrepancy was real but was not sufficient to
  explain the observed desync.
- Same-entry replay identified the next target in Witty's third `$F027` call, entered at frame 8.
  With IRQs masked, UMC and SWK both take 138,014 clocks, emit the same 1,912 ordered LCD values,
  and produce the same VRAM output, but the redraw event phase differs: first control 166/164,
  first selector high-address 226/260, last selector low-address 694/1,016, and first redraw data
  write 934/1,328 master clocks (UMC/SWK). Selector-row spacing is 50/84 clocks. The captured
  frame differs in this same-entry replay. At the time, this supported the large-redraw selector
  traversal as a correction target, without proving it was the only cause of the uninterrupted
  frame-11 divergence.
- At this stage, the next proposed work was to reduce selector-row traversal overhead while
  preserving selector/address/read/store order, call duration, and IRQ-visible behavior. The
  subsequent large-object source/writer retiming is recorded under
  [Magic Jigsaw's compositor frame split](#magic-jigsaws-transient-compositor-frame-split).
  That change improves the aggregate corpus and closes Magic Jigsaw's original split; it does not
  eliminate Witty's mismatch: the refreshed comparison first differs again in LCD at frame 16
  and in VRAM at frame 23.
- Rejected large-redraw cursor-loop experiment: a temporary rewrite used the current row address in
  Y and precomputed each column address, then restored the 138,014-clock masked duration with 67
  CPU cycles after capture. It reduced selector-row spacing from 84 to 60 clocks and moved the
  first redraw data write from 1,328 to 1,194 clocks, but moved the first selector high-address
  write later (260 to 286, versus UMC's 226). Witty's first LCD/VRAM divergence frames stayed 11/23.
  In the 1,000-frame controller-cycle pair, raw video/VRAM matching counts changed 789/822 to
  789/825, maximum pixel difference rose 123 to 134, and `$F000`-controlled matching counts changed
  937/971 to 936/974. The masked frame mismatch and 1,132-clock maximum event-time difference in
  the same-entry `$F027` replay remained; a focused IRQ case also accepted at 844 instead of UMC's
  842 master clocks. The rewrite was discarded because the results were mixed and it regressed a
  tested IRQ boundary. This does not invalidate the measured selector traversal mismatch; it shows
  that moving arithmetic alone is not a sufficient correction.

## Independently authored startup presentation

- First-frame follow-up using local UMC and Bit BIOSes and four cartridges read in place:
  Brick Blaster, Famous 7, Insect War and Dinosaur Park. At `$6020`, the authentic progressive
  framebuffer has 1,225 nonblank pixels where SWK's framebuffer is blank, and entry VRAM differs
  in 698 bytes.
  The first post-entry frame includes this already-rendered boot output, not just pixels generated
  after cartridge entry.
- A diagnostic-only intervention suppressed the 16,384 writes in SWK's two late boot clears,
  while retaining their instruction timing, LCD-address updates and all other execution. With
  normal zeroed reset VRAM, this preserved the same entry VRAM as the existing SWK boot but
  left 73 additional SWK artwork pixels in the entry framebuffer. Against either authentic
  revision, first-frame pixel differences increased by 73 for each of the four sampled games:
  Brick Blaster 1,392 to 1,465; Famous 7 and Insect War 1,225 to 1,298; Dinosaur Park 1,271 to
  1,344. Thus the late clear contributes to SWK's blank entry framebuffer, but removing its
  writes does not eliminate the measured mismatch: the independent artwork differs from the
  authentic boot display. This intervention is not a literal firmware deletion or a timing
  validation of one.
- In-memory entry-state substitutions further separated the sampled Brick Blaster first frame:
  replacing only SWK's framebuffer with UMC's reduced 1,392 differing pixels to 167; replacing
  only VRAM reduced it to 1,225; replacing framebuffer, LCD accumulation and VRAM together
  yielded zero. The same combined substitution left 37 differing pixels in Dinosaur Park,
  so pre-entry display contents do not explain every first-frame difference in every title.
  Replaying an identical UMC entry state with only the resident BIOS changed to SWK produced
  identical first frames for all four titles; this does not isolate which of the other entry
  state or phase differences caused Dinosaur Park's remaining 37 pixels. Starting SWK with a
  diagnostic nonzero VRAM fill and suppressing its clear left 16,320 bytes different from normal
  SWK at entry. The existing clear is retained: arbitrary VRAM contents have previously changed
  cartridge behavior, and neither its removal nor these limited counterfactuals establish
  hardware compatibility.
- Local experiments with the previously blank SWK artwork found no nonblank output in the first
  100 post-entry frames of Famous 7, One Million Whys and QuizFighter; both authentic revisions
  produced nonblank output in all 100. The tests used the local user-supplied cartridges and
  BIOSes read in place. These observations motivated visible startup artwork, not reconstruction
  of the authentic assets.
- A purpose-drawn 32-by-8 SWK mark and geometric symbol occupy 32 previously reserved bytes.
  Reset draws the mark in both planes before the boot wait and redraws it after clearing VRAM;
  `$F000` draws the same mark. The first post-entry progressive LCD frame may still be blank.
  The three titles above now have nonblank output in 99 of their first 100 post-entry frames.
- Two new boot draws initially delayed entry by 6,568 master clocks. Shortening the final boot
  delay restored the previous entry phase. The image remains 4 KiB and later service placements
  remain fixed. Four bytes of the reserved artwork area and one separate vector-gap byte remain.
  `$F000` retains its 3,278-master-clock uninterrupted duration, but internal write phases and
  stack footprint change.
- Synthetic tests check the displayed boot frame, entry VRAM, both-plane service output and
  surrounding VRAM, flags, wrapped stacks, LCD modes, write counts and duration. Four interrupt
  deadlines with the callback disabled and a wrapped stack preserve output and service return;
  arbitrary callbacks, NMI and exact interrupt/write phase are not covered.
- Six previous/current SWK runs span 16, 32, 64, 128, 256 and 512 KiB, including the 4-in-1,
  for 1,000 frames without input. Entry phase, final PC/RAM and sampled final audio hashes match;
  retained startup artwork intentionally changes video and VRAM in some titles.
- A subsequent 62-cartridge previous/current SWK sweep used the same no-input, 1,000-frame target.
  Both builds completed 61 titles; Dinosaur Park encountered the same unsupported opcode `$73` at
  `$A16E` before frame 1,000 in each. All 62 recorded matching entry phases and endpoint PC/RAM,
  banks, scroll and VRAM position. Frame-1 and frame-60 audio hashes matched in all cases; frame-1000
  audio hashes matched in all 61 completed cases. IRQ, AY, UART and mapper activity counts also
  matched. Seven completed cases retained different final video and VRAM hashes, consistent with the
  changed artwork.
- Earlier Brick Blaster comparisons measured 989/1,000 matching no-input frames and 980/1,000
  matching controller-cycle frames after artwork neutralization. Each observed mismatch was an
  isolated frame followed by a matching frame; this does not establish CPU/audio reconvergence.
  Those measurements predate the new artwork and are not current validation.

## Bomb Blaster display comparison diagnosis

- Local, read-only runs of both Bomb Blaster dumps and the UMC, Bit and SWK BIOSes used the
  1,000-frame controller-cycle schedule in the
  [replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md#umc-versus-swk-current-62-cartridge-input-comparison).
  They used the emulator and experimental firmware at commit `277863e`.
- For the ordinary dump, UMC versus SWK matches 166 LCD and 161 VRAM frames. Frame 7 already
  differs by 70 LCD pixels despite identical frame-boundary VRAM. At frame 8, the cartridge
  calls `$F000` from `$816B` and the two BIOSes draw their different 64-byte marks. Their
  uninterrupted completed calls both take 3,278 master clocks. The call repeats at frame 337.
  At frames 10-16 the only difference is 123 pixels within x=64-94, y=140-147, corresponding
  to 64 VRAM bytes in four byte columns and eight rows. Across the run, 678 differing LCD frames
  have differences confined to x=64-95, y=140-147; ignoring that rectangle gives 844 matching
  frames. Ignoring the corresponding VRAM rectangle gives 829 matches. This deliberately
  ignores any other differences inside that rectangle too.
- In a separate causal control, immediately after frames 8 and 337 the diagnostic copied only
  those 64 VRAM bytes from the UMC machine to the SWK machine in memory. It did not alter either
  BIOS or cartridge file or retain the copied data. The ordinary dump then had 843 matching LCD
  and 829 matching VRAM frames; the alternate had 842 and 829, versus 166 and 161 without the
  intervention. This intervention is not a proposed firmware change. For the ordinary dump, the
  longest consecutive LCD mismatch run fell from 498 frames to three. Without input, the original
  comparison had five matching LCD frames, but 819 other frames differed only inside that same
  rectangle. These results identify the artwork as the dominant cause of the low raw match count.
- A separate phase control aligned SWK's entry frame-clock and LCD row/pass/clock with UMC, in
  addition to the two in-memory mark substitutions. SWK normally entered 1,024 master clocks
  earlier for the ordinary dump: frame-clock values were 57,748 SWK and 58,772 UMC; both IRQ
  timers had age 218. With both phase adjustments the ordinary dump matched 903 LCD and 930
  VRAM frames. Adjusting frame phase alone gave 838/930; adjusting LCD phase alone gave 897/829.
  These artificial phase changes can affect both frame sampling and when the scheduled input is
  applied; they do not prove an appropriate hardware or firmware fix.
- The original runs completed the same sequence of 6,228 cartridge-to-BIOS service calls. The
  first `$F000` call began 26 post-entry master clocks later under SWK; the second began 36 clocks
  later. At frame 809, even after mark substitution, VRAM matches while 196 progressively captured
  pixels differ. These observations support remaining transient timing/scan effects, but do not
  isolate every residual mismatch or prove full game-state or audio synchronization. As a context
  check, UMC versus Bit matched 911 LCD and 934 VRAM frames in the same input campaign.
- The retained corpus comparison uses a different control from the frame-boundary substitution
  above: separate machines zero BIOS-side `$F000` data writes after each writing instruction, while
  leaving interrupt-handler writes intact. In the 1,000-frame controller-cycle run this yields
  844 LCD and 829 VRAM matches for Bomb Blaster, and 843/829 for its alternate dump. Boot artwork
  and entry phase remain unmodified. The changed VRAM may affect subsequent execution, so these
  counts are supplementary counterfactuals, not raw observations.

### Current Bomb Blaster frame-8 check

Traced both Bomb Blaster dumps for the first 20 post-entry frames using UMC and the SWK image
with SHA-256 `4faf9391f580e058ae53998a97f743b9ba879d36ddb48a2ca2671873ace4569a`.
The controller-cycle schedule has its first press at frame 80, so these frames have released input.
Both dumps give the same frame-8 and frame-9 observations. These runs supersede the earlier
startup-phase and frame-7 mismatch observations for the current firmware.

- Both BIOSes enter at master clock 30,239,372, IRQ age 218, frame phase 58,772, and LCD
  row-event/clock 362/128. LCD pixels match from frame 2 through frame 7.
- In the ordinary dump, the first `$F000` call from `$816B` enters at post-entry clock 473,068
  and returns at 476,346 in both BIOSes. Each takes 3,278 clocks, writes 81 LCD registers and
  64 VRAM data bytes, and spans zero IRQs. The preceding `$F00C`, `$F00F`, `$F01E`, and `$F021`
  calls also match entry and return clocks, duration, and IRQ count.
- Frame 8 differs by 123 pixels within x=64–94, y=140–147 and 64 VRAM bytes within the
  four-column, eight-row mark rectangle on both planes. The existing diagnostic control that
  zeros BIOS-side `$F000` data writes in both machines gives equal pixels and VRAM at frame 8.
  The raw frame-8 difference comes from the independent artwork.
- Frame 9 has four additional differing pixels within x=10–15, y=67. With `$F000` controlled,
  those four pixels remain while VRAM agrees. Pixels match again at frame 10, and the controlled
  runs match pixels and VRAM through frame 20. This transient is the next output-timing target.
  Its producing service and precise write phase require a separate trace.

## Baseball entry-phase investigation

- Local read-only Baseball runs under UMC and SWK used the 1,000-frame controller-cycle schedule.
  Raw LCD/VRAM equality was 768/746 frames; the longest consecutive LCD mismatch was three frames.
  SWK entered 3,232 master clocks before UMC, although both entered 218 clocks after their last
  boot IRQ. Aligning only SWK's entry frame and LCD phase in memory raised equality to 993/994.
  This is a phase intervention, not proof of complete game-state or audio equivalence.
- SWK's first boot IRQ was accepted at 206,866 clocks for Baseball and 210,098 for Brick Blaster;
  that same 3,232-clock difference remained at cartridge entry. UMC's first two IRQ acceptance
  clocks matched between those cartridges. The independent SWK checksum's carry-dependent branch
  varies execution time before interrupts are enabled. A constant-time 16-bit accumulation and
  recalibrated boot-only waits now target UMC entry timing without moving resident services.
  The first constant-time prototype was 5,868 clocks early for both games; the final delay was
  adjusted to remove that measured difference. No authentic firmware code or cartridge data was
  copied.
- Synthetic cartridges with zero bytes, all `$FF` bytes and a 16-bit-wrapping sum of zero reach
  entry at 30,239,372 master clocks, IRQ age 218, with the existing checked entry state. The
  earlier synthetic test pattern and failed low- and high-byte checksums also pass. All five
  configured tests pass. The checksum pointer's low byte remains zero from the earlier RAM clear.
- With the same 1,000-frame controller-cycle input, Baseball now matches UMC for 993 LCD and 994
  VRAM frames, compared with 768/746 before. With no input, matches rise from 664/668 to 997/995.
  Brick Blaster's UMC comparison remains 716/717 raw and 980/983 `$F000`-controlled frames.
  For Baseball, Bit versus the new SWK gives 972/976; UMC versus Bit gave 975/979 in the same
  input campaign. The alternative phase alignment above changes input sampling and is only a
  causal experiment, not a firmware implementation.
- A 62-cartridge UMC/input comparison at 1,000 post-entry frames completed with the new firmware.
  Raw LCD/VRAM matches increased from 51,997/51,662 to 54,797/54,915 of 62,000; separate
  `$F000`-controlled matches increased from 55,862/55,536 to 58,781/58,981. Raw LCD counts
  improved in 58 games, stayed equal in one and decreased in three; VRAM improved in 57,
  stayed equal in three and decreased in two. In the controlled runs Enchanted Bricks decreased
  by 4/2 frames, Tennis by 6/3 and Witty Apee by 3/3. These are real metric regressions even
  though exact entry phase matches UMC; aggregate improvement is not a proof of non-regression.
- Both authentic revisions and SWK were also checked for Cube Up (16 KiB), Brick Blaster
  (32 KiB), Baseball (64 KiB), Fantasy Travel (128 KiB), the 4-in-1 mapper, Basketball
  (256 KiB) and Dinosaur Park (512 KiB). All seven SWK entries match UMC's master, frame, LCD
  and IRQ phase; Bit is 58 master clocks later. Their no-input 1,000-frame endpoint
  comparisons include video, VRAM, CPU, activity and sampled audio hashes. SWK's frame-1000
  video and VRAM hashes were unchanged in six games; Baseball's video changed to UMC's hash
  while its VRAM hash stayed the same. Audio hashes and some PCs/counters changed; Brick
  Blaster's sampled video, audio, PC and final RAM/VRAM hashes stayed the same.
- For the three controlled-count decreases, additional no-input 1,000-frame checks found
  unchanged old/new SWK frame-1000 video and VRAM hashes and unchanged final RAM hashes, with
  sampled audio hashes changing for Enchanted Bricks and Witty Apee. In diagnostic input-driven
  runs, setting new SWK's entry frame and LCD phase to old SWK's made all 1,000 LCD and VRAM
  frames match between the two SWK versions in each of those three games and Baseball. This
  implicates phase-dependent sampling, not a proof of complete state equivalence. The overall
  correction is retained despite the small individual count decreases.
- Entry RAM comparisons for Baseball, Brick Blaster, Dinosaur Park and Tennis found only two
  differing stack-residue bytes (`$01F8-$01F9`); their significance to other cartridges is not
  established. Timing of the startup animation and sampled audio can change.

## Volcano Panic display divergence investigation

- The 1,000-frame controller-cycle UMC/SWK comparison has 922 matching LCD frames and 917
  matching VRAM frames, unchanged by the separate `$F000` control. Both enter with the same
  master, frame, LCD and IRQ phase. The first later LCD mismatch is frame 80: eight pixels differ
  while VRAM matches. The mismatches are mostly transient; they do not establish persistent
  gameplay desynchronization.
- Paired completed-call reports show all 23 `$F01E` calls taking 26 master clocks longer under
  SWK, with identical IRQ counts for each paired call. The drift accumulates: the fourth call
  begins 78 clocks late. A diagnostic-only counterfactual held the UMC CPU for 26 clocks after
  each `$F01E` return, while advancing its devices normally. LCD/VRAM equality rose to 947/955.
  This implicates the repeated overhead as a substantial contributor, not the sole cause; the
  intervention changes interrupt and device scheduling and is not an implementation.
- Another 26 `$F015` calls each ran 16 clocks long with 256 source bytes per plane. Adding a
  16-clock UMC delay after those calls as well changed the counterfactual to 946/955, so that
  correction did not provide an additional benefit in this run. Later waits and interrupt
  placement also differ; their elapsed differences cannot simply be attributed to wait-service
  overhead. Exact internal write phases remain outside the completed-call comparison.
- Rebuilt the earlier +22-clock `$F01E` pass-marker candidate on the current boot firmware.
  Against UMC, Volcano Panic improved to 926/925 with input; against Bit it changed from 920/922
  to 921/928. In the no-input comparison against either authentic BIOS, matches changed from
  925/933 to 927/941. Baseball and Brick Blaster's input-driven UMC counts were unchanged.
  However, synthetic callback/IRQ deadline grids against each authentic BIOS reproduced eight
  previously matching cases with different VRAM contents. The candidate is not retained: a few
  additional matching frames do not justify introducing known incorrect callback results.
- Reducing the fixed `$F01E` overhead while preserving these callback results remains open.

## `$F021` completed-call timing

- Local, read-only cartridge runs and controlled comparisons with both authentic BIOS revisions
  informed an independent change to the row-literal service. The previous SWK implementation was
  44 master clocks slow in the tested uninterrupted streams. No authentic firmware code or image
  bytes were copied.
- The new terminator dispatch avoids a redundant status push/pull and does not reload X after the
  clear loop. It retains the previous clear-loop entry timing and balances the nonterminating row
  path to preserve its measured cost. The 4 KiB image, startup artwork and later service placements
  remain unchanged; changed image bytes are confined to the `$F021` implementation.
- An independent model checked 320 purpose-written streams under SWK, UMC and Bit, including
  empty streams, RAM and cartridge pointers, indexed crossings, Y wraps, decimal mode and row
  overflow. All matched duration, port values, registers, status, checked RAM and peripherals.
  SWK uses no additional stack bytes in those masked cases, versus up to two for the authentic
  implementations; this is not a claim about arbitrary stack aliases or callbacks.
- Authentic-entry replays covered 25 Volcano Panic and two Devil Castle calls against each authentic
  BIOS, both masked and live: all 108 candidate variants matched elapsed duration, IRQ count,
  ordered LCD values, VRAM, captured frames, LCD accumulation and checked return state. Masked LCD
  timestamps still ranged from two clocks early to 26 late; live Volcano Panic timestamps ranged
  from two early to 254 late.
- A purpose-written callback changing A/X/Y and a disabled-callback case were each tested at 8,000
  two-clock IRQ deadlines for one two-literal stream against each authentic BIOS. Compared results
  included returned A/X/Y/P/S, VRAM, LCD position/plane, write and IRQ counts; durations were not
  part of the match criterion. Disabled-callback matches improved from 7,978 to 8,000; enabled
  matches improved from 6,896 to 7,075, with no previously matching case regressing. A callback
  occurring after the clear can leave its X value visible at return, as in the tested authentic
  cases. Other stream shapes, callback mutations, NMI and general IRQ phase remain unproven.
- Eight previous/current SWK no-input runs spanning 16-512 KiB and the 4-in-1 completed 1,000
  frames without an unsupported-opcode report or persistent self-loop. Final video and VRAM hashes
  matched in all eight; frame-1,000 audio hashes differed in Devil Castle, QuizFighter and Volcano
  Panic. Endpoint PCs also differed in those three titles; RAM hashes differed in QuizFighter
  and Volcano Panic. These comparisons do not establish continuous audio equivalence or complete
  gameplay.
- Against either authentic BIOS in separate 1,000-frame no-input comparisons, Volcano Panic's
  matching video frames changed from 915 to 911 and VRAM frames from 903 to 894. Under a
  controller-cycle schedule they changed from 911 to 908 and from 893 to 883 respectively.
  Devil Castle's video/VRAM matching counts were unchanged in both schedules. QuizFighter's
  no-input video matches changed from 124 to 122 and VRAM matches from 15 to 14. These frame
  comparisons expose timing-dependent differences rather than proving a gameplay regression;
  audio samples were excluded from this particular comparison tool.

## Dinosaur Park bank-switch interruption and rectangle timing

- Local, read-only runs of the user-supplied cartridge and BIOSes showed the previous SWK build
  entering unsupported cartridge instructions in frame 889. UMC and Bit both completed the
  1,000-frame no-input window. Clearing SWK entry VRAM, reconstructing entry RAM, and normalizing
  entry oscillator/display phase independently did not prevent the failure.
- Address-only execution and IRQ traces located the first incorrect return after an IRQ interrupted
  a cartridge bank switch: the IRQ callback returned with bank `$01` selected instead of the
  interrupted bank `$12`. Replaying that exact in-memory state under UMC produced the same bank
  result as SWK. This identifies a timing-sensitive cartridge interaction in this emulator, not a
  general rule that the IRQ wrapper should restore banks.
- Completed-call comparisons showed repeated `$F02D` fills were two master clocks short. Correcting
  that duration alone did not prevent the failure: IRQ acceptance within the fill and other
  interrupt boundaries still differed. Controlled UMC and Bit probes of Dinosaur Park's 16×64
  rectangle showed high-address, low-address and data writes in that order. SWK previously wrote
  low before high and its writes were 12 clocks early even after the duration correction. The
  comparisons informed the independent implementation; no authentic firmware code or image bytes
  were copied.
- Both independent fill routines now issue high before low and move fixed work before the write
  loop. For the captured masked calls, every address/data-write timestamp matches UMC and Bit;
  the control write remains four clocks early. The completed loop already leaves X and Y zero,
  so the redundant final loads were removed. The plane-1 scratch store uses absolute addressing
  to recover its missing CPU cycle. The 4 KiB image and later service placements remain unchanged;
  three bytes remain in the artwork reservation.
- Synthetic IRQ probes compared UMC and Bit with previous and current SWK at every two-clock
  deadline before completion of 1×1 and 2×3 fills, with the callback disabled and with a
  purpose-written callback that changes A/X/Y. Compared output included returned registers/status,
  LCD position/plane and all VRAM. Disabled cases matched in both builds. With callbacks enabled,
  plane-0 matching deadlines improved from 79/100 to 89/100 and 147/174 to 163/174; plane-1
  improved from 72/97 to 86/97 and 139/171 to 160/171. No previously matching case regressed in
  this grid. General IRQ acceptance, other shapes, NMI and arbitrary callback mutations remain
  unproven.
- The candidate completed 1,000 and 3,000 no-input frames without an unsupported opcode, and the
  latter run ended with the same video and VRAM hashes as both authentic BIOSes. A separate
  1,000-frame input schedule also completed under the previous and current SWK builds with the
  same final video hash.
- A 62-cartridge, 1,000-frame no-input previous/current SWK sweep completed all 62 current runs;
  the previous build failed only in Dinosaur Park. Among the other 61 pairs, entry phase and
  sampled frame-1 video/audio matched. Sampled frame-1000 video and final VRAM differed only in
  Baseball; final PCs differed in 14 cases, RAM hashes in six, and frame-1000 audio hashes in 15.
  Final mapper/scroll state and AY registers matched; LCD/VRAM write counts differed in Baseball
  and Mini Golf.
- A 1,000-frame controller-cycle schedule covered seven titles spanning 16-512 KiB, including
  the 4-in-1, under previous/current SWK and both authentic BIOSes. Every run completed without an
  unsupported-opcode report or persistent self-loop; final video and VRAM hashes matched between
  SWK builds in all seven. Both SWK builds differed from the authentic BIOSes at that boundary in
  Basketball, while the other six matched both authentic BIOSes.
- In Baseball's 1,000-frame no-input comparison, matching video frames against either authentic
  BIOS increased from 190 to 664 and matching VRAM frames from 171 to 668. The candidate's final
  VRAM hash matched both authentic BIOSes; frame-boundary video, audio and CPU state still differed.

## Entry-state research informing the replacement

### Authentic BIOS cartridge-entry state sweep

- Captured serialized machine state and readable fields at `$6020` before the first cartridge
  instruction for all 62 cartridges under both authentic BIOS revisions.
- Result and use: all 124 cases reached entry. Paired BIOS captures had identical RAM/VRAM hashes.
  The established entry fields and checksum relationship are described in
  [`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md) and its conclusion
  that copied state templates are not a clean-room replacement strategy.
- Limits: this is one instruction boundary in the current emulator, not a physical bus trace.
  Invariance does not prove necessity, and the sweep does not establish post-entry service use.

The entry-phase measurements retained from the replacement analysis are:

| Entry measurement | UMC/NCR BIOS | Bit Corporation BIOS |
| --- | ---: | ---: |
| Executed instructions | 5,645,786 | 5,645,788 |
| CPU cycles | 15,119,693 | 15,119,722 |
| Master clocks | 30,239,372 | 30,239,430 |
| Frame phase | 58,772 | 58,830 |
| LCD row-event / clock | 362 / 128 | 363 / 24 |

The 58-master-clock difference leaves distinct AY oscillator/noise/envelope and audio-sample
phases, while IRQ phase is 218 in both. Both phases booted the complete collection, but Mini Golf
and Money Maze demonstrated BIOS-dependent sampling at fixed diagnostic frame numbers. These
observations informed the UMC exact-phase policy; they do not prove every untested Bit/UMC path
equivalent.

### Cartridge-entry VRAM perturbation sweep

- Local origin and method: the 62-cartridge/two-BIOS matrix was run for 1,000 post-entry frames
  with authentic, zero, `$FF`, alternating-plane, or address-derived entry VRAM; authentic and zero
  were also tested with all buttons held. Diagnostic read-before-write instrumentation and
  tests live in a separate diagnostic build. The production `gamate.c` object remained byte-identical
  to its pre-instrumentation version. `tools/gamate-vram-perturbation-summary.py` excludes expected
  VRAM/video changes from execution comparisons; focused tests verify CPU/display read-before-write
  accounting and that display blanking does not count a VRAM fetch.
- Result and use: authentic and cleared VRAM matched execution and final video in all 124 cases for
  both input conditions, as did their final VRAM hashes. The 124-case no-input comparison was
  repeated after an earlier recorded count of eight final-VRAM differences could not be reproduced;
  its temporary reports are no longer available to resolve the discrepancy.
  Across the five no-input patterns, nonzero patterns changed execution for
  seven titles and final video for two; every case had a different final VRAM hash under at least one
  pattern. The replacement policy is clear VRAM, not arbitrary VRAM; the current policy is in
  [`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md).
- Limits and legal boundary: deterministic 1,000-frame emulator paths are not exhaustive or physical
  power-on evidence. Reports retain derived counts and hashes, not ROM, BIOS, VRAM, or framebuffer
  payloads.

The detailed matrix and read-before-write findings moved from the replacement analysis are:

| Comparison | Cases | Execution differences | Final-video differences | Final-VRAM differences |
| --- | ---: | ---: | ---: | ---: |
| Authentic versus cleared, no input | 124 | 0 | 0 | 0 |
| Authentic versus cleared, all buttons held | 124 | 0 | 0 | 0 |
| All five patterns, no input | 124 | 14 (7 titles under both BIOSes) | 4 (2 titles under both BIOSes) | 124 |

Only the 16 KiB entry VRAM was replaced; all other entry state remained authentic. Execution
comparisons include final CPU/RAM/mapper/LCD-address state, audio/peripheral activity, controller
behavior and relevant counters, excluding video/VRAM hashes. Hash equality at frame 1,000 does
not establish identical intermediate displays.

Sixteen unattended titles and fifteen input-driven titles made CPU VRAM reads before writing
every byte they read; Insect War read 12,800 distinct bytes before writing them. Nonzero patterns
changed execution in Dinosaur Park, Galaxy Invaders, Kill Shot, Mars Voyage, The Golden Pyramid,
Tornado and Witty Apee; Galaxy Invaders and Tornado also retained different final displayed frames.
This is the evidence against arbitrary garbage, not evidence that entry VRAM never matters.

### Cartridge-entry RAM perturbation and access sweep

- Local origin and method: the 62-cartridge/two-BIOS, 1,000-frame corpus was tested with full-RAM,
  block, chunk, byte, four-byte, inverse, semantic-field, and phase perturbations. The semantic
  low-RAM policy was checked with no input and all buttons held (`GAMATEBOOT_PRESS="1:255:1000"`).
  Filtered watches traced selected RAM accesses without retaining RAM values. Diagnostic-only hooks
  classify reads before each byte's first write by cartridge, BIOS, or other instruction without
  recording RAM values. Additional pre-entry watches of `$00CE` and `$021F` covered all 124
  BIOS/cartridge cases; 1,000-frame no-input watches compared authentic and individually zeroed
  bytes in the 14 titles affected by either perturbation. Derived access counts, first-access
  metadata, and write-delta categories were compared across BIOSes without retaining access values.
  A further local experiment constructed all WRAM using `$FF` fill and the named low-RAM fields.
  Both input schedules were tested across the corpus, with and without a separate `$021=$00`
  initialization, and with that initialization combined with cleared entry VRAM. A pre-entry
  `$021` watch covered all 124 cases. In Galaxy Invaders and Mars Voyage, restoring each 64-byte
  block, each chunk in `$020-$03F`, and each byte in `$020-$03F` isolated the policy discrepancy;
  both revisions and both input schedules were used for each control.
  A pre-entry `$022` watch covered all 124 cases; authentic and zero-byte entry runs were compared
  for 1,000 frames across the full corpus under no input and all buttons held. Focused Galaxy
  Invaders watches established the first post-entry access without retaining RAM values.
  Focused tests cover owner attribution and read/write accounting; production objects remained
  unchanged.
  `tools/gamate-ram-perturbation-summary.py` compares aggregate observations while excluding only
  the expected final-RAM hash change.
- Result and use: clearing all WRAM or filling it with `$FF` changed 114 and 110 of 124 executions.
  The semantic low-RAM policy using the protection reply, reset-fill sentinels, callback flag, IRQ
  counter, and nonzero `$F030` state matched all 124 cases with no input and all 124 with all buttons
  held. Every case had cartridge reads before first writes; their union covered all 1,024 physical
  bytes. BIOS reads before first post-entry writes occurred in 118 cases. Controller-input tracking
  added no addresses to either owner union. The full block, byte, phase, and access results are in
  [`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md); replacement
  implications are summarized in
  [`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md).
  Clearing `$00CE` changed 26 cases, with final-video and final-VRAM differences in two and three
  cases; clearing `$021F` changed four cases without final-video or final-VRAM differences. Their
  pre-entry watches found no CPU access in any case: both retain the emulator's `$FF` reset fill.
  All 13 `$00CE`-sensitive titles first read that value in cartridge IRQ context; writes preserved or
  decremented it. Zeroing prevented writes in 12 titles, while Money Maze continued decrementing.
  At `$021F`, Mighty Boxer read but did not write in the baseline window; zeroing led to
  IRQ-context writes. Witty Apee also read the inherited value before writing it. Both BIOSes
  produced identical derived watch results in these selected cases. This supports preserving the
  emulator's reset-fill policy for compatibility, not attributing it to the BIOS.
  The all-WRAM constructed policy differed from authentic entry in four cases for each input
  schedule until `$021` was initialized to zero. The BIOS last wrote zero there in every pre-entry
  watch; restoring only this byte removed the discrepancy in the two affected titles. With `$021`
  constructed as zero, the policy and the combined clear-VRAM policy matched measured execution,
  final video, and final VRAM hashes across all 124 cases in both input schedules. Expected whole-RAM
  hash differences were excluded. All other machine state and the resident BIOS remained authentic.
  No pre-entry writes to `$022` were observed; it retains the emulator's `$FF` reset fill. Clearing
  it changed Galaxy Invaders' execution, final video, and final VRAM under both BIOSes and both
  input schedules. Cartridge code read the inherited byte before writing it. This supports retaining
  the modeled fill in the candidate policy, not a physical power-on claim.
- The software meanings of these bytes and their use under later inputs remain unknown.

## Post-entry BIOS runtime API analysis

### Experimental replacement: standalone Cube Up

- Local origin and method: the standalone Cube Up cartridge and both legally obtained BIOS
  revisions were executed read-only in this project's emulator. Four 1,000-frame post-entry
  campaigns used no input, repeated long Start, menu actions, and the controller cycle defined
  in the runtime API analysis. Both revisions produced the
  same service-call summaries: the unattended path reached `$F024`, `$F00C`, `$F01E`, `$F000`
  and `$F009`; the three input campaigns additionally reached `$F012` and `$F02A`. No link NMI
  was exercised. A separate 20-frame RAM-watch experiment classified writes to `$00B` without
  retaining values: during the first observed wait, BIOS-owned IRQ-context writes incremented
  that byte under both revisions; the CPU's read-modify-write sequence also wrote back its prior
  value. These observations identify the initial prototype target.
- Fixed-bitmap geometry: an address-only LCD-port probe of Cube Up's first `$F000` call under each
  revision observed the same four columns at row `$8C` in each plane, with eight data writes per
  column. Only control/address writes and data-write counts were reported, not bitmap bytes.
  Both revisions completed the uninterrupted service in 3,278 master clocks. The experimental
  firmware uses that layout with a purpose-written blank placeholder and matches the measured total
  duration; its pixels do not reproduce the authentic BIOS asset, and its intermediate event timing
  remains unclaimed. The observation is emulator-based and does not establish the bitmap's meaning
  or physical display appearance.
- Rectangle boundary correction: an independently controlled `$F02A` call with a zero-derived
  256-column count, one row, X=`$F8` and Y=`$FE` was run under both BIOSes. Address-only VRAM
  coverage showed all 32 columns of that row in each plane, rather than plane 0 alone. The
  corresponding LCD address trace showed all 256 selectors incrementing as a raw eight-bit
  counter. The firmware therefore retains that selector instead of clipping it; the runtime
  analysis now limits its plane-0 description to ordinary nonzero widths. Other zero-count
  combinations remain unverified.
- Wait/callback correction: a purpose-written synthetic cartridge supplied an IRQ callback that
  changed A, X, and Y during a one-IRQ `$F009` wait. Both authentic BIOSes and the experimental
  firmware returned the callback-modified X, restored Y, and returned A zero. This disproves an
  unconditional X-preservation claim for arbitrary callbacks; the prior corpus preservation result
  remains valid for the observed callers.
- Prototype inputs and implementation: the published physical-hardware notes by Kevtris cited
  above supplied the protection identifier and serial protocol; the project-authored
  [`ROM_HEADER_ANALYSIS.md`](../roms/ROM_HEADER_ANALYSIS.md), boot and replacement analyses
  supplied the exact header field, checksum range, entry boundary and candidate RAM policy; and
  [detailed runtime-service evidence](#detailed-runtime-api-evidence-and-contracts) supplied the
  observed service and callback effects. The new firmware was written independently from those behavioral
  requirements. Its exact short protocol/header identifiers are functional format constants, not
  firmware instructions or assets. No BIOS instruction sequence, original bitmap, commercial
  cartridge program, or other payload was copied or embedded. The optional assembler/linker are
  `ca65` and `ld65` from the [cc65 project](https://cc65.github.io/); no cc65 runtime library is
  linked into the image.
- Prototype validation: the purpose-written synthetic-cartridge suite checks reset, successful and
  rejected boot, IRQ counter carry and gated callbacks, unsupported traps, wait behavior, the
  implemented services, both LCD-clear modes, all 256 glyph selectors with two incoming overflow
  states, 256-tile, 256-column and 256-row boundaries, and wrapped stacks and streams. A separate
  CLI check confirmed explicit unsupported-service, invalid-identity and invalid-checksum errors
  with synthetic cartridges. Both authentic BIOSes and the prototype were then run against standalone
  Cube Up for each of the four 1,000-frame input campaigns above. Per-slot call counts matched;
  final video and VRAM hashes matched in all three input-driven campaigns but differed in the
  unattended run. Audio hashes, boot/IRQ phases, frame timing, PCs and RAM hashes differed.
  Controlled masked first-call probes of `$F01E`, `$F012`, and `$F02A` matched output registers,
  VRAM hashes/addresses and LCD/VRAM write counts against both BIOSes, but not elapsed clocks.
  Only derived metadata and hashes were compared; local commercial inputs remained read-only.
  This does not establish physical behavior, full gameplay, link NMI, interrupt interference,
  arbitrary inputs or compatibility with other cartridges. See
  [`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md) for build instructions and scope.

- Broad SWK startup-retention sweep: all 62 catalogued local cartridges were run read-only for 100
  post-entry frames under the independently authored firmware. All reached `$6020` and ran without
  an unsupported-service trap; 59 produced nonblank output. Famous 7, One Million Whys, and
  QuizFighter continued through periodic callbacks and calls to `$F024` and `$F003` but retained
  blank VRAM. Controlled UMC BIOS runs were nonblank from frame one and produced the same later video
  and VRAM hashes across those three titles, without a post-entry BIOS drawing-service call in the
  observed paths. This establishes a dependency on retained BIOS startup presentation, not on a
  newly discovered callable service. Implementation impact: a broadly compatible SWK boot needs
  independently authored nonblank startup artwork; authentic pixels must not be extracted or copied.
  The sweep used no input and does not establish longer gameplay, link behavior, or physical timing.

### Corpus and general method

- SWK startup timing, before the final-IRQ correction: the reset routine performed 36 repeated
  24-IRQ waits plus one 20-IRQ wait before clearing VRAM and continuing initialization to `$6020`.
  Brick Blaster measured entry at `30,228,254` master clocks in a clean rebuild, while UMC measured
  `30,239,372` and Bit `30,239,430`. All three were in frame floor `414` of the 72,900-clock frame
  model; SWK was 11,118 master clocks earlier than UMC. The later absolute-call-timing follow-up
  below records the retained correction.

- SWK AY initialization policy: controlled Brick Blaster boots under each authentic BIOS revision
  reached `$6020` with all 16 AY registers zero and no diagnostic AY-register writes during boot.
  Existing controlled runtime-service probes also found no intrinsic AY effects when cartridge
  interrupt callbacks were excluded; aggregate AY changes during interrupt-spanning calls may be
  callback effects. The independent firmware retains its explicit 16-register clear to establish a
  known silent state without relying on assumed physical or emulator power-on contents. This is a
  defensive compatibility policy, not a reproduction of authentic firmware activity. It does not
  resolve the differing oscillator, noise, envelope, or audio-sample phase at entry. The synthetic
  prototype suite now dirties all AY registers before boot and verifies
  that SWK writes each register exactly once and reaches the all-zero entry state, so the policy does
  not depend on the emulator's normal reset initialization.

- Current SWK `$F027` gameplay replay: the established Cube Up input schedule (Start at frame 90,
  then four A pulses) produced 141 `$F027` calls under both SWK and UMC. The diagnostic replay masks
  IRQs for each captured entry and compares SWK with the independently derived authentic contract.
  All SWK calls matched pixels, VRAM reads/writes, ordered LCD activity, cartridge reads, returned
  registers/status, and unrelated peripheral state. The 139 common four-small-redraw/four-small-
  object calls were 3,936 master clocks above the contract; one three-large-object call was 3,424
  above; one eight-small-object call was 894 below. Final modeled scratch values matched, while the
  stack write footprint did not. These current residuals supersede the earlier 33,000–68,000-clock
  gameplay gap after intervening compositor optimizations. Their opposing signs show that a global
  padding correction is unsafe; shift- and shape-specific execution needs further work.

- SWK `$F027` isolated shift matrix: the synthetic prototype test now checks both object-size arms
  at every horizontal shift 0-7 against the authentic timing formulas while retaining the established
  output and state checks. Large-object residuals are `-394,-318,-254,-190,-126,-62,+2,+66`
  master clocks; small-object residuals are `+428,+296,+152,+8,-136,-280,-424,-568`. The large and
  small redraw samples remain exact. This confirms that the four authentic operation families are
  parameterized spectra and that the formerly sampled shifts 6 and 3 happened to be the near-zero
  points. Implementation impact: correct the fixed and shift-dependent work within each object arm;
  do not add a global compositor delay.

- SWK `$F027` first large-object timing correction: the large shifter now processes two rows per
  loop, reducing its slope by the measured 32 CPU cycles per horizontal shift, with separate fixed
  timing for zero and nonzero shifts. The isolated matrix now measures zero residual at shift 0 and
  +4 master clocks at shifts 1-7, replacing the former -394 through +66 range without changing
  pixels or modeled state. Moving the code changed instruction-page placement in later paths: the
  untouched small-object residuals are now `+466,+320,+176,+32,-112,-256,-400,-544`, and the 141-call
  Cube Up replay shapes are +4,088, +3,728, and +288 clocks. This confirms that isolated arm timing
  and mixed selector/source-alignment timing must both be rechecked after each layout change.

- SWK `$F027` small-object specialization: the generic variable-height source traversal was replaced
  for eight-pixel objects by a dedicated two-plane, eight-row loader that writes the same source and
  spill buffers. Measured fixed and per-shift timing blocks then bring the isolated small-object
  residual to zero at shift 0 and -2 master clocks at shifts 1-7; the prior post-layout range was
  +466 through -544. The accompanying layout movement leaves isolated large objects +16/+20 clocks,
  while the 141-call Cube Up replay now measures 0 for its three-large-object shape, +336 for its
  eight-small-object shape, and +2,224 for the common four-small-redraw/four-small-object shape.
  Pixels, ordered VRAM/LCD/cartridge accesses, registers, status and unrelated peripherals still
  match. The remaining replay gaps therefore target selector/source alignment, mixed redraw work,
  and the already identified stack footprint rather than object shift slopes.

- SWK `$F027` selector-group matrix and rejected local correction: a purpose-written small-object
  matrix now exercises every callable object selector `$00-$FE` against the authentic
  `T(selector)` formula (`$FF` disables an object record). Residuals are
  constant within each 32-selector group and measure `0,-48,-92,-140,-180,-228,-272,-320` master
  clocks from group 0 through 7. The differences decompose through selector bits, but adding those
  costs directly to `point_tile` exposed compensating traversal overhead: the controlled large and
  small redraw samples became 2,640 and 1,108 clocks slow. Because code placement also changes 6502
  branch page-crossing costs, that local correction was reverted. Implementation impact: rewrite or
  retime tile selection and redraw traversal as one measured unit, then rerun object and mixed-call
  matrices.

- SWK `$F027` object-only selector correction: object source loading now uses an out-of-line
  `point_object_tile` path while redraw retains its existing jointly calibrated lookup/traversal.
  Selector timing is applied once across the two graphics planes. After rebalancing the existing
  object fixed-cost blocks, groups 0-3 match the authentic `T(selector)` formula and groups 4-7 are
  two master clocks fast; the controlled combined case is +2 clocks. In the 141-call Cube Up replay,
  the three-large-object and eight-small-object shapes are both exact. The common shape remains
  +2,224 clocks with four small redraws, identifying a 556-clock-per-redraw residual in that context.
  Functional outputs and ordered accesses continue to match. This retained split avoids changing
  redraw behavior while establishing that the next timing target is redraw traversal/selector
  interaction.

- SWK `$F027` small-redraw selector matrix: a purpose-written isolated redraw forces all four
  captured 2x2 map cells to each selector `$00-$FF` in turn. Against the authentic formula, group
  residuals are `+556,+364,+188,-4,-164,-356,-532,-724` master clocks. Their deltas are exactly four
  copies of the previously measured selector-group deficit. The current Cube Up common shape uses
  four such group-0 redraws, accounting exactly for its +2,224-clock residual. Implementation impact:
  create a dedicated small-redraw traversal using the timed selector lookup, then remove its measured
  278-CPU-cycle fixed excess; do not alter the shared lookup or large-redraw path independently.
  Pixels are still compared for every matrix case.

- SWK `$F027` dedicated small-redraw implementation: records 8-15 now dispatch to an out-of-line
  `SMALL_REDRAW` segment, keeping the established page-aligned compositor addresses stable. The path
  captures its fixed 2x2 selectors directly in column-major order, uses the object-timed selector
  lookup, and terminates each two-tile column from descriptor-index parity instead of a RAM counter.
  A measured 33-CPU-cycle fixed block completes the timing balance. The 256-selector matrix is exact
  for groups 0-3 and eight master clocks fast for groups 4-7; isolated small redraw is two clocks
  fast in the established mixed-selector case. Most importantly, all 141 calls in the Cube Up input
  campaign now match the authentic uninterrupted timing formula: the common four-small-redraw/four-
  small-object shape and the three-large/eight-small object-only shapes all report zero residual.
  Pixels, ordered accesses, registers and peripheral state also match. The replay still reports only
  the known stack write-footprint mismatch.

- Brick Blaster three-BIOS per-frame matrix, before the final-IRQ correction: the project-authored
  `gamatebioscompare` diagnostic ran
  the local standalone cartridge for 1,000 post-entry frames under both authentic BIOS revisions and
  SWK, with no input and the standard controller-cycle schedule. It compared derived framebuffer,
  VRAM and RAM hashes, CPU/register state, hardware registers, and cumulative activity while
  explicitly excluding audio samples, AY oscillator/envelope phase, sample phase, and absolute
  master clock.
  SWK's known blank-startup difference appears at frame 1; video matches at frame 2 and VRAM at frame
  5. The first later video boundary is frame 109 versus authentic frame 110 during `$F00C`; VRAM
  diverges at 111 and continuing no-input video divergence begins at 113. No-input SWK matches an
  authentic video/VRAM hash on 110/106 frames; controller-cycle matches on 442/443 and reconverges at
  frame 401 before later transient differences.
  Implementation impact: investigate entry phase and the pre-frame-109 service/IRQ/LCD schedule;
  do not attribute the first divergence to `$F027` or audio phase.

- Brick Blaster absolute-call-timing follow-up: `gamatebioscalls` was extended to report call-entry
  and return clocks relative to `$6020`, plus the entry wait counter, IRQ timer and pending-IRQ state.
  The UMC, Bit and SWK runs use the same service order through frame 109, and their first `$F00C`
  begins exactly 16,814 clocks after `$6020`. Current-source SWK reaches `$6020` 11,118 master clocks
  before UMC with 2,526 IRQ-timer clocks elapsed, versus 218 for UMC. A controlled fixed-delay
  experiment reached UMC's exact absolute entry clock but left 13,644 IRQ-timer clocks elapsed and
  did not move the frame-109 comparison boundary; the delay was reverted. SWK's final boot IRQ
  interrupts `$F187`
  (the `INY` in its second `clear_plane`) 2,526 clocks before entry. Both authentic revisions report
  `$F2FA` and an age of 218 clocks. The authentic address is treated only as an observed execution
  boundary. By the second
  `$F00C`, SWK leads by an
  additional 2,752 clocks: the first live `$F009` contributes 2,432 and later waits differ by 32-50
  clocks. The following `$F018` takes 119,224 SWK clocks versus 152,264 under either authentic BIOS.
  Implementation impact: the retained reset tail masks IRQs before the final clear, completes
  initialization with a request pending, releases it at a calibrated boundary, and restores the
  cartridge-visible counters afterward. Boot-only synchronization was moved after the runtime
  services so their addresses and page-cross timing remain unchanged. Brick Blaster SWK now matches
  UMC at entry clock `30,239,372`, final-IRQ clock `30,239,154`, and IRQ age 218; Bit enters 58 clocks
  later with the same age. SWK accepts 913 boot IRQs versus 917 authentic because requests coalesce
  while masked; this diagnostic history is not machine state. The corrected 1,000-frame no-input
  matrix first differs again at frame 113 and matches video/VRAM on 111/108 frames, up from 110/106.
  Controller-cycle matching rises from 442/443 to 445/450. The next targets are live `$F009`/IRQ
  wrapper timing and `$F018`.

- `$F018` replacement timing alignment: the executable contract and purpose-written synthetic
  streams above were used to separate fixed, row, pair, tile-group and emitted-column terms. The
  retained independent implementation adds a tail-resident 46-CPU-cycle column delay, uses the
  opaque contract's required X=`$FF` result to avoid unnecessary X preservation, and uses a
  specialized pointer helper with bit-weighted high-tile delays. The in-place opaque setup was
  relocated with unreachable fill so `$F01B` and every later runtime service retain their prior
  addresses.
  Minimal ordinary cases now place the emitted-column term at the authentic 330 master clocks;
  opaque-pair and tile-group residuals are a few clocks. The first live Brick Blaster `$F018` call
  improves from 119,224 to 151,676 clocks versus 152,264 authentic, across 2,000 VRAM writes and five
  interrupts. Its first later video mismatch moves from frame 113 to 116. In the 1,000-frame matrix,
  no-input video/VRAM matching becomes 114/108 frames and controller-cycle matching becomes 483/480.
  All 1,373 boundary, 1,280 open-bus and 131,072 flag cases retain matching LCD/ROM sequences,
  registers, RAM and peripheral behavior. Large timing residuals remain for some zero-count and
  page-cross combinations, and fixed/row and interrupt-spanning timing are not yet exact. The
  62-cartridge 100-frame SWK smoke sweep remains 59 normal passes plus the same three known
  blank-output titles.

- Live `$F009`/IRQ-wrapper alignment: absolute completed-call reports compared Brick Blaster's first
  ten waits under UMC and SWK after the boot-phase correction. The isolated `$F009` contract was
  unchanged; its ready path remains 42 clocks and the existing 256-counter matrix still passes.
  Before the wrapper change, steady live waits were 32-48 clocks short. A single NOP after an enabled
  `$6026` callback reduces them to 0-16 clocks short; a two-NOP experiment returned to the earlier
  phase and was reverted. Unreachable reset fill was shortened by one byte so `$F003` and every later
  runtime service retain their established addresses. The first Brick Blaster wait enters with
  `$00B=8` and remains 128 clocks short; no caller-specific delay was invented. The second `$F00C`
  entry lead falls from 448 to 160 clocks, and the following `$F018` entry lead falls from 742 to 426.
  The IRQ-spanning `$F018` duration changes from 151,676 to 151,652 clocks versus 152,264 authentic.
  Both 1,000-frame matrices retain their first video/VRAM boundaries; controller-cycle VRAM matching
  rises from 480 to 482 frames. All project tests pass, and the 62-cartridge 100-frame SWK sweep
  remains 59 normal passes plus the same three known blank-output titles.

- Enabled IRQ-wrapper cost follow-up: comparing each live `$F00C` duration against its independently
  established 247,326-master-clock uninterrupted contract shows that UMC adds exactly 308 master
  clocks per enabled `$6026` callback IRQ: 2,464 clocks for eight IRQs and 2,156 for seven. SWK
  added 270 per IRQ. Supplying the missing 38 clocks in the shared enabled wrapper makes both Brick
  Blaster clears and all ten observed `$F009` waits exact, so SWK and UMC enter the first `$F018` at
  master clock 8,114,978 with IRQ phase 20,608. An I-masked authentic-occurrence replay isolates the
  remaining `$F018` deficit at 422 clocks: SWK takes 150,302 versus UMC's 150,724 while producing the
  same LCD/VRAM result.

- The corresponding three-BIOS 1,000-frame comparison excludes audio samples, AY/audio phase and
  master-clock equality. SWK retains its startup-only frame-1 difference, then first differs again
  in VRAM at frame 114 and video at frame 116. It matches UMC on 109/114 no-input VRAM/video frames
  and 720/720 controller-cycle frames; the latter improves from the preceding 482/483 result due to
  later reconvergence. The remaining boundary begins during the isolated 422-clock `$F018` timing
  deficit, so this matrix guides the next implementation pass rather than establishing complete
  equivalence.

- A 100-post-entry-frame SWK smoke sweep after the IRQ-wrapper change covered all 62 local
  cartridges: 59 completed normally, while Famous 7, One Million Whys and QuizFighter retained
  their already documented blank-output failures. This was a short regression screen, not the
  standard 1,000-frame compatibility window.

- `$F018` row-term follow-up: the executable model's derived counters report 18 rows, 83 pairs,
  21 transparent pairs, 125 opaque columns, no stream crossing/wrap, and tile-group counts
  `21,11,0,0,0,0,19,32` for Brick Blaster's first call.
  Minimal synthetic cases show the pre-change timing residual as `+78` fixed, `-14` per logical
  row, `+4` per transparent pair, `-4` for each group-6 pair and `-8` for each group-7 pair; these
  terms reproduce the measured `-422` exactly. A plane-aware delay supplies seven CPU cycles across
  the two passes, correcting the authentic 260-master-clock row term. Preserving all earlier service
  addresses changes internal `$F018` page alignment and contributes another 44 clocks in this long
  path. The live call becomes 152,138 clocks versus 152,264 UMC while retaining identical output
  and five IRQs, leaving 126 clocks across the fixed, transparent-pair, high-group, and code-page
  terms. The repeated 1,000-frame matrix retains 109/114 no-input VRAM/video matches and records
  719/719 controller-cycle matches. A repeated 62-cartridge, 100-frame smoke sweep remains 59 normal
  passes plus the same three known blank-output titles.

- `$F018` bit-7 timing follow-up: minimal group cases showed that the row-aligned implementation's
  bit-7 pointer path was one CPU cycle short per plane. Because its preceding ASL guarantees carry
  set, replacing one NOP with an always-taken branch adds that single cycle without changing flags,
  registers, RAM, or port activity. Groups 4-7 gain four master clocks per logical pair; groups 0-3
  are unchanged. Brick Blaster's masked call changes from 150,598 to 150,802 clocks versus 150,724
  UMC, and its live call changes from 152,138 to 152,342 versus 152,264. The identical +78 residual
  isolates the next Brick target to fixed-call timing: this stream's +332-clock pair surplus cancels
  its remaining -332-clock groups 6/7 deficit. Groups 5/6 remain four clocks short and group 7 eight
  clocks short in minimal tests, so this does not claim complete `$F018` timing alignment. The
  repeated 1,000-frame comparison records 110/114 no-input VRAM/video matches and 721/720
  controller-cycle VRAM/video matches. Audio samples, AY/audio phase, and master-clock equality
  remain excluded from that frame-hash comparison.

- `$F018` fixed-cost/layout follow-up: an internal two-pass tail transition reduced Brick Blaster's
  residual from 78 to 64 clocks, but expanded the terminator dispatch and moved later BIOS code; it
  was rejected rather than risk an adjacent service regression. A retained alternative inlines the
  `$FF` row-delimiter handler and uses carry known set by `CMP #$FF` for a three-cycle row delay.
  This keeps the 260-master-clock row term and the calibrated column loop while reducing code size.
  Minimal opaque groups 0-6 now have zero pair/group residual, group 7 is four clocks short, and
  transparent pairs remain four clocks long. Brick Blaster stays 78 clocks long: 21 transparent
  pairs contribute +84, 32 group-7 pairs contribute -128, and the long path retains a +44 internal
  page-layout term in addition to the +78 fixed term. The unchanged title residual is therefore not
  evidence of no improvement to the general timing formula.

- `$F018` direct-terminator follow-up: relocating the two-byte pass epilogue beside the pass entry
  replaces the branch-over/absolute-jump terminator path with a direct conditional branch. One
  additional first-plane NOP restores the exact row term after the resulting one-byte hot-loop
  shift, while unreachable fill keeps following service placement fixed. Minimal cases now measure
  a +70-clock fixed term, exact opaque-pair timing for groups 0-6, +4 clocks per transparent pair,
  and -4 clocks for group 7. Brick Blaster's derived shape therefore predicts and measures +26:
  `70 + 4*21 - 4*32`. Its masked call is 150,750 versus 150,724 UMC and its five-IRQ live call is
  152,290 versus 152,264. Output, registers, RAM, port sequence, IRQ count, and entry phase match.
  The repeated 1,000-frame matrix retains 110/114 no-input VRAM/video matches and records 720/719
  controller-cycle VRAM/video matches. That hash count is a compatibility observation, not the
  optimization target; the service-level timing residual is reduced from 78 to 26 clocks.

- `$F018` transparent/group-7 follow-up: the transparent path already has tile zero in `$1A`, so it
  skips the generic helper's redundant store while a NOP plus carry-known branch retains five setup
  cycles. This removes one CPU cycle per plane and makes the transparent-pair term exact. In the
  opaque helper, X is dead after pointer selection; comparing the saved tile in X gives group 7 one
  extra cycle while preserving A and the stream index. Brick Blaster's masked/live calls become
  150,794/152,334 clocks versus 150,724/152,264 UMC, isolating a +70-clock fixed residual. Minimal
  groups 0-2 and 5-7 match relative to that fixed term; group 3 remains four clocks short and group
  4 four clocks long. The repeated matrix retains 110/114 no-input VRAM/video matches and records
  720/720 controller-cycle matches.

- `$F018` fixed-term phase check: purpose-written ordinary streams with zero, one, two, three, and
  four rows, plus transparent and opaque single-pair cases across groups 0, 1, 6, and 7, all retain
  the same 70-master-clock residual. The term is therefore independent of row count and pair/group
  shape in the tested domain. A withdrawn direct two-pass dispatch experiment reduced the masked
  fixed residual from 70 to 44 clocks, but its changed instruction sequence moved Brick Blaster's
  live interrupt boundary and increased the open-call residual to 336 clocks. Output, registers, RAM,
  ports, and ROM-read order still matched, demonstrating that a duration-only reduction is
  insufficient: the eventual 35-CPU-cycle fixed correction must preserve interrupt-visible phase.
  The prototype was reverted.

- `$F018` intra-column phase check: LCD-port timestamps show UMC spaces the eight tile bytes by 32
  master clocks, while SWK's existing exact 330-clock column batches 92 clocks after its eighth
  write. Redistributing that delay exactly matches UMC's byte spacing and leaves the standalone
  column term unchanged, but changes instruction boundaries and grows the Brick Blaster open-call
  residual to 114 clocks after code relocation. The 1,000-frame no-input matrix retained 114 matching
  video frames but fell from 110 to 109 matching VRAM frames. That byte-delay redistribution was
  therefore also reverted: successful framelock work must solve early-call phase, per-write spacing,
  terminal fixed cost, and IRQ placement as one coupled change.

- `$F018` aggregate instruction-count check: on the retained first Brick Blaster call, UMC executes
  23,852 instructions in 152,264 master clocks and SWK executes 24,910 in 152,334 clocks; both take
  the same five IRQs. The difference is therefore not 35 extra instructions that can be deleted in
  isolation: the independent SWK implementation uses 1,058 more instructions with a different
  average cycle distribution. A purpose-written empty-stream probe isolates the fixed wrapper at
  the documented 144-master-clock contract versus 214 in the current replacement. The next
  implementation target is the two-pass wrapper: remove 35 CPU cycles without changing per-row,
  per-pair, per-column, stack, or IRQ-visible behavior. No authentic opcode sequence or firmware
  bytes were used for replacement design.

- Brick Blaster pre-`$F018` boundary audit: completed-call reports and local state snapshots were
  compared under UMC, Bit and SWK through frame 115. Bit and UMC agree exactly on all pre-`$F018`
  service entry/return clocks and live ordered LCD timings. SWK's `$F00F` retains the authentic
  15,930-clock duration and 775 VRAM writes but uses 829 LCD writes versus the authentic 838;
  its traversal order is column-major rather than the authentic row/column register pattern.
  SWK's first `$F012` takes 4,046 clocks versus 3,668 authentic (+378), with identical ordered LCD
  events and output. The immediately following `$F009` is 516,282 authentic versus 515,914 SWK
  (-368) because the later entry changes how much timer waiting remains. By the second `$F00C`,
  both versions enter at 7,865,412 clocks and return at 8,114,894; the first `$F018` enters both at
  8,114,978, at frame clock 8,950, LCD clock 40/row 55, IRQ clock 20,608 with no pending IRQ, and
  identical CPU registers and `$F018` inputs. VRAM, framebuffer and LCD accumulation also match.
  The whole machine is not identical: nonstack scratch, stack history and AY envelope counter differ
  at this point, while AY registers and sample phase match. This proves the live `$F018` video/control
  call itself is not contaminated by earlier timing drift, but also establishes upstream SWK audio
  and scratch mismatches that must be resolved separately before claiming whole-machine identity.

- `$F018` exact-byte-spacing experiment: the retained column's 92-master-clock tail delay was
  redistributed as five CPU cycles between each adjacent pair of tile-byte writes, using
  independently authored flag-neutral carry/branch sequences. The resulting first-column LCD
  timestamps advanced from 22-clock write spacing to the authentic 32-clock spacing, while a
  purpose-written single-column case retained a 330-clock column term. An out-of-line tail shim
  using a three-cycle A read and fixed JMP boundaries removed the direct column-size slope, but
  code relocation introduced a shape-stable +4 clock residual for opaque tile groups 0, 1 and 2.
  Brick Blaster's 11 group-0 logical pairs contributed 44 clocks, producing a 114-clock live
  residual. Inverting the bit-5 branch did not recover this cost; relocation made the live residual
  +438 clocks. The experiment was reverted. It establishes that exact inter-byte spacing and exact
  aggregate column duration are necessary but insufficient: low-group pointer selection and code
  placement must be redesigned together with the delay transfer.

- `$F018` compact scratch-RMW experiment: `INC $01B` supplies five CPU cycles in two bytes and was
  tested between each adjacent tile-byte write. The live repeat count is held in X, so changing the
  scratch count between bytes did not alter final output, and the service later overwrites `$01B`
  to zero. This eliminated the large inline code expansion, but it added seven undocumented RAM
  read/write-modify-write actions per column and changed N/Z during the loop. It also moved the
  group helper by nine bytes; the one-column synthetic residual was +126, the two-column residual
  +146, and Brick Blaster's live call +2,622 clocks. The variant was reverted. A compact timing
  primitive must also preserve observed bus accesses and helper placement; final RAM equality alone
  is insufficient.

- `$F018` address-neutral primitive trial: `TXA; BNE +0` provides five CPU cycles only after each
  opaque byte write because X is the nonzero repeat count; A is immediately overwritten by the next
  source load, so the result is not callback-visible between bytes. Replacing the batched column tail
  with JMP boundaries and replacing the 21-cycle bit-7 NOP run by `LDX #$04; DEX/BNE` preserved the
  nominal cycles and shrank the tail regions. It nevertheless moved `f018_repeat` by -5 bytes,
  the following services by +16 bytes, the column delay by +16, the opaque helper entry by +13 and
  the point helper by +13. One/two-column cases acquired +74 rather than the retained +70, and the
  live Brick Blaster residual became -4,170 clocks. A fixed-size low-group branch experiment
  additionally changed pointer reads. The trial was reverted. The target is now explicit: every
  external service address and both opaque helper entries must remain at their verified positions
  until the 35-cycle distribution can be moved without relocating the group-sensitive path.

- `$F018` direct-wrapper phase trial: replacing the two pass `JSR` entries with `JMP` and carrying
  the second-pass transition in `f018_end` saves 13 CPU cycles, reducing the masked empty/ordinary
  residual from +70 to +44 clocks while preserving all model outputs. The second pass then begins
  26 master clocks earlier; in Brick Blaster that changes which service instructions coincide with
  the five live IRQs and produces a +336-clock call residual, with VRAM frame matches falling from
  110 to 109. The trial was reverted. This establishes that wrapper savings alone are not phase
  neutral: compensating delay must be placed before the affected IRQ boundaries, while the remaining
  22 CPU-cycle reduction is still required for the masked contract.

- `$F018` compensated-wrapper trial: the direct two-pass wrapper was paired with an out-of-line
  28-master-clock delay at the second-pass transition, intended to cancel its 26-clock early start
  without moving inline helper addresses. It moved the helper entry by nine bytes and brought IRQ
  1, 3, 4 and 5 near authentic clock offsets, but at IRQ 5 SWK had completed only 2,279 LCD writes
  versus 2,289 authentic. The call still required 152,640 clocks (+376). This proves the extra live
  duration is not removable by restoring timer alignment alone: the direct wrapper executes less
  progress before the same interrupt boundary. An inline 26-clock compensation moved more code and
  performed worse. The variants were reverted; future wrapper work must match both IRQ clock and
  write count at every boundary.

- `$F018` direct-return follow-up: the independently authored second-pass tail-call experiment
  reduced the isolated residual from 70 to 62 master clocks, but the added first-pass conditional
  shifted that pass terminator by two CPU cycles. In the live Brick Blaster call this changed
  interrupt-visible alignment enough to raise the residual from 70 to 354 clocks and reduced the
  1,000-frame VRAM match count from 110 to 109. This rejects optimizations that change the first
  terminator even when the measured final branch appears irrelevant to the call's data result.
  The candidate was reverted.

- `$F018` IRQ-progress decomposition: a diagnostic overlay counted emitted LCD writes at each
  accepted IRQ in Brick Blaster's first live call. UMC accepts its five IRQs at 12,160, 44,928,
  77,702, 110,470, and 143,240 master clocks with 258, 641, 1,295, 1,769, and 2,289 writes
  complete; SWK accepts them 2, 4, 2, 10, and 12 clocks later. SWK is at 257 writes at IRQ 1,
  641 at IRQ 2, 1,291 at IRQ 3, 1,766 at IRQ 4, and 2,287 at IRQ 5. Equal 32-clock spacing between
  the eight bytes of a column can be achieved independently, but calibrating that replacement to
  the 330-clock column total produces a 44-clock live code-layout term, while the empty-stream
  +70-clock wrapper term remains. This separates three requirements: wrapper duration, byte-write
  phase, and IRQ progress. A final solution must satisfy all three together; per-write spacing
  alone, even with an exact column coefficient, is not sufficient. The independent aggregate test
  remains 23,852 versus 24,910 instructions, 152,264 versus 152,334 clocks, and five IRQs for
  UMC and SWK respectively. No replacement logic from this phase was retained.

- `$F018` explicit-plane ground-up redesign: a replacement controller encoded plane selection in
  X and used one low bit as an "opaque pair seen" marker, removing the two pass-subroutine calls and
  their PHA/PLA marker from the parser. It passed the synthetic prototype and 1,373 boundary cases
  on every non-timing property, and row, transparent-pair and 330-clock emitted-column terms could
  be calibrated independently. However, opaque pairs required saving/restoring the encoded X state
  around the count loop; that cost 17 CPU cycles per physical plane pass. An opaque pair therefore
  retained a 34-clock residual, and Brick Blaster's 62 opaque pairs contributed 2,096 extra clocks
  relative to the isolated +70 fixed wrapper term. The redesign was reverted. It establishes that
  replacing the pass wrapper is insufficient unless X/count/opaque state can remain resident without
  a per-opaque push/restore cycle, so the next retained attempt must solve the opaque-loop state
  ownership as part of the controller redesign rather than after it.

- `$F018` retained byte-loop/direct-pass step (local experiment against UMC as a black box): an
  independently written 16-cycle per-byte column loop replaced the unrolled writes and batched
  column delay, matching the measured 32-master-clock write spacing and preserving the 330-clock
  column total. The pass `JSR` entries became fall-through/`JMP` entries; unexecuted padding keeps
  following services and opaque helper entries fixed. Compatibility policy, not hardware
  measurement: UMC rewrites `$00` with its unchanged value between passes. That write is
  invisible to software, so SWK omits it, and `gamatebiosf018` now requires only that `$00` keeps
  its value. Keeping the write produced +38 rather than +26 clocks.
  The retained version changes the fixed term from +70 to +26 clocks. Brick Blaster's first call
  takes 150,750/152,290 masked/live clocks versus 150,724/152,264 UMC. All five IRQ handlers take
  308 clocks, handler-entry offsets are within 2 clocks, and the masked/live residuals are equal.
  The boundary, open-bus and flag selftests and the gameplay corpus match on all non-timing
  properties. The 1,000-frame no-input matrix remains at 114 video and 110 VRAM matches. Only
  derived clocks, PCs and LCD-write counts were recorded. Temporary probes lived under `/tmp` and
  were deleted. The remaining +26 is pass
  bookkeeping (85 versus 72 CPU cycles on the empty path), not a row, pair or column coefficient.

- `$F018` post-return liveness audit (local experiment; UMC as a black box): each local cartridge
  ran for 1,000 frames under the no-input and controller-cycle schedules, covering up to 24
  `$F018` returns per title. At each return, one of A, X, Y, N, Z, C, V, `$00`, `$01` or `$18`-`$1B`
  was inverted in a machine copy. That copy and an unperturbed copy each ran 60 frames, and their
  frame hashes and serialized states were compared. Across 77 returns in 23 titles, A and N/Z/C
  never mattered. `$18`-`$1B` only persisted unread. X, Y and V changed later state in GP Race, and
  V also in Vindicators. `$01` changed video in Mighty Tank and Vindicators, and `$00` changed
  Mighty Tank state.
  Effect: compatibility policy, not hardware behavior. SWK omits the authentic A=`$FE`/N/Z/C
  result and does not reproduce final scratch values. `gamatebiosf018` and the prototype test
  check X, Y, V/D/I and the pointer only. The fixed residual falls from +26 to +18 clocks.
  Limitations: finite horizon (60 frames), two input schedules, at most 24 calls per title, and
  untested game paths. Only derived pass/fail counts were retained; the temporary probe lived under
  `/tmp` and was deleted.

- `$F018` fixed-shape rewrite (local experiment; UMC and Bit as black boxes): the prior
  implementation's outer residual was +18 master clocks, while selector group 3 was four clocks
  fast and group 4 four clocks slow. The two-pass wrapper now has explicit first- and second-pass
  entry and return paths. Transparent setup, row dispatch, opaque source selection, selector-group
  delay and the pass epilogue are timed as separate shapes instead of using one stack marker and
  fixed padding. The common row and pair coefficients and LCD-port order are unchanged.

  The diagnostic matrix contains 1,373 synthetic boundary and layout cases. All returned with
  matching output, ordered ROM/LCD accesses, registers, tolerated scratch, peripherals and a zero
  clock delta. It covers every selector, empty rows and streams, transparent and opaque pairs,
  256-byte stream and column counters, RAM/ROM bases, indexed crossings, wraps, and observed
  source-page boundaries. The 131,072-case binary/decimal transparent matrix and 1,280 cases with
  live entry status also passed. The prototype regression now asserts 4,172 clocks for its combined
  stream and 876 for its transparent-only stream.

  Brick Blaster's authentic 1,000-frame no-input call replay matched the independent model on
  masked and live execution: 18 rows, 83 pairs, 21 transparent pairs, 125 opaque columns, 944
  indexed tile crossings and one interrupt-spanning replay, with zero ordered-access, final-state
  or clock mismatch. The first calls also paired against UMC and Bit without diagnostic failure.
  Full build and all four CTest tests passed. Five other no-input cartridges spanning 64-512 KiB
  and the 4-in-1 mapper retained their video/VRAM matching counts; Brick Blaster changed from
  114/111 to 114/110. Its controller-cycle counts changed from 721/725 to 722/723. This is a
  bounded sample, not a full gameplay improvement claim.

  The rewrite uses `$1E` for the retained X result (`entry X` or `$FF` after opaque output) and
  `$1F` as its pass marker. They are replacement scratch outside the existing `$18-$1B`
  post-return audit, not a claim to reproduce authentic final scratch values. A finite
  `$1E/$1F` liveness audit and arbitrary live-mutation/NMI behavior remain open.

- `$F018` page-as-marker trial and downstream call comparison (local experiments; UMC as a black
  box): using the saved stream page as the first pass marker failed every functional check,
  because the marker also indexes the plane base pointers and must be 0 or 2. Counted
  alternatives (JSR return-address markers, pre-pushed second markers, fall-through reordering
  and zero-page index offsets) each retain 81 empty-path cycles. A 200-frame `gamatebioscalls`
  comparison of Brick Blaster then showed the next live disagreements to be larger:
  `$F01B` -4,840 clocks, `$F015` +360 to +512 and `$F027` +1,316 to +2,958, with `$F003` waits
  realigning frames. Only derived entry and duration clocks were recorded. Temporary reports were
  deleted.

- `$F01B`/`$F021` space recovery and indexed-read correction (local experiments; UMC and Bit as
  black boxes): a shared clear subroutine reserved 16 bytes without moving later services, but
  added 24 master clocks per call and a third stack byte in `$F021`. In one synthetic call, the
  850 `$F01B` clear writes shifted 12 clocks and the later five writes shifted 24 clocks.
  The `$F021` clear writes shifted 12 or 16 clocks. The shared-loop prototype was rejected; it
  disrupts the already-aligned `$F01B` timeline.

  Investigation instead found that SWK's `$F021` incremented the stream page before an indexed
  read that already performs the page carry. This double-advanced crossing reads and overwrote V
  during pointer arithmetic. Removing the redundant adjustments fixes the read and preserves row
  overflow. A six-NOP per-read delay retains the observed timing shape without extra stack use.
  At termination the comparison has already established C/Z, while I/D and the last row's V remain
  intact, so the status reconstruction was replaced by discarding the saved entry status and
  restoring A/X. Removing `CLV` also preserves entry V for an empty stream, as both references do.
  This reserves 36 contiguous bytes at `$F823-$F846` with all bytes outside the `$F021` region and
  reserved space unchanged. The image remains 4 KiB and other segment addresses are unchanged.

  A deterministic matrix of 320 synthetic streams passed ports, registers, status, RAM, peripheral
  and timing checks against each authentic BIOS. SWK matched those outputs and was consistently
  44 master clocks slower; cases included empty streams, decimal mode, overflow, indexed crossings
  and Y wraps. The prior SWK image failed two crossing cases by not returning within the diagnostic
  limit. In 25 Volcano Panic and two Devil Castle authentic UMC-entry calls, all 54 paired masked
  and live replays matched port values, VRAM, frame hashes, LCD accumulation and compared return
  state. In Volcano Panic, the old SWK image had 28 value/VRAM, six frame and four accumulation
  differences across its 50 corresponding replays. In those Volcano Panic replays, the new image's
  masked write phases ranged from two clocks early to 26 late; live phases ranged from two early
  to 254 late as interrupt scheduling differed.
  Separate 1,000-frame no-input runs of both titles ended with video and VRAM hashes matching UMC
  under the new SWK image, but not the old one. Audio hashes differed from UMC in both versions;
  execution and activity counts were not identical.

- `$F01B` timing correction and liveness audit (local experiments; UMC as a black box): synthetic
  `gamatebiosrowstream` cases decomposed the SWK residual into +8 fixed and -48 clocks per row and
  per pair. A 60-frame post-return perturbation audit covered 51 returns in 22 titles under the
  no-input and controller-cycle schedules. Only X was consumed (Dino Ball); A, Y, N/Z/C/V, `$00`,
  `$01` and `$1A` were not.
  Effect: the redundant epilogue was removed, and a shared 24-cycle delay now runs once per row and
  per pair. Instruction reordering aligns all 1,247 LCD writes of Brick Blaster's first call with
  UMC. The full contract, including A/status, is retained.
  Validation: Brick Blaster's masked/live replay, all 18 corpus calls in the no-input 1,000-frame
  campaign, and 1,200 randomized synthetic cases matched with zero clock delta. The cases cover
  escapes, zero counts, crossings/wraps in RAM and ROM, `$015` classes, D-set entry and random
  registers.
  The earlier model missed entry V on empty streams; later probes found N clear and entry V
  preserved under UMC and SWK, and the model was corrected.
  Only derived timings and pass/fail counts were recorded. Temporary probes lived under `/tmp`
  and were deleted.

- `$F015` liveness audit, indexing discovery and redesign (local experiments; UMC as a black box):
  the post-return perturbation method used for `$F018` covered 969 returns in 47 titles under the
  no-input and controller-cycle schedules (60-frame horizon, at most 24 sampled returns per title).
  A and N/Z/C never mattered. `$00`, `$01`, `$18`, `$19`, `$1A`, `$1B`, `$1C`, `$1E` and `$1F` only
  persisted unread. X, Y and V changed later state in a few titles, and `$1D` was read by Kill
  Shot. Effect: SWK omits A, N/Z/C, the final source pointer and the scratch values as a
  compatibility policy, not a hardware claim.
  A derived-input probe then read the real pointers and dimensions of Brick Blaster's first four
  `$F015` calls. The first (10 columns by 16 rows, planes at `$AD40` and `$ADE0`) takes 256 clocks
  longer under UMC than the resolved formula predicts, and a running source index reproduces
  exactly 128 indexed page crossings (none from a per-column pointer update). That also explains
  the documented Y result. This supersedes the earlier pointer-carry surcharge model. SWK now runs Y
  continuously over each plane, advances the page byte at wraps, and uses cycle pads for the
  authentic per-column and fixed terms.
  Validation: seven synthetic shapes (1x1, 1x8 to 4x8, crossing and 256-row) match the formula
  `234 + c*(132 + 76*r) + 2*crossings` for ordinary and encoded-256-row cases. Brick Blaster's four
  calls are exact. Across 8,018
  corpus calls (300 frames per title, both BIOSes), 7,890 had comparable inputs. Their LCD/VRAM
  write counts, X, Y, scroll and VRAM-address outputs matched in 7,889. Of 7,245 uninterrupted
  calls, 7,210 matched in duration and 35 were exactly 16 clocks long in the pre-correction corpus
  (one 8-clock wrap per plane). This pre-correction figure is superseded for encoded zero-height
  rows: the replacement now has an exact 256-row path for 1-4 columns. Nonzero heights that wrap
  through repeated short rows remain unclassified. The horizon is finite and no game path outside
  the corpus was tested. Only derived timings, pointers and pass/fail counts were recorded. Temporary
  probes lived under `/tmp` and were deleted.

- `$F012` return-liveness and timing pass (local experiment; UMC as a black box): the first three
  returns per title and schedule were sampled over 1,000 post-entry frames, using all 62 local
  cartridges under no-input and controller-cycle schedules. The 239 returns came from 48 titles.
  At each return, A, X, Y, N, Z, C, V, or one of `$18`-`$1B` was inverted separately; each copy
  and its baseline then ran for 60 frame boundaries. Framebuffers and final serialized state were
  compared, excluding the deliberately perturbed scratch byte from the final comparison. A and
  N/Z/C produced no video or other state differences; X, Y and V produced state differences in
  15, 20 and 21 samples respectively. The scratch perturbations produced no other differences.
  This does not prove that unobserved callers, callbacks or longer paths ignore these values.
  Effect: SWK retains A, X, Y, V/I/D and glyph output but no longer reproduces authentic N/Z/C;
  that is a finite-sample compatibility policy, not a hardware claim. Selector-specific timing
  and a restructured flag/stack path now match the independent uninterrupted timing formula for
  all 256 one-tile selectors under ten flag sets, all 65,536 ordered pairs, 740 width and page
  cases, and a 256-tile run. The existing authentic-read checker reports the same pre-existing
  read-sequence deviations as before for wrapped glyph indices; output counts and values match.
  In Brick Blaster's first live call, UMC and SWK both take 3,668 clocks and emit the same 88
  ordered LCD values, but individual timestamps differ by -38 to +48 clocks. The later `$F018`
  entry is six clocks late because of wait-loop phase, rather than the earlier exact alignment.
  The 1,000-frame controller-cycle run produced 39 `$F012` calls per BIOS, of which all 37
  uninterrupted calls matched the retained-output and duration model; two per BIOS spanned an
  interrupt. Six other no-input 1,000-frame comparisons, spanning 32-512 KiB and the 4-in-1
  mapper, retained their previous video/VRAM matching-frame counts.
  Limitations: D-set entry, exact LCD write phase and arbitrary interrupt/callback interleavings
  are not resolved.

- Brick Blaster service display-impact isolation (local experiment; UMC as a black box): each
  replacement service was replayed from the same authentic UMC entry snapshot, with the live
  interrupt state retained. After the service returned, the CPU was held while hardware advanced
  to the next frame boundary. Captured frames and LCD accumulation during this bounded replay
  were compared, along with final VRAM and LCD/VRAM write counts. For `$F012`, one no-input
  call and 39 controller-cycle calls, including two interrupt-spanning calls, showed no differences
  in those outputs or elapsed time. The first no-input `$F018` call took 152,264 UMC versus
  152,282 SWK clocks, with five IRQs each, but showed no difference in those display outputs or
  write counts. This evidence deprioritizes `$F012` write-phase work for these observed calls;
  it does not establish equivalence for arbitrary callers or interrupt contexts.

- Brick Blaster `$F027` display impact and large-redraw timing (local experiment; UMC as a black
  box): the same controlled method covered 142 no-input calls, all interrupt-spanning. All
  differed in elapsed time; 36 differed in captured-frame results, including eight with different
  frame-boundary counts, and 91 differed in LCD accumulation at return. Final VRAM and LCD/VRAM
  write counts matched in all cases. These are isolated replay results, not proof that every
  difference appears in normal gameplay: freezing the CPU after return deliberately excludes
  subsequent game instructions. The first replay itself did not produce a captured-frame
  difference, so this does not establish that `$F027` caused the first later frame divergence.

  With IRQs masked, a separate replay of the first eight authentic entry snapshots compared SWK
  with the independently derived compositor model. The first call was 1,316 clocks slow, with
  one large redraw, one small redraw, two large objects, and five small objects. Calls 2-7 were
  2,650 clocks slow and call 8 was 2,646 clocks slow, each with two large redraws, five small
  redraws, two large objects, and five small objects. Pixels, VRAM access counts, registers,
  ordered LCD events and ROM read addresses matched; the previously documented stack-write
  footprint difference remained.

  Isolating each enabled operation from the first snapshot attributed +1,338 clocks to its large
  redraw, zero to the small redraw, -4 and -8 to the large objects, and -2 to each of five small
  objects. A synthetic large-redraw matrix then set all nine map selectors to each value
  `$00-$FF`, using the existing independent timing and pixel models. Residuals by 32-selector
  group were `+1338,+906,+510,+78,-282,-714,-1110,-1542` clocks, with matching pixels. A
  temporary trial using the object-timed lookup and removing the existing large fixed-delay loop
  changed these residuals to +650 for groups 0-3 and +632 for groups 4-7, but did not solve
  timing and was not retained. The next correction must optimize and retime the large-redraw
  traversal and lookup together, preserving ordered accesses, live interrupt behavior, and the
  established Cube Up results; a global delay or lookup-only change is not sufficient.

- `$F027` large-redraw timing correction (local experiment; both authentic BIOS revisions as black
  boxes): SWK's large redraw now uses the existing selector-timed lookup, processes two pixel rows
  per loop, and rebalances its fixed delay. Padding preserves the addresses of the independently
  timed object paths. This changes neither the selector capture order nor the ordered LCD and
  cartridge reads in the checked replays. The synthetic prototype test covers all 256 uniform
  selectors plus 16 mixed-selector blocks, both ends of the large-record table, wrapped map
  positions, and several source low bytes and page crossings. Against the independent authentic
  timing formula, large redraws now match for selectors below `$80` and are two master clocks fast
  for each selector at or above `$80`; modeled pixels match throughout. The small-redraw and object
  paths retain their existing timing behavior.

  For each authentic revision, 142 no-input Brick Blaster call snapshots were replayed with IRQs
  masked. Before the change the SWK residual was +1,316 to +2,654 clocks; afterward it was -30
  to -22. Final non-stack state matched in every replay. The first eight replacement replays also
  matched the independent model's pixels, access counts, registers, ordered LCD and cartridge
  events, and unrelated peripherals; their existing stack-write footprint mismatch remains.
  In a separate live-IRQ replay from those same snapshots, UMC-versus-SWK captured-frame
  differences fell from 36 to 8, differing frame-boundary counts from 8 to 0, and differing LCD
  accumulation at return from 91 to 22. Against Bit, the corresponding counts were 36 to 10,
  8 to 0, and 90 to 16. IRQ-count differences fell from 17 to 0 against either BIOS; final VRAM
  and LCD/VRAM write counts matched throughout. Compared non-stack RAM, CPU registers, LCD
  registers and mapper state matched after all 142 live calls; the prior SWK build differed in
  other RAM on the 17 calls with differing IRQ counts. The CPU was held after return until the
  next boundary, so these are isolated results, not full-gameplay display comparisons.

  The 1,000-frame controller-cycle UMC replay reached 195 calls: masked timing residuals changed
  from -2 through +2,654 to -30 through 0 clocks, and captured-frame differences fell from 24 to
  17. The established Cube Up Start-and-A schedule reached 141 calls under each authentic BIOS;
  all masked timing differences remained zero, with final non-stack state matching. Live replay
  results were unchanged by this edit: 18 UMC and 19 Bit captured-frame differences, with equal
  frame counts and final VRAM. The live checks retain the pending interrupt state and do not
  establish behavior for unvisited callbacks, NMI scenarios, or arbitrary interrupted contexts.

  In full 1,000-frame three-BIOS comparisons, Brick Blaster's no-input video/VRAM matching-frame
  counts stayed 114/111; controller-cycle counts changed from 724/724 to 723/723. Each SWK frame
  matches if its hash equals either authentic BIOS; audio phase is excluded. Six other no-input
  cartridges spanning 32-512 KiB and the 4-in-1 mapper kept their prior video/VRAM matching
  counts, except Volcano Panic, which changed from 401/197 to 403/203. The build and four CTest
  tests passed. Selector and object residuals, stack footprint, and write phase remain open.

- Brick Blaster first-frame divergence isolation (local experiment; authentic BIOSes as black
  boxes): before the first `$F000` call, the UMC and SWK runs had equal VRAM, captured frame,
  and LCD accumulation. Both calls took 3,278 clocks with interrupts masked; afterward 62 VRAM
  bytes differed because SWK deliberately uses independently authored bitmap artwork. This
  explains the persistent first ordinary no-input frame difference at frame 116; matching the
  authentic artwork is not a timing correction and is not a goal of this experiment.

  As a diagnostic counterfactual, the differing VRAM bytes were set to zero in both running
  machines without copying or retaining authentic artwork. Over frames 116-1,000, the first
  UMC-versus-SWK no-input video difference moved from frame 116 to frame 337 before the selector
  correction below, and frame 319 afterward. Matching video/VRAM frame counts changed from
  874/881 to 872/881; under the controller-cycle schedule they changed from 871/875 to 868/878.
  These modified runs do not establish normal gameplay equivalence. Four observed `$F015` calls
  replayed from identical entry snapshots, with live and masked IRQs and with synthetic entry
  lags of 6 or 24 clocks, showed no resulting frame differences; individual LCD event times
  still differed. This bounded evidence does not justify prioritizing `$F015` write phase.

- Current Brick Blaster UMC-reference follow-up (no input, 1,000 post-entry frames; independent
  firmware at `17398de`): UMC is now the selected exact entry-phase reference for the replacement.
  Future replacement comparisons may use UMC alone; this is a project policy, not proof that
  Bit and UMC are identical on untested paths.

  - At `$6020`, both runs have 30,239,372 master clocks, frame phase 58,772, IRQ phase 218, LCD
    row/clock 362/128, and 48 kHz sample phase 1,532,000. Tone counters/levels, noise counter,
    LFSR and level, and the audio filter history also match. Envelope state does not: UMC has
    counter 652, step 5 and is not holding; SWK has counter 992, step 0 and is holding. SWK's
    intentional register-13 initialization restarts the envelope, so equal entry clocks alone do
    not establish complete AY-phase equality.
  - First audible output is at frame 115. A frame-bounded audio comparison first differs in sample
    count at frame 122 (789 versus 790): CPU instruction overshoot puts a sample on opposite sides
    of the frame boundary. Comparing the uninterrupted 48 kHz stereo streams instead, the first
    differing sample is zero-based sample 108,014, at 9,975,604 clocks after entry, in frame 138.
  - The first 108 post-entry IRQ acceptances have matching clocks. IRQ 109, in frame 50 during
    `$F009`, is accepted at 3,571,886 clocks after entry under UMC and 3,571,888 under SWK.
    Both had accepted IRQ 108 at 3,539,118; their distinct wait-loop instruction boundaries
    therefore accept the next pending IRQ at different times. This is the earliest IRQ-acceptance
    divergence in this run, not a claim that every internal event matched before it.
  - In the preceding `$F009` wait, UMC accepts the relevant IRQ at relative clock 9,011,932 and
    SWK at 9,011,960. Their respective callback-dispatch instructions start 96 and 66 clocks later.
    The cartridge consequently writes each channel A/B tone-period byte two clocks earlier under
    SWK. At the first differing sample, the channel A tone counter is two clocks ahead under SWK:
    its edge has occurred while UMC's has not. A temporary counterfactual delaying the effects of
    those four tone-period writes by two clocks, without changing CPU or IRQ execution, aligns both
    tone counters and moves the first audio-stream mismatch to frame 156. Separately aligning only
    channel A immediately before the sample moves it to frame 142. These interventions isolate the
    cause of the first sample, not all later audio differences.
  - As in the earlier experiment, `$F000` was allowed to run normally, then only its differing
    VRAM positions were zeroed in both machines in memory. In this counterfactual the first video
    mismatch is frame 337, with two differing pixels and equal VRAM; the first frame-boundary VRAM
    difference is frame 615. At frame 337 SWK enters `$F027` 94 clocks before UMC. An in-memory
    94-clock delay at that SWK entry removes the two-pixel mismatch in this replay. The delay also
    changes the interrupt phase, so it is evidence of timing sensitivity, not a proposed fix.
  - Replaying that `$F027` call from the same authentic entry snapshot gives identical live
    durations (162,028 clocks), final VRAM, checked state and frame results, despite 1,890 of
    1,891 LCD event timestamps differing. The two-pixel difference is therefore not established as
    an intrinsic call-duration or isolated-call visual mismatch; accumulated live entry phase is
    the immediate target.

- IRQ counter-rollover and callback timing correction (UMC black-box comparison, no-input Brick
    Blaster): IRQ 108 increments the low byte of `$00E-$011` through zero. Before this correction,
    an enabled single-carry IRQ was 322 clocks under SWK versus 348 under UMC; that 26-clock
    difference changed the subsequent `$F009` polling phase, causing the frame-50 IRQ 109 drift.
    The ordinary callback began 30 clocks early under SWK; on the single-carry path it began 56
    clocks early. Forcing each counter rollover depth at the same entry state established:

    | Counter carries | 0 | 1 | 2 | 3 | Full 32-bit wrap |
    | --- | ---: | ---: | ---: | ---: | ---: |
    | UMC disabled IRQ duration, clocks | 142 | 182 | 222 | 262 | 268 |
    | Previous SWK disabled IRQ duration, clocks | 100 | 114 | 128 | 136 | 136 |
    | UMC enabled callback entry, clocks after acceptance | 108 | 148 | 188 | 228 | 234 |
    | Previous SWK enabled callback entry, clocks after acceptance | 78 | 92 | 106 | 114 | 114 |
    | Current SWK disabled duration and enabled callback entry | Matches | Matches | Matches | Matches | Matches |

    A purpose-written callback confirmed UMC and current SWK enabled durations of
    182/222/262/302/308 clocks over those five cases, with matching counter results and return
    registers. The IRQ wrapper now independently supplies the measured carry, disabled, and dispatch
    costs; its relocation preserves existing service addresses. Startup's final masked interval and
    counter initialization were recalibrated, preserving Brick Blaster's entry clock 30,239,372 and
    IRQ phase 218. A synthetic `$F009` wait spanning one carry now matches UMC for all 13 IRQ
    acceptances and the 393,472-clock call duration. The ready path and callback-modified X remain
    covered separately.

    In a fresh 1,000-frame comparison the first 248 post-entry IRQ acceptances match; IRQ 249 in
    `$F018` at frame 113 is 8,159,906 UMC versus 8,159,910 SWK. The first continuous 48 kHz stereo
    mismatch moves from sample 108,014/frame 138 to sample 97,595/frame 125. At the relevant
    sound callback, acceptance is 9,011,932 UMC versus 9,011,954 SWK; callback entry is 108 clocks
    after acceptance in each, and the observed tone-period writes are 22 clocks late under SWK.
    The old 30-clock-early dispatch had partly cancelled accumulated IRQ drift, so correcting the
    dispatch exposes an earlier sample mismatch rather than resolving all audio timing. The entry
    envelope discrepancy described above remains.

    With the same in-memory `$F000` artwork neutralization as above, the first differing video frame
    remains 337 (two pixels, equal VRAM); the first frame-boundary VRAM difference moves from 615
    to 236 (one byte, equal video). A 1,000-frame no-input boot check of Brick Blaster, Baseball,
    Fantasy Travel, Basketball, Bao Qing Tian and the 4-in-1 cartridge compared UMC and the old and
    new SWK firmware: all 18 runs reached entry and produced nonblank output. The old and new SWK
    entry clocks and IRQ phases matched for all six; their 1,000-frame VRAM hashes matched per title,
    while some PCs, activity counts, RAM hashes and audible-frame counts differed.

- `$F027` small-redraw second-plane phase correction (UMC black-box comparison; Brick Blaster,
    no input, 1,000 post-entry frames):

    - The frame-337 difference was two pixels at `(49,105)` and `(50,105)`, with equal final VRAM.
      SWK entered the compositor 96 master clocks before UMC. Substituting UMC's compositor at
      SWK's existing entry removed the difference; substituting SWK at UMC's entry also matched.
      Thus the early entry exposed an intrinsic write-phase difference; adding an entry delay would
      hide it rather than correct the responsible service work.
    - At SWK's captured entry, the critical plane-1 write to byte column 6, row 105 occurred at
      call clock 39,590. UMC replayed from that same entry wrote at 39,628. The LCD's final pass over
      row 105 latched at 39,600: the old replacement exposed the new bits ten clocks before the
      latch, whereas UMC wrote after it.
    - The specialized 2x2 redraw batched 33 CPU cycles of fixed traversal cost at return. Moving
      19 of those cycles before the second-plane traversal, leaving 14 at return, shifts that
      plane's writes by 38 master clocks without changing total duration, access order or final
      output. This is a bounded phase correction, not an exact model of all small-redraw events:
      low-selector synthetic first/second tile writes in the first plane remain 16-28 clocks late;
      second-plane tile starts now range from 36 clocks late to 30 early. Higher-selector timing
      distribution also remains open.
    - A purpose-written synthetic redraw places the relevant byte write at clock 3,896, matching
      UMC, versus 3,858 before the fix. Two panel phases latch at 3,880 and 3,910 and verify opposite
      pixel results despite identical final VRAM. The regression passes UMC and current SWK and
      fails the old replacement; the complete synthetic call remains 10,596 clocks.

    | 1,000-frame no-input comparison with UMC | Before | After |
    | --- | ---: | ---: |
    | First logo-neutralized video difference | Frame 337, 2 pixels | Frame 389, 5 pixels |
    | First logo-neutralized frame-boundary VRAM difference | Frame 236, 1 byte | Frame 615, 2 bytes |
    | Matching video frames after artwork neutralization, frames 116-1,000 | 873/885 | 875/885 |
    | Matching VRAM frames in the same interval | 881/885 | 882/885 |
    | First post-entry IRQ-acceptance difference | Frame 113, IRQ 249 | Unchanged |
    | First continuous 48 kHz stereo difference | Sample 97,595, frame 125 | Unchanged |

    - The full 340-completed-call reports before and after are identical, including entry/return
      clocks, IRQ phases/counts and LCD/VRAM activity. Continuous audio streams are also identical
      before and after (788,716 stereo samples); Brick Blaster's entry remains 30,239,372 master
      clocks with IRQ age 218. The independent `$F000` artwork still differs normally; neutralization
      zeroes only differing post-call VRAM positions in both in-memory machines.
    - From identical UMC snapshots, all 142 no-input and 195 controller-cycle calls retain exact
      masked and live durations, ordered LCD values, final VRAM and checked non-stack state.
      In the 142-call isolated replay, differing captured-frame results remain 9 with IRQs masked
      and change from 8 to 9 with live IRQs; full-run improvement does not imply every isolated
      frame phase improves. A new Cube Up no-input run reached no compositor calls; the earlier
      141-call Start-and-A result was not rerun.
    - All four CTest tests pass. Nine uniform-selector synthetic phase probes retain their exact
      total durations. Before/after 1,000-frame SWK runs of Brick Blaster, Baseball, Fantasy Travel,
      Basketball, Bao Qing Tian and the 4-in-1 cartridge retain entry clocks/phases, endpoint PCs,
      final VRAM hashes and reported activity counts. Raw RAM hashes differ; Brick Blaster differs
      only in one stack byte after resident-code relocation.
    - Validation caveat: the older strict `gamatebiosf027` synthetic diagnostic fails identically
      before and after this change, including 64 sprite, 32 first-event, 516 stack, 256 combined and
      1,156 selector cases. Its SWK Brick Blaster corpus also rejects final RAM while matching
      duration, ports, pixels and other reported state. These are not new passing results; the
      snapshot comparisons and new targeted LCD-edge regression establish the narrower claims above.

- `$F027` small-object write cadence and frame-389 isolation (UMC black-box comparison; local
    experiment, no input, 1,000 post-entry frames):

    - Frame 389 differs at `(47,105)` and `(44..47,106)` despite equal frame-boundary VRAM.
      The active `$F027` began in frame 387. Previous SWK entered at master clock 58,357,524,
      112 clocks before UMC's 58,357,636, and its small-object write loop advanced rows every
      30 clocks rather than the measured 38. Both errors matter: replaying the old writer at UMC's
      entry still differs, and replaying UMC at the old SWK entry also differs.
    - The replacement now has a dedicated small-object output traversal. It emits each column's
      eight rows at 38-clock intervals, uses the measured column/plane transitions, and finalizes
      scratch state before output rather than at return. Empty object-record traversal is reduced
      from 342 to UMC's measured 340 clocks; compensating fixed scan work preserves the 6,326-clock
      empty-table baseline. The source loader's fixed work is recalibrated, while the large-object,
      shared selector and existing small-redraw timing are retained. The output helper uses
      previously unused firmware space; no service or game-specific entry delay was added.
    - From an identical UMC entry, all 32 final small-object row writes now have matching times.
      In particular, plane-0 byte column 5, row 105 moves from 159,186 to 159,372 clocks;
      plane-1 row 106 moves from 159,954 to 160,086. UMC's plane-0 row-105 latch is at 159,356,
      while row 106's plane-1 sampling edges are at 160,004 and 160,166. These crossings explain
      the changed pixels without a change in final VRAM. The complete live call stays 161,792 clocks.
    - Purpose-written synthetic objects in records 8 and 15, with a seven-pixel shift and RAM
      graphics, verify four exact write clocks across two rows/planes and two LCD entry phases.
      Record 15's clocks are 16,596/16,634/17,272/17,310; record 8 is 2,380 clocks earlier.
      Both calls last 17,662 clocks. The phases produce opposite row-105 results and the expected
      partially updated row 106. This regression passes UMC/current SWK and rejects previous SWK.
    - **Remaining full-run failure:** the changed instruction boundaries alter IRQ acceptance
      inside services. At frame 387 the current SWK entry is 58,357,476, now 160 clocks early.
      UMC substituted at that entry produces the same five frame-389 differences as SWK;
      current SWK substituted at UMC's entry matches. Thus the intrinsic write error is corrected,
      but the requested uninterrupted frame-389 correction is not finished. A counter-read probe
      separately verifies UMC/current `$F003`, `$F006` and `$F009` reads at `6 + 16*n` clocks,
      with equal controlled durations; their polling loops should not be changed merely to hide
      upstream IRQ phase. An exploratory `$F018` bit-7 delay reorder aligned IRQ 249 but left
      frame 389 unchanged and was discarded.

    | Validation | Before | Current |
    | --- | ---: | ---: |
    | First logo-neutralized video difference | Frame 389, 5 pixels | Frame 389, 5 pixels |
    | First frame-boundary VRAM difference | Frame 615, 2 bytes | Frame 236, 1 byte |
    | Matching video, frames 116-1,000 | 875/885 | 874/885 |
    | Matching VRAM, same interval | 882/885 | 881/885 |
    | Isolated no-input captured-frame mismatches, masked/live | 9/9 | 1/2 |
    | Isolated controller-cycle captured-frame mismatches, masked/live | Not remeasured on previous firmware | 0/0 |
    | First post-entry IRQ divergence | IRQ 249, frame 113 | Unchanged: 8,159,906 UMC / 8,159,910 SWK |
    | First continuous 48 kHz stereo divergence | Sample 97,595, frame 125 | Unchanged |
    | SWK continuous byte-FNV audio hash, 788,716 stereo samples | `CCA48E9C` | `E7ABF401` |

    - All 142 no-input and 195 controller-cycle snapshots retain exact masked/live durations,
      ordered LCD values, final VRAM and checked non-stack state. The new synthetic phase regression
      and all four CTest tests pass. The older strict checker's documented baseline failures were not
      rerun or relabeled as passing. Exact local write timing improves isolated output, but does not
      imply monotonic improvement of a whole run whose entry phases remain different.
    - Before/after 1,000-frame runs of Brick Blaster, Baseball, Fantasy Travel, Basketball,
      Bao Qing Tian and the 4-in-1 cartridge all reach entry and retain entry clocks/phases,
      nonblank/audible frame counts and reported IRQ/AY/LCD/VRAM/UART/bank activity counts.
      Brick Blaster's audio peak changes; the other five reported peaks do not. This checks six
      cartridges, not a full collection or gameplay sweep.
    - Evidence: UMC and Brick Blaster runs, LCD-write and counter-read timestamps,
      frame comparisons, and synthetic RAM graphics.

- `$F018` IRQ acceptance follow-up (local experiment; UMC black-box execution, Brick Blaster):

    - Equal total duration was hiding two instruction-boundary errors in the first pair-stream
      call. At call clock 44,932, four consecutive five-CPU-cycle pointer increments delayed
      acceptance by four master clocks. At 143,246, a six-CPU-cycle source read delayed the fifth
      IRQ by six clocks. The LCD writes themselves were already 52 clocks late at the latter
      edge; this pass does not claim to correct their absolute phase.
    - A linear high-selector group loop was explored and rejected: restoring its complete
      duration did not restore its interrupt-visible phases. The retained pointer update uses
      register increments and a single store, redistributing the existing fixed timing budget
      without adding stack depth. The fifth row's source fetch moves three CPU cycles ahead of
      its padding. Other fetches, all eight LCD write clocks, 32/34-clock write spacing, complete
      column/call durations and later service placements remain unchanged. Previously reserved
      firmware gaps hold the split column reader and pointer helper. No emulator CPU, IRQ timer,
      wait-loop or game-specific delay is changed.
    - From an identical UMC entry, the call-relative acceptance vector changes from
      `12160,44932,77702,110470,143246` to UMC's
      `12160,44928,77702,110470,143240`. The complete call remains 152,264 clocks.
      Three purpose-written synthetic cases check selector-128/224 pointer edges and a
      four-row, source-page-crossing read edge, with exact acceptance clocks, complete durations,
      final VRAM, retained registers/status and IRQ counter updates. They pass UMC/current SWK
      and reject the preceding SWK image.
    - Wider deadline probes remain explicitly partial. Four selectors (128/160/192/224),
      deadlines 160-600 every two clocks, improve exact acceptance counts from
      `101/77/73/70` to `105/81/77/74`, or 321 to 337 of 884. A four-row/two-plane selector-1
      stream, first source base `$62F9`, second `$6A00`, deadlines 400-5,500 every two clocks,
      regresses from 733 to 729 exact matches out of 2,551. These probes are not evidence of a
      universal IRQ phase correction. An initially broader fetch rescheduling was narrowed to
      the fifth row rather than retaining unrelated source-read phase changes.
    - In a fresh no-input, 1,000-post-entry-frame UMC/SWK comparison, first IRQ divergence advances
      from IRQ 249/frame 113 to IRQ 254/frame 115: 8,323,762 UMC versus 8,323,764 SWK.
      The next root is `$F015`, not the shared IRQ wrapper. Its second post-stream call enters
      identically at 8,319,950; the IRQ deadline is 3,810 call clocks, UMC accepts at 3,812,
      and SWK at 3,814, after its taken byte-loop branch at 3,808. Both complete in 19,734 clocks.
    - **No frame-389 or audio improvement is claimed:** entry remains 30,239,372 in both BIOSes,
      with IRQ age 218; both runs take 2,222 post-entry IRQs and generate 788,716 stereo samples.
      First audio difference stays at sample 97,595, frame 125; byte-FNV hashes remain
      `A5A77276` UMC / `E7ABF401` SWK. Logo-neutralized video first differs at frame 389,
      VRAM at 236; frames 116-1,000 retain 874/885 video and 881/885 VRAM matches.
      The relevant compositor entries remain 58,357,636 UMC / 58,357,476 SWK, 160 clocks apart.
    - Validation: all four CTest tests and all 1,373 boundary/layout, 1,280 live-status and
      131,072 decimal/flag F018 cases pass. The comparison uses UMC and Brick Blaster runs,
      IRQ/LCD timestamps, and synthetic streams. The collection-wide, controller-cycle, and NMI
      campaigns were not rerun.

- `$F015` IRQ acceptance correction (local experiment; UMC black-box execution, Brick Blaster):

    - After the F018 correction, the first remaining drift was IRQ 254 in the second post-stream
      bitmap copy. Both entered at post-entry clock 8,319,950. The IRQ became pending 3,810 clocks
      into the call; UMC accepted at 3,812, SWK after its taken byte-loop branch at 3,814.
      Both calls already took 19,734 clocks live and 19,426 with IRQs masked.
    - LCD-port measurements identified a broader fixed-work distribution error, not an incorrect
      complete duration: in four authentic calls SWK's masked port writes were 14-46 clocks early.
      Moving four CPU cycles from return padding to the common entry reduces that lead to 6-38
      clocks and matches the captured acceptance edge. Ordinary return padding loses two NOPs;
      the encoded-256-row return loses its two NOPs as well. This preserves both duration contracts
      and the source-read sequence, geometry, X/Y/V/I/D and stack behavior. CPU/IRQ emulation,
      wait loops and other service placement are unchanged.
    - A smaller two-CPU-cycle redistribution also matched the single authentic IRQ, but regressed
      the wider probe from 1,252 to 1,057 exact deadline matches and was rejected. The retained
      four-cycle redistribution improves the same matrix to 1,549/5,839; it is not justified by
      the Brick Blaster edge alone. The table records the remaining shape-specific regressions.

    | Synthetic geometry | Source bases | Deadlines tested | Previous exact | Current exact |
    | --- | --- | ---: | ---: | ---: |
    | 1x16 | `$6200` / `$6A00` | 771 | 140 | 187 |
    | 14x16 | `$6280` / `$6A60` | 1,401 | 205 | 419 |
    | 2x16, crossing | `$62F9` / `$6A7F` | 1,121 | 272 | 239 |
    | 1x256, crossing | `$62F9` / `$6A7F` | 1,401 | 350 | 423 |
    | 4x8, crossing | `$62FE` / `$6AFF` | 1,145 | 285 | 281 |
    | Total | | 5,839 | 1,252 | 1,549 |

    - The deadline grid uses every two clocks from two, ending more than 16 clocks before the uninterrupted
      UMC return, selecting the first 1,024 clocks, a +/-256-clock window around 3,810, a
      +/-512-clock window around the call midpoint, and the final 256 clocks. Callback dispatch
      is disabled and the tested initial X/Y are 24/40. All five uninterrupted durations remain
      equal among UMC, previous SWK and current SWK. Broad IRQ acceptance remains partial:
      two shapes regress despite the aggregate gain.
    - Two new purpose-written geometries check the 14x16 edge at deadline 3,810 and a crossing
      encoded-256-row edge at deadline 10,000, each with D/V clear and set. UMC/current SWK
      accept at 3,812 and 10,002; previous SWK accepts at 3,814 and 10,004. The regressions also
      require exact complete duration, one IRQ/counter update, expected VRAM, X/Y/V/I/D,
      the second source pointer and balanced stack. They pass UMC/current SWK and reject the
      previous firmware. All four CTest tests pass.
    - Four authentic Brick Blaster calls were replayed with IRQs masked, live, and with six-
      and 24-clock SWK entry lags: all 16 retain matching complete durations, ordered LCD
      values, final VRAM and captured frames. This does not claim matching port timestamps or
      the older F027-oriented comparator's out-of-contract A/status/scratch fields.
    - A fresh no-input, 1,000-post-entry-frame UMC/SWK comparison moves first IRQ divergence
      to IRQ 255/frame 116, inside F027: 8,356,530 UMC / 8,356,536 SWK. Entry remains
      30,239,372 in both; both take 2,222 IRQs and generate 788,716 stereo samples. Audio
      still first differs at sample 97,595/frame 125, with byte-FNV hashes
      `A5A77276` UMC / `E7ABF401` SWK. Logo-neutralized video/VRAM first differ at
      frames 389/236, and matching counts stay 874/881 of 885 frames from 116-1,000.
      The frame-387 compositor entries remain 58,357,636 UMC / 58,357,476 SWK.
    - Evidence: UMC and Brick Blaster runs, IRQ/LCD timestamps, and synthetic geometry probes.
      Arbitrary callback mutation and NMI were outside this validation.

- `$F027` IRQ-255 selector-capture correction (local experiment; UMC black-box execution,
  Brick Blaster):

    - The first call enters at post-entry clock 8,355,688, with IRQ age 31,926 and an
      842-clock deadline. UMC accepts at 842; previous SWK accepts at 848, after a four-CPU-cycle
      LCD selector read spanning clocks 840-848. Complete durations already match at 121,284
      clocks live / 120,052 masked. This is a work-distribution/instruction-boundary error,
      not a reason to change CPU or interrupt-timer emulation.
    - The generic large-redraw capture repeatedly increments, reloads and compares a scratch
      row counter. Y now holds that cursor and advances once its address is derived. The loop
      saves 72 CPU cycles across nine selectors and three columns; those cycles move to the
      existing large-redraw return delay. The output-only row-coordinate calculation moves
      after capture. Column-major selector capture, LCD event order/values, complete duration
      and checked non-stack return state are retained. The padded large-redraw allocation
      preserves the independently calibrated small-redraw/object paths.

    | First-call measurement, master clocks | Previous SWK | Current SWK | UMC |
    | --- | ---: | ---: | ---: |
    | IRQ 255, call-relative | 848 | 842 | 842 |
    | IRQ 256 / 257 / 258, call-relative | 33,616 / 66,388 / 99,162 | Unchanged | 33,614 / 66,382 / 99,152 |
    | First selector high-address write, masked | 282 | 260 | 226 |
    | Final selector low-address write, masked | 1,162 | 1,016 | 694 |
    | First redraw VRAM-data write, masked | 1,472 | 1,328 | 934 |
    | Live / masked complete duration | 121,284 / 120,052 | Unchanged | Same |

    - A register-counter-only candidate still accepted at 846. Advancing the cursor after
      deriving its address fixed IRQ 255 but, without moving output-only preparation, scored
      1,368/4,800 exact deadlines versus 1,405 previously. The retained combination scores
      1,416. A register-held absolute-row alternative saved 121 CPU cycles but left IRQ 255
      at 844 and scored 1,254/4,800; it was rejected. These are bounded probes, not a search
      proving universal equivalence.

    | Synthetic geometry | Record | Source bases | Deadlines | Previous exact | Current exact |
    | --- | ---: | --- | ---: | ---: | ---: |
    | Destination 40/104 | 0 | `$7000` / `$7800` | 1,200 | 377 | 343 |
    | Destination 40/104 | 7 | `$7000` / `$7800` | 1,200 | 358 | 327 |
    | Wrapped destination 249/255 | 0 | `$70F9` / `$787F` | 1,200 | 338 | 387 |
    | Wrapped destination 249/255 | 7 | `$70F9` / `$787F` | 1,200 | 332 | 359 |
    | Total | | | 4,800 | 1,405 | 1,416 |

    - The grid tests every two-clock deadline from 2 through 2,400 with zero selectors,
      callback dispatch disabled and D clear. Each previous/current acceptance is compared
      directly with UMC. Two ordinary-coordinate shapes regress despite the net gain of 11.
      Selector-write phase improves, but remains hundreds of clocks late; this correction
      does not claim matching capture/output scheduling.
    - Four focused synthetic cases combine first/last large-record positions, ordinary/wrapped
      destination coordinates and ordinary/crossing source bases, each with C/V clear or set
      and D clear. Deadlines 842/820 accept at 842/822 in UMC/current SWK, versus 848/826
      previously. Expected VRAM, complete duration, one IRQ/counter update, balanced stack,
      registers/status and retained scratch state pass. The independent wrapper boots each
      BIOS first; UMC/current pass and previous SWK fails. An exploratory D-set case diverged
      in duration (23,982 UMC / 15,552 SWK); D-set behavior remains outside this contract.
    - All four CTest tests passed; the final focused suite passed after refining the status
      cases. Across 142 no-input and 195 controller-cycle snapshots, all 674 masked/live
      replays retain matching durations, ordered LCD values, VRAM and checked non-stack state.
      Captured-frame differences remain one masked/two live without input and zero/zero with
      controller-cycle input. This is not a new Cube Up or collection-wide campaign.
    - A fresh no-input 1,000-post-entry-frame comparison moves the first IRQ difference to
      IRQ 256/frame 116: 8,389,302 UMC / 8,389,304 SWK post-entry clocks. Entry remains
      30,239,372, with 2,222 IRQs and 788,716 stereo samples per BIOS. Audio first differs at
      sample 97,595/frame 125; byte-FNV hashes remain `A5A77276` UMC / `E7ABF401` SWK.
      Logo-neutralized video still first differs at frame 389 (five pixels), frame-boundary
      VRAM at frame 236 (one byte), with 874/881 matching video/VRAM frames of 885 from
      116-1,000. Frame-387 compositor entries stay 58,357,636 UMC / 58,357,476 SWK.
    - Evidence: UMC and Brick Blaster runs, IRQ/LCD timestamps, and synthetic geometry probes.
      Arbitrary callback mutation, NMI, and D-set entry remain open.

- `$F027` IRQ-256 background/source ordering correction (local experiment; UMC black-box
  execution, Brick Blaster):

    - After IRQ 255 matched, the first remaining difference was IRQ 256/frame 116, at post-entry
      clocks 8,389,302 UMC / 8,389,304 SWK. Both were executing seven-cycle instructions;
      SWK's paired large-object shift loop was two clocks behind UMC's acceptance boundary.
      The same call still took 121,284 clocks live / 120,052 masked in both.
    - LCD/ROM timing exposed a broader ordering error: UMC starts capturing background at call
      clock 14,486 with 208 object/redraw source reads completed; previous SWK waits until
      33,518, after 272 reads and the horizontal shifts. Background capture now precedes source
      preparation and shifts for both object sizes. It starts at 14,572 with 208 reads, reducing
      the initial control-write lag from 19,032 to 86 clocks. Source buffers and captured
      background buffers are separate; ordinary output values and returned state are preserved.
    - Directly moving the reader changed branch-page costs: the first call became 244 clocks
      long and the combined synthetic contract 120 clocks long. That layout was rejected.
      A local reader subroutine instead preserves the calibrated composite/writer and subsequent
      service addresses. Its JSR/RTS/skip-JMP cost is 15 CPU cycles; three fewer five-cycle delay
      iterations in each large-zero, large-shifted and small-source path retain complete durations.
      Seven bytes of reserved large-redraw padding accommodate the new control flow. This adds
      one temporary two-byte stack frame; no exact stack-footprint or alias contract is claimed.
    - Background-first ordering alone accepted IRQ 256 four clocks early, at 33,610. Moving one
      of the four existing per-shift NOPs ahead of the paired row loop sets the captured boundary
      to UMC's 33,614 without changing the shift slope, complete duration or output-write phase.
      IRQs 255/256 now match at 842/33,614; IRQs 257/258 remain 66,388/99,162 versus UMC's
      66,382/99,152. CPU, IRQ timer, wait services and frontend behavior are unchanged.
    - Four new synthetic cases use selector `$80`, large records 0/6, shifts 1/7, ordinary and
      crossing source bases, C/V clear or set, and D clear. UMC/current SWK accept deadlines
      15,604/20,432 exactly; previous SWK accepts at 15,606/20,434. The regressions require
      background-buffer capture before the first source-buffer update, expected VRAM, exact
      whole-call duration, one IRQ/counter update, balanced stack and retained registers/status.
      A booted independent wrapper passes UMC/current SWK and rejects previous SWK on ordering.

    | Object shape | Record | Selector | Source bases | Deadlines | Previous exact | Current exact |
    | --- | ---: | --- | --- | ---: | ---: | ---: |
    | Large, shift 0 | 0 | `$00` | `$7000` / `$7800` | 1,154 | 393 | 375 |
    | Large, shift 1 | 0 | `$80` | `$7000` / `$7800` | 1,154 | 377 | 399 |
    | Large, shift 7 | 0 | `$80` | `$7000` / `$7800` | 1,154 | 351 | 392 |
    | Large, shift 7, crossing | 6 | `$80` | `$70F9` / `$787F` | 1,153 | 357 | 325 |
    | Small, shift 0 | 8 | `$80` | `$7000` / `$7800` | 1,153 | 414 | 374 |
    | Small, shift 4, crossing | 15 | `$7F` | `$70F9` / `$787F` | 1,153 | 427 | 437 |
    | Total | | | | 6,921 | 2,319 | 2,302 |

    - This grid uses every two-clock deadline in the first 1,024 clocks, within +/-512 of the
      uninterrupted call midpoint, and in the final 256 clocks of the deadline range. That
      range ends at the earlier of return-minus-32 and 32,752 clocks. Coordinates are
      `40 + shift` / 104, callbacks disabled, D clear. Every result is an executed first-IRQ
      comparison, not a predicted instruction-boundary proxy. Three shapes regress; aggregate
      matches lose 17. The correction is supported by measured event ordering and the captured
      IRQ, not a claim of general deadline improvement.
    - A broader record-position probe also exposed a pre-existing, independent record-7 size
      boundary error. With shift 7, selector `$80`, coordinates 47/104 and crossing bases,
      UMC takes 41,338 masked clocks and writes 96 VRAM bytes; previous/current SWK both take
      17,920 and write 32. The post-copy index is already `$40` when size dispatch tests it,
      selecting the small path. This task does not change it; record 6 is used in the ordinary
      large-object deadline matrix. Record 7 is inactive in the captured first Brick Blaster call.
    - All four CTest tests pass. Across 142 no-input and 195 controller-cycle snapshots,
      all 674 masked/live replays retain matching durations, ordered LCD values, final VRAM
      and checked non-stack state. Captured-frame differences remain one masked/two live
      without input and zero/zero with controller-cycle input. The frame-387 call remains
      161,792 clocks live / 160,560 masked and produces identical captured frames at UMC entry.
    - Fresh no-input, 1,000-post-entry-frame runs move the first IRQ difference to IRQ 257/frame
      117: 8,422,070 UMC / 8,422,076 SWK. Both still enter at 30,239,372, take 2,222 IRQs
      and produce 788,716 stereo samples. First audio difference remains sample 97,595/frame
      125; byte-FNV hashes are now `A5A77276` UMC / `100C57CA` SWK, versus `E7ABF401` SWK.
      Logo-neutralized video still first differs at 389, but by one pixel rather than five.
      Frame-387 entry improves from 160 clocks early to 32: 58,357,604 SWK / 58,357,636 UMC.
      Video/VRAM matching counts improve from 874/881 to 875/883 of 885 frames (116-1,000).
      First frame-boundary VRAM difference remains frame 236 but grows from one byte to three.
    - Remaining event-order deficiency: the large object's later control write, first-call
      event 449, still follows source/composite work in SWK rather than preceding the source
      reads. It remains at 45,306 versus 22,676 masked clocks. Background row/address cadence,
      general IRQ phase, arbitrary callback mutation, NMI, D-set and stack aliases remain open.
    - Evidence: UMC and Brick Blaster runs, IRQ/LCD/source-read timestamps, and synthetic
      geometry probes. The Cube Up and collection-wide campaigns were not rerun.

- `$F027` IRQ-257 composite-order correction (local experiment; UMC black-box execution,
  Brick Blaster):

    - IRQ 257 became pending at first-call clock 66,378. Previous SWK accepted at 66,388
      after a composite-buffer read; UMC accepted at 66,382. Complete durations already
      matched. Buffer-write watches exposed a work-order/cadence discrepancy rather than
      an IRQ-wrapper or emulator-timer error.

    | Composite measurement | Previous SWK | Current SWK | UMC |
    | --- | ---: | ---: | ---: |
    | Buffer traversal | Ascending | Descending | Descending |
    | Large-object pair spacing, master clocks | 102 | 90 | 90 |
    | Plane-0 to plane-1 store spacing | 32 | 30 | 30 |
    | Small-object pair spacing | 102 | 90 | 92 |
    | First plane-0 composite store, captured zero-shift object, live call clock | 65,752 | 65,678 | 65,678 |
    | IRQs 255-258, live call-relative clocks | 842 / 33,614 / 66,388 / 99,162 | 842 / 33,614 / 66,382 / 99,152 | Same as current |
    | Complete live / masked first-call duration | 121,284 / 120,052 | Unchanged | Same |

    - The independent compositor counts X down and keeps the mask in Y instead of a zero-page
      spill. Its loop stays within one page. The large zero-shift path selects the last byte
      directly instead of doing fixed delay work ahead of compositing. A fixed-budget helper
      restores removed work after compositing: including JSR/RTS, 323 CPU cycles for large
      zero shift, 282 for large shifted and 92 for small objects. Two small-source padding
      cycles move into that helper's small-object dispatch. Ordinary writer phases, complete
      durations and returned state remain unchanged.
    - An initial inline-delay layout moved the later small-redraw service by 24 bytes,
      changing branch-page costs: the first object's background capture was 20 clocks early
      and the combined synthetic call was 20 clocks short. It was rejected. The retained
      layout uses 26 previously unused bytes after the small-object writer, preserving later
      service addresses and a 4 KiB image. The timing helper adds a temporary two-byte stack
      frame, not an exact stack-footprint guarantee. Mask/scratch visibility during a call
      and arbitrary callback/NMI/alias mutation remain outside the checked contract.
    - Three purpose-written RAM-graphics cases cover large zero shift in record 0, large shift
      7 in record 6 and small shift 4 in record 8. They check descending composite order,
      30-clock plane-pair spacing, 90-clock large-object cadence, complete duration, unchanged
      VRAM, registers/status and balanced stack. Independently booted UMC/current SWK pass;
      previous SWK fails the order assertion. Small-object 92-clock cadence is explicitly
      **not** claimed: current SWK is still two clocks early per pair.

    | Object shape | Deadlines | Previous exact | Current exact |
    | --- | ---: | ---: | ---: |
    | Large shift 0, record 0, selector `$00`, sources `$7000/$7800` | 1,154 | 375 | 372 |
    | Large shift 1, record 0, selector `$80`, same sources | 1,154 | 399 | 399 |
    | Large shift 7, record 0, selector `$80`, same sources | 1,154 | 392 | 392 |
    | Large shift 7, record 6, selector `$80`, sources `$70F9/$787F` | 1,153 | 325 | 362 |
    | Small shift 0, record 8, selector `$80`, sources `$7000/$7800` | 1,153 | 374 | 374 |
    | Small shift 4, record 15, selector `$7F`, sources `$70F9/$787F` | 1,153 | 437 | 437 |
    | Total | 6,921 | 2,302 | 2,336 |

    - This repeats the preceding six-shape deadline grid with booted synthetic cartridges:
      every two-clock deadline in the first 1,024 clocks, within +/-512 of the uninterrupted
      midpoint and in the final 256 clocks of the range ending at `min(return - 32, 32752)`.
      Coordinates are `40 + shift` / 104, callbacks disabled, D clear. Results are executed
      first-IRQ acceptances, not predicted boundaries. Uninterrupted durations match in all
      six shapes. Aggregate matches gain 34, but the zero-shift shape loses three; this grid
      samples selected windows, not every composite-loop boundary or general IRQ equivalence.
    - All four CTest tests pass. All 674 masked/live replays of 142 no-input and 195
      controller-cycle UMC snapshots retain exact durations, ordered LCD values/counts,
      final VRAM and checked non-stack state. Captured-frame differences remain one masked /
      two live without input and zero/zero with the explicit controller-cycle input schedule.

    | Continuous no-input comparison, 1,000 post-entry frames | Previous SWK | Current SWK | UMC |
    | --- | ---: | ---: | ---: |
    | First differing IRQ | 257, frame 117, +6 clocks | 259, frame 118, -4 clocks | Reference |
    | First remaining differing IRQ, post-entry clocks | Not this edge | 8,487,608 | 8,487,612 |
    | First continuous stereo mismatch, zero-based sample / frame | 97,595 / 125 | 106,420 / 136 | Reference |
    | Little-endian byte-FNV audio hash, 788,716 stereo samples | `100C57CA` | `61C2B4FD` | `A5A77276` |
    | First logo-neutralized video difference | Frame 389, 1 pixel | Unchanged | Reference |
    | First frame-boundary VRAM difference | Frame 236, 3 bytes | Frame 236, 2 bytes | Reference |
    | Matching video / VRAM frames, frames 116-1,000 | 875 / 883 of 885 | Unchanged | Reference |
    | Frame-387 compositor absolute entry | 58,357,604 | 58,357,572 | 58,357,636 |

    - Both enter at 30,239,372, IRQ age 218 and audio-sample phase 1,532,000, and take 2,222
      post-entry IRQs. The entry envelope-state discrepancy is not fixed. Frame-389 entry
      phase worsens from 32 to 64 clocks early despite correcting IRQs 257/258. No full-run
      video fix is claimed. Final Brick Blaster RAM/video/VRAM hashes, PC, sample count and
      reported IRQ/AY/LCD/VRAM/UART/bank activity counts match previous SWK; audio hashes and
      peak differ.
    - Representative before/after boot validation runs 1,000 post-entry frames without input
      for Brick Blaster (32 KiB), Baseball (64 KiB), Fantasy Travel (128 KiB), Basketball
      (256 KiB), Bao Qing Tian (512 KiB) and the fingerprint-selected 4-in-1 mapper. All reach
      entry without traps and preserve entry state, frame-1,000 video/PC and reported activity
      counts. Fantasy Travel, Basketball, Bao Qing Tian and 4-in-1 have identical selected
      endpoint metadata; Baseball's audio and whole-RAM hashes differ. A focused check finds
      Baseball's 13 changed RAM bytes entirely in stack page `$0100-$01FF`, with no changed
      non-stack RAM; continuous audio first changes at sample 521,705/frame 662, and IRQ timing
      first changes at IRQ 97/frame 45. These are baseline/current differences, not UMC accuracy
      claims. This is six cartridges, not a full collection or gameplay sweep; Bit was not rerun
      under the UMC-reference policy.
    - Remaining: IRQ 259, record-7 size dispatch, small-object composite cadence, source/clear
      traversal and background-capture cadence. The later large-object control write remains
      at 45,306 SWK / 22,676 UMC masked call clocks and still follows source/composite work.
    - Evidence: UMC and Brick Blaster runs, IRQ and buffer-write timestamps, and synthetic
      RAM graphics and deadline probes.

- `$F027` IRQ-259 selector-capture correction (local experiment; UMC black-box execution,
  Brick Blaster):

    - The second F027 call enters at post-entry clock 8,477,590 with IRQ age 22,750 in both
      machines. IRQ 259 becomes pending at call clock 10,018. Previous SWK accepts immediately
      at a taken capture-row branch boundary; UMC accepts at 10,022. Masked complete duration
      already matches at 170,688 clocks, so adding a whole-call delay would address the wrong
      contract.
    - The retained reader advances Y after the selector read rather than before the high-address
      write. A two-CPU-cycle entry instruction keeps high/low-address and selector-read phases
      unchanged while moving the buffer-store and row-tail boundaries four master clocks later.
      The fixed 3x3 capture initializes X to `$F7`, stores through `$0211,X` into `$0308-$0310`,
      then wraps X to zero. Using that zero for plane initialization removes two CPU cycles
      after capture, preserving renderer phase and total duration without changing return padding.
    - The column step retains its 14-CPU-cycle budget: zero-page increment, forced absolute
      load, immediate compare against the fixed width 3, then the branch. Moving one cycle
      from the compare to the load preserves the existing wrapped-coordinate IRQ edge.
      The dispatcher establishes width 3; arbitrary in-flight dimension mutation is not a
      supported contract. Biased indexing changes transient X and RAM dummy-read addresses,
      not selector destinations or returned state. Exact in-flight register, scratch, stack
      or dummy-read footprints are not claimed.
    - Rejected variants: simply moving one return NOP to entry and deferring Y fixes IRQ 259
      but changes the existing wrapped deadline 820 acceptance from 822 to 820. Seven entry
      CPU cycles instead accept that edge at 824 and IRQ 259 at 10,020. A Y-based 14-cycle
      column cursor retains focused edges but yields only 1,292/4,800 wider deadline matches;
      the zero-ending buffer cursor improves that to 1,364. Retaining the memory increment
      with the forced absolute load improves it to 1,412.
    - The new purpose-written ordinary-coordinate regression makes IRQ pending at 890 and
      requires acceptance at 894, alongside the retained 842-to-842 and wrapped 820-to-822
      cases. All run with P=`$20/$61`, checking full duration, VRAM, returned registers/status,
      stack balance, counters and scratch. Independently booted UMC/current SWK pass;
      previous SWK fails the new assertion by accepting at 890.

    | Redraw shape, selector 0, callbacks disabled, D clear | Deadlines | Previous exact | Current exact |
    | --- | ---: | ---: | ---: |
    | Record 0, x/y 40/104, sources `$7000/$7800` | 1,200 | 343 | 342 |
    | Record 7, same coordinates/sources | 1,200 | 327 | 326 |
    | Record 0, x/y 249/255, sources `$70F9/$787F` | 1,200 | 387 | 386 |
    | Record 7, same wrapped coordinates/sources | 1,200 | 359 | 358 |
    | Total | 4,800 | 1,416 | 1,412 |

    - This executes every even pending deadline from 2 through 2,400 against independently
      booted UMC, previous SWK and current SWK. The aggregate loses four exact matches despite
      fixing the authentic edge and preserving the named regressions. General capture timing
      is not fixed: rows remain 84 SWK / 50 UMC clocks apart. First control writes improve
      from 160 to 164 against UMC's 166; first high-address/read/write phases remain
      260/292/1,328 SWK versus 226/242/934 UMC. Broader phase regressions remain an explicit
      limitation rather than evidence of universal improvement.
    - All four CTest tests pass. The BIOS remains 4 KiB with unchanged segment boundaries,
      including small redraw at `$FE28`, IRQ at `$FF1B` and small object at `$FF6A`.
      All 674 masked/live replays of 142 no-input and 195 controller-cycle UMC snapshots
      retain complete durations, IRQ counts, ordered LCD values/counts, final VRAM and checked
      non-stack state. Captured-frame differences remain one masked/two live without input
      and zero/zero with the explicit controller-cycle schedule. First and second masked
      F027 durations remain 120,052 and 170,688 clocks.
    - Fresh no-input, 1,000-post-entry-frame execution matches IRQs 255-259. IRQ 259 now
      accepts at post-entry 8,487,612 / second-call 10,022. The next drift is IRQ 260 in
      frame 118: 8,520,386 SWK / 8,520,380 UMC, second-call 42,796 / 42,790. Entry remains
      30,239,372, IRQ age 218 and sample phase 1,532,000; both take 2,222 IRQs and produce
      788,716 stereo samples. First continuous audio mismatch remains sample 106,420/frame
      136, and byte-FNV hashes remain `61C2B4FD` SWK / `A5A77276` UMC.
    - Logo-neutralized video still first differs at frame 389 by one pixel, VRAM at frame
      236 by two bytes. Video/VRAM matching counts remain 875/883 of 885 frames (116-1,000).
      Frame-387 compositor entry remains 58,357,572 SWK / 58,357,636 UMC, with matching
      161,792-clock live duration. No continuous audio or video improvement is claimed.
    - Baseline/current SWK runs for 1,000 post-entry frames without input cover Brick Blaster
      (32 KiB), Baseball (64 KiB), Fantasy Travel (128 KiB), Basketball (256 KiB),
      Bao Qing Tian (512 KiB) and the fingerprint-selected 4-in-1 mapper. All reach entry
      without traps; every reported entry, endpoint, audio/RAM/video hash and activity field
      is unchanged. This is six cartridges, not a full collection or gameplay sweep; Bit
      was not rerun under the UMC-reference policy.
    - Evidence: UMC and Brick Blaster runs, IRQ/LCD/VRAM-read timestamps, and synthetic
      geometry and deadline probes.

- `$F027` IRQ-260 background address-pair correction (local experiment; UMC black-box
  execution, Brick Blaster):

    - IRQ 260 becomes pending at second-call clock 42,786. Previous SWK accepts at 42,796,
      UMC at 42,790. SWK is capturing a large object's background: its high-address write is
      at 42,774, then a six-clock scratch load separates it from the low-address write at
      42,788. UMC's observed high/low pairs are eight clocks apart; SWK's are 14 apart.
      The mismatch is in the reader's work placement, not total duration or IRQ emulation.
    - The independent reader retains the computed column in A while initializing its row
      counter through Y. It writes high then low consecutively, reloads the column after
      storing the captured byte and advancing the cursors, then decrements the row counter.
      The low write moves to 42,782 and IRQ acceptance to 42,790. High-address timestamps,
      row/column traversal order, row budget, uninterrupted source/composite/writer phase,
      complete duration and code size remain unchanged. No delay instructions or game-specific
      conditions are added.
    - Two purpose-written masked cases exercise a large object in record 0 at 40/104 and a
      small object in record 15 at wrapped coordinates 249/255. All 128 background high/low
      pairs must be eight master clocks apart; modeled VRAM, complete duration, registers/status
      and balanced stack must also match. A third object IRQ case makes pending deadline 1,382
      accept at 1,386 under both P=`$20/$61`; previous SWK accepts at 1,384. Independently
      booted UMC/current SWK pass; previous SWK fails the spacing test at its first pair, 14 clocks.

    | Object shape, selector `$80`, callbacks disabled, D clear | Pending-clock window | Deadlines | Previous exact | Current exact | Gained / lost |
    | --- | --- | ---: | ---: | ---: | ---: |
    | Large record 0, x/y 40/104, sources `$7000/$7800` | 1,196-9,206 | 4,006 | 931 | 1,013 | 472 / 390 |
    | Large record 6, x/y 249/255, sources `$70F9/$787F` | 3,236-11,246 | 4,006 | 941 | 1,023 | 472 / 390 |
    | Small record 8, x/y 40/104, sources `$7000/$7800` | 3,960-6,454 | 1,248 | 297 | 297 | 141 / 141 |
    | Small record 15, x/y 249/255, sources `$70F9/$787F` | 6,340-8,834 | 1,248 | 297 | 297 | 141 / 141 |
    | Total | | 10,508 | 2,466 | 2,630 | 1,226 / 1,062 |

    - Each window spans the union of UMC/previous/current capture activity: 32 clocks before
      the earliest first high-address write through 48 clocks after the latest final low write.
      Every even pending deadline is executed independently against all three booted synthetic
      machines. These are actual first-IRQ acceptances, not predicted boundaries. The aggregate
      gains 164 exact matches, but loses 1,062 previously matched cases while gaining 1,226;
      the small-object totals are unchanged. This is a new capture-focused grid, not a rerun
      or numerical continuation of the earlier six-shape object-window grid.
    - Full background timing remains partial. In the second live call, uninterrupted large-object
      row spacing remains 64 SWK / 82 UMC clocks and column transitions 170 / 102. The address-pair
      correction does not make absolute row phases, capture duration or all interrupt boundaries
      equal. Exact transient registers, scratch/dummy-read footprints, arbitrary callback mutation,
      NMI, D-set and aliases remain outside the checked contract.
    - All four CTest tests pass. All 674 masked/live replays of 142 no-input and 195
      controller-cycle UMC snapshots retain complete durations, IRQ counts, ordered LCD values,
      final VRAM and checked non-stack state. Captured-frame differences remain one masked/two
      live without input and zero/zero with the explicit controller-cycle schedule. First and
      second complete live calls remain 121,284 and 172,228 clocks; their masked contracts
      remain exact. The image is 4 KiB and all segment boundaries are unchanged.
    - Fresh no-input, 1,000-post-entry-frame execution matches IRQs 255-260. IRQ 260 now
      accepts at post-entry 8,520,380 / second-call 42,790. The next drift is IRQ 261/frame
      119: 8,553,152 SWK / 8,553,148 UMC, second-call 75,562 / 75,558. Both still enter at
      30,239,372, IRQ age 218 and sample phase 1,532,000, take 2,222 IRQs and produce
      788,716 stereo samples. First continuous audio mismatch remains sample 106,420/frame
      136; SWK byte-FNV changes from `61C2B4FD` to `1FC431F0`, versus UMC `A5A77276`.
    - Logo-neutralized video still first differs at frame 389, but worsens from one pixel to
      five. First frame-boundary VRAM difference remains frame 236 and falls from two bytes
      to one; matching video/VRAM frame counts remain 875/883 of 885 (116-1,000).
      Frame-387 compositor entry worsens from 64 to 96 clocks early: 58,357,540 SWK versus
      58,357,636 UMC. Its live duration remains 161,792. Matching this IRQ and address-pair
      spacing is not a continuous audio/video fix.
    - Baseline/current SWK runs for 1,000 post-entry frames without input cover Brick Blaster
      (32 KiB), Baseball (64 KiB), Fantasy Travel (128 KiB), Basketball (256 KiB),
      Bao Qing Tian (512 KiB) and the fingerprint-selected 4-in-1 mapper. All reach entry
      without traps and preserve entry metadata, final video/RAM/VRAM, PCs and reported
      IRQ/AY-write/LCD/VRAM/UART/bank counts. Brick Blaster's audio hash, peak and AY-active
      sample counts change. Baseball's A/C active-sample counts each increase by one; its
      other reported metadata is unchanged. The other four reports are identical. These
      are bounded before/after results, not UMC accuracy, collection-wide or gameplay claims.
      Bit was not rerun under the UMC-reference policy.
    - Methodological limit: the first divergent IRQ is useful for locating a service defect,
      not a sufficient optimization objective. This change is supported by measured bus-pair
      spacing across object sizes and a wider capture-window probe. Subsequent work should
      establish complete capture scheduling and validate several caller shapes rather than
      adding padding solely to align the next Brick Blaster IRQ.
    - Evidence: UMC and Brick Blaster runs, IRQ/LCD timestamps, and synthetic geometry and
      deadline probes.

- `$F027` complete background-capture schedule (local experiment; UMC black-box execution,
  synthetic objects and Brick Blaster):

    - The objective is the complete hardware-visible capture contract, not another isolated
      Brick Blaster IRQ boundary. Four synthetic shapes cover large record 0 at 40/104, large
      record 6 at wrapped 249/255, small record 8 at 40/104, and small record 15 at 249/255.
      Sources are `$7000/$7800` for ordinary shapes and `$70F9/$787F` for wrapped shapes;
      selector is `$80`, callbacks are disabled, and P is `$24`.
    - UMC's first control occurs at `1132 + 340*record + (small ? 44 : 0)` clocks. The first
      high-address write is 96 clocks later. Every captured row then performs high, low,
      VRAM read and buffer store at successive eight-clock intervals. Large-object rows are
      82 clocks apart; the two column transitions are 102 and 96 clocks. Small-object rows
      are 74 clocks apart and their column transition is 94 clocks. Both plane transitions
      are 146 clocks. These timings survive the tested Y wrap and source-base changes.
      Large objects issue the next control 148 clocks after the final captured buffer store,
      before source fetches. Small objects have no corresponding pre-source control.

    | Synthetic shape | First control | First high address | Final captured store | Complete masked duration |
    | --- | ---: | ---: | ---: | ---: |
    | Large record 0 | 1,132 | 1,228 | 9,174 | 30,676 |
    | Large record 6, wrapped | 3,172 | 3,268 | 11,214 | 32,242 |
    | Small record 8 | 3,896 | 3,992 | 6,422 | 14,138 |
    | Small record 15, wrapped | 6,276 | 6,372 | 8,802 | 14,680 |

    - The independent reader uses separate cycle-counted large/small column loops with an
      explicit final row and unrolled column calls. The final row comparison supplies carry
      for column and plane arithmetic. Record copying is unrolled into existing reserved
      gaps; inactive records retain their 340-clock cost, while active-record fixed work is
      placed after capture. Large source traversal derives tile-row and column completion
      from its buffer index rather than a separate row counter. Fixed-budget work is
      rebalanced rather than increasing complete service durations.
    - Early candidates matched capture but moved the small-object output 108 clocks early,
      or placed the descending composite loop across a page boundary. Neither is retained.
      The final candidate preserves the existing small-object write/pixel-phase regressions,
      all six focused redraw/object IRQ cases under both statuses, complete selector/shift
      matrices, and the large-object 90-clock/30-clock composite cadence. A link-time
      assertion now prevents that composite branch from crossing a page.
    - The image remains 4 KiB. CODE, bitmap, compositor, small-redraw, IRQ and small-object
      segment start addresses remain unchanged. Space comes from replacing `$F00F`'s
      206-NOP ready delay with an equal 412-CPU-cycle Y loop. Y is preserved by the IRQ
      wrapper; the loop does not disturb V. The masked duration remains 15,930 clocks and
      hardware writes remain before the changed delay. Four late pending deadlines under
      P=`$20/$60` preserve its 16,072-clock one-IRQ duration, balanced stack and return ABI
      in independently booted UMC/current machines. This does **not** preserve its instruction
      boundaries: a separate tail grid regresses from 153 to 142 exact matches out of 465,
      with 67 gains and 78 losses. The layout dependency is an explicit limitation, not an
      unrelated accuracy improvement.
    - The permanent background regression checks all 256 captured rows across these four
      shapes: absolute high/low writes, VRAM-read timing through address advancement, and
      sentinel-observed RAM stores, plus control order, full duration, modeled VRAM,
      registers/status and stack balance. Independently booted UMC and current SWK pass;
      the prior firmware fails the first capture-control timestamp. Existing IRQ and
      output-phase expectations were retained, not changed to accept the candidate.

    | Capture pending window | Deadlines | Previous exact | Current exact | Gained / lost |
    | --- | ---: | ---: | ---: | ---: |
    | Large record 0: 1,196-9,206 | 4,006 | 1,013 | 2,128 | 1,577 / 462 |
    | Large record 6: 3,236-11,246 | 4,006 | 1,023 | 2,128 | 1,568 / 463 |
    | Small record 8: 3,960-6,454 | 1,248 | 297 | 690 | 501 / 108 |
    | Small record 15: 6,340-8,834 | 1,248 | 297 | 690 | 501 / 108 |
    | Total | 10,508 | 2,630 | 5,636 | 4,147 / 1,141 |

    - The capture grid retains the prior windows and executes every even pending deadline
      independently against booted UMC, previous SWK and current SWK. Bus cadence is exact
      in the tested shapes, but intervening IRQ acceptance is only 5,636/10,508 exact.
      In particular, continuous no-input execution no longer retains several previously
      aligned IRQs: the first difference moves from IRQ 261 to IRQ 256, frame 116, at
      post-entry 8,389,306 SWK / 8,389,302 UMC. First-call IRQs 255-258 are now
      842/33,618/66,388/99,160 SWK versus 842/33,614/66,382/99,152 UMC. Second-call
      IRQs 259/260 are 10,026/42,796 SWK versus 10,022/42,790 UMC. Their post-entry clocks
      are 8,487,616/8,520,386 SWK versus 8,487,612/8,520,380 UMC.
    - All four CTest tests pass. All 674 authentic masked/live replays of 142 no-input and
      195 explicit controller-cycle UMC snapshots retain complete durations, IRQ counts,
      ordered LCD values/counts, final VRAM and checked non-stack state. Captured-frame
      differences remain one masked/two live without input and zero/zero with controller
      input; final LCD accumulators match throughout. In the first masked authentic call,
      capture control at 14,486 and post-capture control at 22,676 now match UMC, with 208
      source reads completed at each boundary. Source/composite/writer timing is not thereby
      exact.
    - Continuous 1,000-frame no-input execution retains first/second live-call durations
      121,284/172,228, entry at 30,239,372, IRQ age 218, sample phase 1,532,000, 2,222
      IRQs and 788,716 stereo samples. First audio difference remains sample 106,420/frame
      136; current byte-FNV is `4B9E4FDA` versus previous `1FC431F0` and UMC `A5A77276`.
      First logo-neutralized video difference remains frame 389/five pixels. The first
      frame-boundary VRAM difference moves from frame 236/one byte to frame 615/two bytes;
      matching video/VRAM frames remain 875/883 of 885, frames 116-1,000. Frame-387 compositor
      entry worsens from 96 to 112 clocks early: 58,357,524 SWK / 58,357,636 UMC. No
      overall audio/video alignment fix is claimed. Its final small-object first-column
      plane-0 row-105 / plane-1 row-106 writes retain matching call-relative timestamps
      159,372/160,086 despite the differing absolute entry phase.
    - Baseline/current 1,000-frame no-input runs cover Brick Blaster (32 KiB), Baseball
      (64 KiB), Fantasy Travel (128 KiB), Basketball (256 KiB), Bao Qing Tian (512 KiB)
      and the fingerprint-selected 4-in-1. All reach entry without traps, preserving entry
      metadata, endpoint video/VRAM/PC, non-stack RAM and reported IRQ/AY-write/LCD/VRAM/UART/bank
      counts. Brick Blaster/Baseball differ in 11/four stack bytes and audio metadata;
      the other four reports are identical. This is six cartridges, not a full collection or
      gameplay campaign. Bit was not rerun under the UMC-reference policy.
    - Remaining priority: characterize the whole source-fetch/composite schedule and small
      composite cadence, preserving the capture contract rather than flattening individual
      IRQs. Reassess the `$F00F` layout tradeoff, record-7 size dispatch, arbitrary callback/NMI
      mutation, decimal behavior and mutable aliases before claiming broader equivalence.
    - Evidence: UMC and Brick Blaster runs plus synthetic geometry, bus-event, and
      pending-deadline probes.

- `$F027` source-row and tile-transition attempts (rejected local experiments):

    - The retained phase diagnostic establishes the baseline source contract for ordinary
      and wrapped large objects. SWK reads ordinary source rows 56 clocks apart and UMC
      reads them 52 clocks apart; the first source read is 246 clocks late in the selector
      `$80` case, and the first tile transition is 460 versus 422 clocks. The tested ROM
      sequence is `base+$00-$07`, `base+$10-$17`, `base+$08-$0F`, `base+$18-$1F`, then the
      corresponding plane-1 sequence. These are bus measurements, not an inferred authentic
      algorithm.
    - A single-tail X check made interior source rows 52 clocks in both BIOSes while
      preserving addresses, but it changed tile-transition and complete-duration accounting.
      Plain four-byte timing padding produced 56-clock rows in the inverse direction or
      moved the fixed cost ahead of output. Unrolled eight-byte row bodies were rejected:
      they grew the image by 123 bytes, exceeded the 4 KiB limit, and moved calibrated later
      segments.
    - Direct pointer advancement using Y offsets (`+$10`, `+$08`, `+$18`) was attempted so
      that the next tile would continue from the current pointer. It accidentally bypassed
      tile-specific selector timing and, depending on the completion predicate, stopped
      after 33/49/74 source blocks instead of the required 65/90 reads. Absolute X thresholds
      such as `$20/$50` were unsuitable because plane 1 starts at X=`$30`; these candidates
      changed ROM-read counts and shortened services by hundreds or thousands of clocks.
    - Incrementing the selector S→S+2→S+1→S+3 and calling `point_object_tile` only at tile
      boundaries retained the intended addresses, but it also removed or duplicated part of
      the measured selector-bit delay. Results varied by selector group and source-low wrap:
      low selectors generally remained about 12 clocks slow, high selectors about four
      clocks slow, boundary selectors around `$7E/$FE` differed by eight, and wrapped shapes
      could differ independently. A candidate therefore cannot be accepted merely because
      ordinary selector `$80` matches.
    - Moving source fixed work into the post-writer `finish_object_state` tail could restore
      whole-call duration without moving source or LCD events. This approach still left
      2-12-clock selector/shift residuals and altered the combined compositor contract.
      Attempts to reclaim those cycles through `STX $1D` also overwrote the existing object
      scratch contract (`$1D=0`), while moving the index through `$18` required another
      transient-state decision. Neither scratch assumption is retained.
    - Several compact encodings moved the descending composite loop across a page or made a
      BVC/BNE branch out of range. The existing link-time assertion correctly rejected these
      candidates. Removing unrelated padding from `begin_large_source`, redraw spacer bytes,
      or the large-zero-shift path changed first-read, duration, segment-start, or
      selector-specific contracts and was not accepted as “free” space.
    - Rejected candidates are intentionally not retained in source or temporary artifacts.
      The safe baseline and its focused CTest suite were restored after every failed series.
      Future work should treat source-row cadence, tile-selector cost, wrapped source-low
      carry, complete selector/shift duration, final scratch and 4 KiB placement as one
      coupled contract; do not repeat an X-threshold, direct-Y, selector-increment or
      fixed-delay relocation experiment without testing all of those dimensions together.
    - A narrower cached-selector/address experiment separately advanced the address with
      `+$10`, `-$08`, `+$10`, tracked the four tiles and retained `point_object_tile` for the
      initial selector. It matched 52-clock interior rows and ROM address order, but a
      carry-safe four-tile completion/count and address/high-byte update exceeded the image
      by at least three bytes; the compact equivalent that fit stopped after 49/74 large
      reads instead of 65/90 because plane-1 completion differed from plane 0. Removing
      `begin_large_source`, small-entry, large-zero-shift or composite padding only moved
      the overflow and changed durations/first-write timing. The quantified remaining
      boundary is now explicit: the tile continuation must replace at least 21 CPU cycles
      without bypassing selector-bit or source-low carry work. No pointer-counter variant
      that satisfied all of those constraints was found in this series.

- `$F027` record-7 object-size boundary (controlled synthetic experiment):

    - Object-record copying advances X by eight before the size dispatch. The previous
      threshold therefore compared post-copy X with `$40`; record 7 ended at `$40` and took
      the 8-row small path, despite being in the 16-row record range 0-7. The replacement
      now uses `$48` as the post-copy threshold, preserving record 0-7 as large and record
      8-15 as small.
    - The focused record-7 case uses record 7, shift 3, selector 0 and stable synthetic
      sources. Current SWK now follows the independent large model, including four source
      tiles, 96 LCD writes, a 34,200-clock masked duration, 90-clock descending first/next
      composite spacing, final VRAM, registers/status and checked scratch. Record 8 remains
      on the existing 8-row/one-tile path. The prior firmware fails the new composite
      phase assertion with all four expected output ticks absent because it writes only the
      small 32-byte object region.
    - The purpose-written regression is part of the experimental prototype suite rather
      than a commercial-caller snapshot. The record-position fix does not establish
      callback, NMI, interrupt or authentic gameplay behavior for every record-7 caller.

- `$F027`-adjacent AY envelope-entry hypothesis (rejected local experiment):

    - SWK's resident reset cleared all 16 AY registers at master clock 206,468-206,768;
      register 13 reset the modeled envelope from its naturally running state. At cartridge
      entry UMC had performed no AY writes and had period 1,024, counter 652 and step 5;
      SWK had counter 992 and step 0, with hold/holding set by shape zero.
    - Replacing all AY clears with an equal-duration 159-CPU-cycle delay made the boot image
      write no AY registers and produced exact UMC entry envelope state while retaining
      30,239,372 master clocks. The prototype's deliberately dirtied pre-boot AY matrix then
      failed because the replacement no longer restored known-zero registers. This exposes
      the tradeoff: exact UMC startup-bus behavior versus the replacement's reset policy of
      establishing known silent hardware state after reset.
    - Continuous Brick Blaster comparison showed no runtime gain. The first differing stereo
      sample remained 106,420, frame 136, and hashes remained UMC `A5A77276` / SWK
      `4B9E4FDA` over 788,716 samples. Frame-level hashes changed no more than the existing
      F027 runtime divergence. The cartridge establishes envelope state through its own
      post-entry writes before the first audio difference; matching the pre-cartridge envelope
      state alone does not fix it.
    - The AY no-write reset was therefore rejected and reverted. The replacement retains
      its documented known-silent reset policy. Future boot-audio work should first identify
      which cartridge write sequence or runtime service phase produces the sample-106,420
      divergence, rather than retrying register-13 initialization solely to match entry state.
    - Provenance: local UMC black-box/SWK Brick Blaster boot and diagnostic-only AY/envelope
      captures. No commercial firmware or sample data was retained or copied.

- `$F027` IRQ-256 local shift-loop correction (rejected local experiments):

    - Fresh first-call tracing from the same UMC boot state isolates the edge without
      firmware disassembly: UMC accepts IRQ 256 at call clock 33,614 while at BIOS PC
      `$F8BF`; SWK accepts at 33,618 at compositor PC `$FC74`, inside the paired large-shift
      loop. IRQs 257/258 are then 66,388/99,160 versus 66,382/99,152 UMC. SWK and UMC
      complete the call at 121,284 clocks live / 120,052 masked.
    - The controlled non-wrapped and wrapped deadlines are different instruction sites.
      The 15,604 deadline is exact for both at the selector helper's `$FA23` RTS boundary;
      the 20,432 wrapped shape is exact at the same logical source transition but also
      depends on its source-wrap path. Moving fixed work out of `begin_large_source`
      therefore fixed the later live shift edge by four clocks but moved the controlled
      tile boundary by four/eight clocks and caused the 15,604 case to miss its polling
      instruction. That ordering change is not retained.
    - Replacing the large-shift entry `BIT $00` with two NOPs can make the live IRQ edge
      33,614 and preserve both controlled deadlines, but adds one CPU cycle per horizontal
      shift. A matching tail NOP then adds another; the combined call becomes 36 master
      clocks long. Replacing tail `BIT`/NOP work with `CLV` variants preserved byte/cycle
      totals but still regressed the wrapped deadline by 2-12 clocks and did not hold all
      live edges simultaneously.
    - Zero-page `LDA $1C`, CPX-based large/small dispatch, LDX/STX reordering and CLV-only
      substitutions were also rejected. They changed code/page alignment, shifted a synthetic
      IRQ boundary into the next instruction, changed P/selector phase, or shortened a
      combined duration despite nominal per-path accounting. The root defect is an
      instruction-position disagreement accumulated across the paired-row iterations, not
      the periodic IRQ timer or wrapper.
    - No firmware candidate is retained. Corrective work must preserve the selector-helper
      RTS boundaries, per-shift instruction phase, source-wrap cost, 4 KiB addresses,
      full durations and stacked P/N/Z/V state together. Padding or a selector/source-wrap
      conditional is not an acceptable isolated IRQ fix.

- `$F027` high-selector timing correction (local experiment; both authentic BIOS revisions as
  black boxes): the shared object-timed tile lookup was one CPU cycle fast when selector bit 7
  was set. A carry-preserving branch adds that cycle only on the affected path. The synthetic
  suite now checks exact timing and modeled pixels for all 255 callable small-object selectors,
  all 256 uniform selectors for each redraw size, 16 mixed large-redraw blocks, and 304 object
  size/selector/shift combinations including wrapped coordinates and selector boundaries. The
  remaining isolated nonzero-shift object residuals are +4 master clocks for large objects and
  -2 for small objects; zero-shift objects and the checked redraws are exact.

  In 142 masked Brick Blaster call replays per authentic BIOS, timing residuals improved from
  -30 through -22 to -6 through +2 clocks, and the sum of absolute residuals fell from 3,688
  to 352. In live UMC replays, captured-frame differences stayed at 8 and LCD-accumulation
  differences fell from 22 to 10; against Bit the corresponding counts changed from 10 to 9
  and 16 to 9. Final VRAM, compared non-stack state, IRQ counts and ordered LCD event values
  matched in all cases. With the Cube Up Start-and-A schedule, all 141 masked calls remained
  exact and the UMC live captured-frame difference count remained 18. These isolated calls do
  not cover arbitrary interrupt callbacks or NMI.

  In ordinary 1,000-frame three-BIOS comparisons, Brick Blaster no-input video/VRAM
  matching-frame counts stayed 114/111; controller-cycle counts changed from 723/723 to
  721/725. Five further no-input cartridges across 64-512 KiB and the 4-in-1 mapper kept their
  matching counts except Baseball, whose video count changed from 189 to 190. These are bounded
  comparisons, not a full compatibility sweep or evidence of a general gameplay improvement.
  The full build and four CTest tests passed.

- `$F027` nonzero-shift duration correction (local experiment; both authentic BIOS revisions
  as black boxes): the replacement's isolated nonzero-shift large objects were four master clocks
  slow and small objects two clocks fast. The nonzero-shift dispatch now spends one additional CPU
  cycle, and the large-only fixed delay spends three fewer. The zero-shift large delay is
  rebalanced without changing its duration, and unexecuted padding keeps the composite loop's
  branch crossing a page. An initial layout without that padding moved the loop onto one page
  and made the combined synthetic case 124 master clocks fast; it was not retained.

  The synthetic compositor suite now requires exact model duration for the combined case and all
  eight shifts of both object sizes. Its 304 object cases cover 19 selectors around bit and wrap
  boundaries, wrapped positions, five source low bytes and modeled pixels. Existing redraw and
  selector matrices also pass. In authentic-entry replay, all 142 no-input and 195 controller-cycle
  Brick Blaster calls per BIOS are exact with IRQs masked; their previous absolute residual sums
  were 352 and 266 master clocks respectively. The 141 Cube Up Start-and-A calls per BIOS remained
  exact. This does not prove the formula for unvisited inputs or interrupt contexts.

  With live IRQs on the same no-input Brick Blaster snapshots, UMC captured-frame differences
  remained 8 and LCD-accumulation differences fell from 10 to 7; against Bit the corresponding
  counts remained 9 and fell from 9 to 8. In the controller-cycle replays, UMC frame differences
  remained 17 and accumulation differences fell from 19 to 17; Bit counts remained 14 and 14.
  Final VRAM, compared non-stack state, and IRQ counts matched in these replays. The 141 Cube Up
  live replays retained 18 UMC and 19 Bit frame differences. Event phase and arbitrary callback
  mutations or NMI remain outside this duration result.

  Ordinary 1,000-frame three-BIOS comparisons left the six no-input cartridges' video/VRAM
  matching-frame counts unchanged, spanning 32-512 KiB and the 4-in-1 mapper. Brick Blaster's
  controller-cycle counts changed from 721/725 to 722/724. At the final no-input frame, those
  six cartridges' video and VRAM hashes and activity counts were unchanged; Brick Blaster's audio
  hash, PC, and RAM hash differed, while the other five retained those sampled values too. This
  is a six-cartridge sample. The build and all four CTest tests passed.

- `$F027` object event-order trial before the nonzero-shift correction above (local experiment;
  UMC as a black box): in the first Brick Blaster call, SWK fetched object graphics before reading
  the LCD background, while UMC read the background first and issued the large-object intermediate
  control write before fetching graphics. A temporary independent reordering aligned the observed
  ROM/LCD interleaving and reduced the first large-object control-write offset from +18,996 to +34
  clocks; sampled event offsets in the masked call ranged approximately -1,276 to +742 clocks
  instead of reaching +22,594. Its synthetic selector/shift pixel matrix passed. However, the
  142 masked-call absolute residual sum rose from 352 to 778, and bitmap-neutralized
  controller-cycle matching video/VRAM counts fell from 868/878 to 847/860. The no-input
  normalized count improved from 872/881 to 877/882, illustrating that ordering alone does not
  guarantee better displayed frames. The trial was not retained: further phase work needs to
  account for per-row timing and live callback behavior, not merely reorder the accesses.

- Local origin: all 62 user-supplied cartridges and both recognized BIOS revisions, read in place.
  The unattended baseline covers 1,000 post-entry frames; deterministic controller schedules add
  input-driven coverage. Local trace reports are not distributed.
- Method: the independently authored `gamatebioscalls` and `gamatebiosprobe` diagnostics observe
  executed boundary transitions, pair service calls, and summarize registers, status, timing, memory
  effects, and peripheral state. Controlled probes use authentic call contexts, named state
  perturbations, address-only ROM traces, or XOR changes to a private in-memory ROM copy. Diagnostic
  instrumentation is isolated from production builds; output contains derived metadata, not payloads.
- Result: all 124 unattended cartridge/BIOS runs completed. Across the corpus, calls targeted the
  same 18-slot table at `$F000-$F033`; every title used at least one slot, and direct-call event
  multisets and paired register signatures matched across BIOS revisions. The paired sweep completed
  326,334 calls, with 82 legitimately open at the observation boundary. Controller campaigns
  expanded observed call-site and ABI signatures without exposing a new slot; they did not exercise
  link-driven `$6023` NMI callbacks.
- Resolved and bounded contracts are documented in the
  [detailed runtime API reference](#detailed-runtime-api-evidence-and-contracts): `$F000`
  fixed bitmap writer; `$F003`, `$F006`, and `$F009` IRQ waits; `$F00C` two-plane VRAM zero-writer
  with an LCD-control input; `$F00F` plane-0 rectangle clear; `$F012` selector-driven eight-row tile
  writer; `$F015` two-plane rectangle copy; `$F018` tile-row blitter; `$F01B` plane-0 row-run
  stream service; `$F01E` two-plane tile-literal stream service; `$F021` plane-0
  row-literal stream service; `$F024` strided RAM initializer; `$F02A`
  rectangle fill; `$F02D` plane-1 fill; `$F030` pseudorandom service; and `$F033` packed-nibble formatter.
  `$F027` remains caller-dependent.
- Used for: the replacement-ABI contracts, the 1,000-frame sweep default, and the conclusion that
  replacement firmware needs resident service and interrupt code, not just an entry-state jump.
  The detailed reference owns per-service matrices, exact behavior, and probe-specific caveats.
- Link/NMI paths and some caller-specific timing details remain open.

### Runtime-ABI documentation decisions

- The runtime API document is the concise integration contract. It leads with callback rules and
  service summaries; this detailed reference owns formulas, evidence, implementation models,
  corpus counts, experiment provenance, confidence limits, and the rationale for interpreting an
  observation as a contract.
- Service names are deliberately effect-based. Labels such as “rectangle fill,” “row-run stream,”
  and “strided RAM initializer” describe controlled inputs and outputs; they are not recovered
  authentic symbols. Broader labels were withdrawn when later perturbations established a narrower
  operation, and unresolved services retain qualified names.
- The 1,000-post-entry-frame default was selected because the earlier 300-frame window missed
  `$F030` and `$F033`. It is a coverage policy, not an ABI timing requirement.
- Uninterrupted timing formulas exclude IRQ/NMI work because authentic services generally leave
  interrupts enabled. Aggregate calls that span callbacks can include cartridge RAM, VRAM, and
  peripheral effects; those effects are not attributed to the service without controlled replay.
- The two authentic revisions have the same observed public slot surface and controlled contracts,
  despite internal relocation and a 58-master-clock boot-entry phase difference. The replacement
  specification therefore describes their shared cartridge-facing ABI and documents a difference
  only where a probe observes one.

### Service-research consolidation

The per-service research history, validation scope, corrections, executable models, and remaining
limits are consolidated in [Detailed runtime API evidence and contracts](#detailed-runtime-api-evidence-and-contracts)
below. Keeping one record per service avoids repeating the same corpus results and synthetic-matrix
counts in both a chronology and a contract section.

## Frontend integration and SWK validation

- Embedded-core follow-up (2026-12-04): the libretro core now always uses the SWK image generated
  from `gamate_bios.s`; it no longer reads `gamate_bios_swk.bin` from the system directory. SWK
  priority selects the embedded image directly, while UMC/Bit retain their preferred-then-alternate
  external search and then use embedded SWK. Metadata no longer advertises external SWK firmware.
  The libretro test supplies a purpose-written external SWK image with a distinct RAM marker and
  verifies the embedded-selection notice is still emitted. It also checks embedded fallback after
  both authentic candidates are missing.

- Former replacement BIOS discovery policy (superseded by the embedded-core follow-up above): the
  independent firmware's public filename and optional build output are `gamate_bios_swk.bin`. The
  libretro adapter retains
  UMC priority by default, tries the other authentic BIOS before SWK, and permits explicit SWK
  priority with UMC then Bit fallback. Invalid values use UMC priority; reset retains the loaded
  BIOS and content reload applies preference changes. Each candidate must be exactly 4 KiB.
  Loading SWK produces an experimental-firmware notice, not an assertion of authenticity.
  Purpose-written `gamatecoretest` firmware validates modern/legacy option values, all selection
  orders, SWK-only fallback, missing/incorrect-size rejection, reset/reload and intro skipping;
  no commercial BIOS or cartridge bytes are used or copied. This is frontend discovery policy,
  not hardware evidence or validation of interactive Cube Up gameplay. Unsupported prototype
  service/NMI traps remain firmware halts rather than frontend error notifications.
- SWK interactive Cube Up check (local experiment, RetroArch plus emulator diagnostics): a user
  session under SWK reached the setup screen with plausible audio and video but could not start
  play. A temporary, uncommitted harness then logged only per-frame controller-read counts, poll
  PCs and end-of-frame PCs; it retained no ROM or BIOS bytes. Under UMC and SWK, the setup screen
  polled the controller at the same cadence, about every 21-22 frames. A 12-frame scripted Up
  press was missed only because SWK's poll fell one frame earlier, so it was not an input fault.
  Holding each button for 30 frames gave identical poll-site responses under both BIOSes except A.
  Under UMC, A starts play. Under SWK, A halts in the `$F036` unsupported-service trap within a few
  frames. `gamatebioscalls` under UMC shows that starting play calls `$F030`, `$F00C`, `$F018`,
  `$F01B`, `$F012`, `$F033`, `$F024` and `$F027`, then `$F02A`, `$F02D` and `$F003`. Seven of
  these slots are unimplemented in SWK. The earlier four 1,000-frame campaigns never entered
  gameplay, so their equal per-slot counts covered only the title and setup flow.
- SWK gameplay services (independently authored firmware; local emulator experiments):
  - **Implementation basis.** `$F003`, `$F018`, `$F01B`, `$F027`, `$F02D`, `$F030` and `$F033`
    were written from the executable contracts in `this log's detailed runtime API reference`. Those
    contracts derive from observed register, memory, VRAM and peripheral behavior. No authentic BIOS
    instruction sequence, table or graphic was read, translated or reproduced. MAME was not
    consulted for this step. `$F006`, `$F00F`, and `$F015` were added later from their independently
    derived contracts in the same document.
  - **Iteration-informed implementation process.** Synthetic tests and differential runs were used
    as feedback, not as a substitute for the written contracts. The implementation was never
    generated or repaired by reading or reconstructing authentic BIOS instructions:
    - `$F006` initially retained an unnecessary ready-path zero/load instruction sequence. Timing
      measurements showed 50 instead of 42 master clocks; removing that sequence yielded the
      complete threshold and exact ready-path contract.
    - `$F00F` began with a per-column/per-row LCD address setup that wrote outside the intended
      rectangle and gave an incorrect timing profile. The implementation was reduced to the
      measured row/31-column geometry and exact 15,930-clock result. Its final code uses neutral
      NOP padding for the single ready path only as an implementation convenience; the observable
      contract, not the padding, is the design authority, and a loop or equivalent output can
      replace it later if it produces identical peripheral and timing behavior.
    - `$F015` initially used `$02-$03` as copy-loop scratch. Synthetic mismatch checks showed that
      this aliases two caller source-pointer fields and corrupts plane-1 setup. The implementation
      moved its pointer scratch to `$01E-$01F`, preserved `$000-$003`, and retained entry X for
      the normal JSR return. Its first geometry pass also had to be corrected for source data
      advancement and plane switching; the synthetic suite now checks 1×8, 2×8, 3×8, 4×8 and
      page-crossing shapes. Timing remains deliberately provisional.
    - `$F021` was initially implemented as a single row/literal loop and an initial synthetic stream
      initially used `$FE` in the wrong grammar position. The test was corrected: `$FE` terminates
      only as a row offset or following an escape, while `$FE` as literal data is written. Synthetic
      RAM/ROM streams and the independent row-stream checker confirmed port, register, status, RAM
      and peripheral behavior. Exact timing remains deliberately separate from this initial
      implementation.
    - `$F018` tile-address handling was initially considered with PHP/CLD/ADC/PLP-style arithmetic.
      Emulator observations showed that preserving the stored P/B-bit convention requires a
      different implementation. The final `point_tile` routine uses independent high-byte increment
      logic and does not restore P through PLP, so I/D/V/B and unrelated entry flags are not
      accidentally rewritten.
    - `$F027` was likewise driven by synthetic reference models of the executable record and VRAM
      contract, then checked against the independent corpus. No sprite, background, glyph or
      cartridge image was copied into the firmware. `$F000` remains a deliberately blank
      independently authored placeholder.

    Temporary diagnostic copies and synthetic ROM inputs never exposed commercial BIOS or cartridge
    payloads in source files or retained reports. Reports retained derived counts, hashes, addresses
    and register state. Discarded implementation attempts were not promoted to research conclusions
    unless a measured behavior demonstrated them. These development iterations reduce the likelihood
    of accidental reconstruction: they explain why tests, observed boundaries and public contracts
    control the implementation, rather than authentic instruction text or an external emulator
    implementation.
  - **Synthetic tests.** New cases in `tests/gamatebiosprototypetest.c` compare each service against
    purpose-written reference models of the same contracts. The models use synthetic data only.
    Mutation checks showed the suite fails when the `$F027` mask or the `$F01B` row base is
    broken.
  - **Corpus comparisons.** The existing `gamatebiosf027`, `gamatebiosf018` and `gamatebiosf01b`
    checkers ran against SWK on locally supplied, read-only Cube Up gameplay. They matched every
    non-timing property:
    - `$F027`: 141 of 141 calls.
    - `$F018`: the corpus, plus 1,373 selftest, 1,280 open-bus and 131,072 flag cases.
    - `$F01B`: the corpus, plus 772 synthetic cases.

    Temporary, uncommitted copies of the `$F030` and `$F033` checkers, with timing and stack-slot
    checks removed, matched 138,688 and 526,848 calls respectively.
  - **Differential runs.** `gamatebioscalls`, `gamateboot` and a temporary per-frame hash harness
    compared UMC, Bit and SWK:
    - Over 1,000 frames with gameplay, all three made identical per-slot calls and had equal
      frame-1,000 video hashes.
    - Over 1,600 frames, all three showed the same 31 settled gameplay screens. SWK produced more
      transient redraw frames: 339 against 225.
    - Over 8,000 frames, SWK called only implemented slots.
  - **Input-phase sensitivity.** The 8,000-frame run diverged at frame 1,506. Delaying the UMC
    run's later scripted inputs by one frame reproduced SWK's divergent call frame. This identifies
    input-phase sensitivity to service timing rather than a data mismatch.
  - **`$F006` Bao Qing Tian validation.** After implementing `$F006` from the existing
    byte-domain contract, a 1,000-frame run of Bao Qing Tian completed 261 `$F006` calls under SWK,
    matching UMC and Bit's call counts. The synthetic suite tested all 256 entry-counter values,
    representative D/I/V/P variants, the exact 42-master-clock ready path, and the wait count
    (`5 - n` IRQs for `$00-$04`). UMC and Bit agreed on all 261 observed call contexts in the
    trace fields compared here. SWK did not enter an unsupported trap. Frame-1,000 VRAM hashes
    matched UMC and Bit; audio hashes differed, as they did in prior BIOS comparisons.
  - **`$F00F` fixed rectangle validation.** After implementing `$F00F` from the resolved
    775-byte plane-0 contract, the synthetic suite matched the 25-row by 31-column coverage,
    exact 15,930-master-clock timing, 775 VRAM writes, 829 LCD writes, final `$1FFE` pointer,
    plane-0 and row-increment state, scratch values, and status/register contract across
    representative LCD-control and P values.
    Baseball, a 1,000-frame title that uses only `$F00F` beyond the implemented slots, called
    `$F00F` once under UMC, Bit and SWK. UMC and Bit each took 15,930 master clocks; SWK matched
    timing and completed the call without a trap. Whole-run timing and RAM differences shifted
    the entry frame in SWK and produced a different frame-1,000 video hash; no physical or
    complete-gameplay result is claimed.
  - **Initial `$F015` implementation validation.** Synthetic 1×8, 2×8, 3×8, 4×8 and page-crossing
    two-plane copies match the resolved copy geometry, two source pointers, final byte, width/height
    return values, scratch roles and unrelated hardware model. Tennis, which contains a tail-JMP
    entry form for `$F015`, completed 73 `$F015` calls under each of UMC, Bit and SWK in a
    1,000-frame run, with frame-1,000 video identical across all three. Initial timing remains
    slower than the authentic baseline; exact page-cross and timing formulas are not claimed by
    this implementation.
  - **Initial `$F021` implementation validation.** A synthetic RAM stream and ROM stream exercised
    two row commands, multiple literal bytes, `$FF` escape handling, and `$FE` termination. The
    independent `gamatebiosrowstream` model matched VRAM/LCD port, returned-register, status, RAM,
    and unrelated-peripheral behavior; only the deliberately unpadded timing differed. Volcano
    Panic completed 25 `$F021` calls under UMC, Bit and SWK in a 1,000-frame run. All three call
    counts matched, while the SWK frame-1,000 video diverged; this run does not establish
    frame-identical gameplay or exact `$F021` timing.
  - **Initial NMI and `$6023` implementation validation.** The independent firmware now installs an
    NMI vector wrapper that reads `$4800` and stores the completed byte at RAM `$00A`, dispatches
    `$6023` through `$000C`, restores A, and uses RTI to restore P/PC/S. Synthetic callback tests
    used two received bytes (`$A5` and `$3C`) with callback enable on and off. With dispatch enabled,
    a purpose-written `$6023` code sequence incremented RAM `$08`; disabled dispatch left it unchanged.
    Entry A/X/Y/P/PC/S and the received byte were checked. The test now covers direct callbacks,
    absolute-JMP `$6023` stubs, callback clobber of X/Y/A, all 64 C/Z/I/D/V/N status combinations,
    and all 256 stack pointers. Partial receive-byte state survives save/load and completion of the
    byte requests NMI. Measured synthetic elapsed clocks are 66 (disabled), 110 (direct callback),
    and 116 (absolute-JMP stub) master clocks. These values are implementation-observation timings,
    not physical hardware timing. The test used direct NMI injection and purpose-written cartridge
    bytes, not live UART traffic or commercial images. Live Netpacket timing, callback reentrancy,
    nested IRQ/NMI, and physical byte-edge timing remain open.
  - **Reset and state-load lifecycle validation.** Save/load now requires an exact
    `gamateStateSize` buffer; undersized and oversized buffers are rejected. A corrupt or
    wrong-size load leaves machine state unchanged. The core test verifies transmit progress,
    MSB-first partial receive bytes, pending receive-complete NMI, pending IRQ/NMI serialization,
    and reset clearing of transmit/receive state. The libretro frontend test also rejects exact
    and short/long state sizes and clears transient link/presentation state only after successful
    machine-state load. The SWK prototype pauses inside a purpose-written direct `$6023` callback,
    saves state, mutates registers/RAM, restores state, and completes the callback; this verifies
    in-flight emulator callback resume. It does not establish live Netpacket queue timing,
    arbitrary nested callback mutation, or physical UART edge timing.
  - **`$F024` timing padding validation.** The documented strided-record initializer takes 824
    master clocks in D-clear synthetic calls. The independent firmware measured 780 before a focused
    NOP block was added; 11 6502 `NOP` instructions add 44 master clocks under this emulator and
    close the controlled timing gap. The synthetic test now asserts 824 clocks, 32 `$FF` writes,
    and the documented register/status effect. D-set arithmetic and interrupt-spanning timing remain
    outside this result.
  - **`$F033` timing padding validation.** The independent formatter measured 210/410/270/358
    clocks for focused ordinary, zero, Y=`$FF`, and blank cases. Two NOP instructions in the
    Y=`$FF` suffix path and three NOP instructions in ordinary Y formatting add 8 and 12 master
    clocks respectively. The full 526,848-call matrix then matched the documented formula for
    every input, including first-nibble branches and Y=`$FF`. Interrupt-spanning and callback
    interference remain outside the matrix.
  - **`$F012` replacement row-loop optimization.** The resolved contract always copies exactly
    eight glyph rows per tile. Replacing the decrement/branch row loop with eight explicit indexed
    reads and LCD writes removes 86 master clocks per tile while retaining the existing selector,
    flag, stack-depth, page-crossing and output behavior. The purpose-written 256-selector matrix
    now compares every one-tile duration with the authentic formula under both tested entry-V
    states: SWK remains 102-188 clocks high, down from a worst residual of 274. This is a bounded
    implementation improvement, not an accuracy claim for the remaining selector-class overhead.
    Moving the compositor into its own
    page-aligned linker segment prevents future earlier-service size changes from silently changing
    its branch timing; after alignment its controlled redraw paths and empty baseline remain exact,
    while large/small object paths are two/eight clocks high. These decisions use only the existing
    behavioral formulas and synthetic data; no authentic implementation code or payload was
    consulted or copied.
  - **`$F012` selector and stack follow-up.** The selector is now transferred to X before its
    descriptor-index push instead of being recovered through TSX and a stack-page load. After the
    glyph copy, `$018` temporarily retains the return X value while the stack-balanced width check
    runs; the documented final width write still replaces it before return, including low-stack
    wrap cases. A single range tree now derives C and V instead of two overlapping comparison
    chains, retaining entry V for selectors `$00-$20` and the three measured carry ranges. The
    exhaustive selector/entry-V matrix continues to match output registers, flags, stack balance,
    LCD writes and glyph bytes. Its one-tile timing residual is now 68-130 master clocks, reduced
    from 102-188 at the start of this follow-up and 188-274 before the row-loop optimization.
    Evidence and clean-room limits are the same synthetic behavioral comparisons documented above;
    no firmware implementation text was consulted.
  - **`$F015` replacement timing decomposition.** Six purpose-written synthetic shapes compared
    the independently authored firmware with the resolved authentic formula: 1x8, 1x1, 2x8,
    3x8, 4x8, and a 3x8 case whose second-plane source begins at `$60FE`. With no source-pointer
    carry, SWK follows `390 + columns * (248 + 76 * rows)` master clocks, compared with the
    authentic `234 + columns * (132 + 76 * rows)`. Replacing the destination's load/add/store with
    the equivalent eight-bit `INC`, and reusing the completed row index for source-pointer addition,
    reduces 24 master clocks per column. Testing the completed row index directly for the 256-row
    case removes four more per column without changing that wrap path. Combining the second-plane
    pointer stores and removing a redundant post-copy rewrite of `$000-$001` removes another 36
    fixed clocks while leaving the documented final pointers unchanged. Finally, deriving returned
    Y from the final second-plane source-low delta replaces a repeated-add multiplication and saves
    `20 * columns - 8` clocks. The resulting SWK formula is
    `362 + columns * (200 + 76 * rows)`. The identical 76-clock byte-row coefficient now isolates
    the remaining mismatch to 128 clocks of fixed setup and 68 clocks per column. In the `$60FE`
    case, the authentic indexed-read crossings account for 12 clocks while SWK adds another eight
    when its explicit source-pointer update carries. Implementation impact: retain the row-copy
    loop, but replace the stack/setup and per-column pointer/address bookkeeping; do not compensate
    with global padding. This comparison uses synthetic data.
  - **`$F015` pointer-update follow-up.** On every ordinary nonzero-height column, Y already holds
    the row count when it is tested against zero and remains in A across the taken branch. Removing
    the immediately repeated `TYA` preserves the 256-row path, source-pointer arithmetic, carry
    behavior, scratch state, ordered reads and output while saving four master clocks per plane and
    column. The entry status now remains on the stack during both passes, allowing `$01A` to serve
    as the destructive column counter while `$01C` remains intact. This removes both width
    push/restore round trips. Reordering the saved status and X entries lets the return restore X
    before normalizing status, eliminating the temporary `$01A` status write and reload. Deriving
    the destination column while the entry X value is still in A also removes a later `TXA`. The
    seven-shape synthetic matrix now asserts
    `322 + columns * (184 + 76 * rows) + 2 * crossing_reads + 8 * pointer_carries` for the tested
    nonzero heights, reducing the no-carry mismatch to 88 fixed clocks plus 52 per column. The
    ordinary pointer branch was inverted and its 256-row case moved out of line, saving four master
    clocks per two-plane column without changing the carry surcharge. The exact 76-clock byte-row
    term is retained. A new zero-height case verifies the derived 256-row behavior and its
    `322 + columns * (176 + 76 * 256)` timing term. The explicit pointer-carry surcharge remains
    unresolved. These are independently authored dataflow optimizations based on the existing
    behavioral model; no authentic implementation code was consulted.
    - **`$F015` 256-row wrap-path correction.** Isolated synthetic calls under UMC and Bit
      show that an encoded row count of zero performs exactly 256 rows without an additional
      source-index-wrap surcharge. SWK now dispatches this shape to a page-indexed copy path in
      the otherwise-unused gap before the page-aligned compositor. It preserves the continuous
      two-plane source sequence, destination order and final second-source pointer while matching
      the ordinary 76-master-clock row coefficient. Controlled 1x256 through 4x256 cases matched
      both BIOS revisions exactly, including the plane-1 low-byte source crossing case in the
      prototype matrix. The zero-row call is now asserted at 19,822, 39,410, 58,998 and 78,586
      master clocks for one through four columns, and synthetic output, Y, C/N/Z, V/I/D, final
      source pointer and VRAM/LCD counts match; the 256-row path additionally reproduces the
      C/N/Z return shape. Nonzero-row dimensions that reach a wrap through multiple short rows
      remain separate.
  - **Remaining-service timing ranking.** A local replacement-firmware run measured the existing
    purpose-written `$F018` mixed stream at 3,848 master clocks against 4,172 from the independently
    derived authentic timing formula, and its transparent-only stream at 958 against 876. These
    roughly 8-9% residuals are smaller than `$F015`'s tested 1x1 residual, so `$F015` remains the
    least accurate measured service after the preceding change. This ranking uses synthetic
    emulator observations, not physical timing, and does not claim that the two `$F018` shapes bound
    every stream. No authentic implementation code or payload bytes were consulted or retained.
  - **Replacement wait-service consolidation.** The independently authored `$F003`, `$F006`, and
    `$F009` loops were checked through one synthetic matrix covering all 256 entry values, multiple
    preserved-status combinations, and thresholds 8, 5, and 24. Removing redundant `SEC`
    instructions from `$F003/$F009` reduced their ready paths from 46 to the measured 42 master
    clocks; the successful `CMP` already supplies carry, while `LDA #$00` supplies the returned Z/N
    state. Every service waited for exactly `threshold - n` IRQs below threshold, zeroed `$00B`,
    preserved Y/S, and made no direct LCD or VRAM writes. A purpose-written one-IRQ callback for
    each slot confirmed that callback-modified X remains observable while A and Y follow the wrapper
    and service contracts. Callback execution time and IRQ phase are deliberately not attributed to
    the wait loop. This validation used only synthetic cartridge code and the previously documented
    execution contracts; no commercial implementation code or payload was consulted or copied.
  - **Rectangle-fill timing correction.** `$F02A/$F02D` were probed with a removed final
    `LDA $1A`; clean 2×3, 256×1, 1×256 and 1×1 shapes were four master clocks high in both
    routines. Removing the load moved 1×1 from 202/196 to 200/194 and the shortest neutral 6502
    instruction could not supply the required two-master-clock correction in isolation, so the
    removal was retained only after the 1×1 and 1×256 real-call probe. A direct synthetic rerun
    then resolved the 256-wrap values. The plane-0 entry now forces absolute addressing for its
    initial `$01A` scratch write, adding the single CPU cycle required without changing observable
    state. `$F02A` measures 202 for 1×1, 350 for 2×3, 19,582 for 256×1, and 4,792 for 1×256;
    `$F02D` measured 19,574 and 4,784. Plane 0 follows `126 + 58*c + 18*c*r`; plane 1 follows
    the same expanded form with an additive 118 in 256-wrap shapes. These are retained as exact
    SWK synthetic shape assertions. Ordinary plane-1 timing uses base 120 in the authentic contract
    but remains two master clocks short in SWK; broad interrupt timing remains open. `$F030` branch NOP padding raised
    a zero-state synthetic mismatch to 220 clocks, so it was reverted. Later NOP/branch attempts
    measured 190 and 238 for the zero state while the documented target remained 188, so they were
    also reverted. `$F033` ordinary/Y=`$FF`
    padding blocks produced branch-dependent mismatches and were reverted. `$F027` shape/delta
    instrumentation found 139 of 141 scheduled Cube Up calls with 4 background and 4 sprite records
    at a 30,588-clock shortfall, plus 0/3 and 0/8 classes with 62,544 and 53,684 shortfalls. No
    global or shape-only NOP constant can be inferred from that corpus distribution. Temporary
    diagnostics and all speculative code changes were removed; these attempts are recorded as
    negative evidence, not implementation facts.
  - **`$F027` replacement timing correction.** A later contract-driven rewrite supersedes the
    provisional timing result above. Direct gate checks make each disabled redraw record use the
    measured 44-clock stride; the object pass advances X directly instead of rewinding and
    re-advancing each copied record. Tile pointers are resolved once per eight source rows, LCD
    columns and rows are carried across their natural loops, and the small-object shift kernel uses
    eight explicit absolute-RMW rows. These changes retain the documented ordered graphics and LCD
    accesses while removing repeated address arithmetic. Size-specific neutral delay loops close
    the remaining fixed redraw and large-object differences; they are consequences of the measured
    operation formula, not reconstructed firmware code. The synthetic suite now asserts exact
    clocks for the 6,326-clock empty table, isolated large and small redraws, isolated large and
    small current objects, selector/page penalties, horizontal-shift costs, and a combined
    four-operation case. Output, access-count, scratch, and return-state assertions continue to
    pass. The inputs and graphics are purpose-written synthetic data. No authentic BIOS instruction,
    table, graphic, or cartridge payload was consulted or copied.
  - **Interactive follow-up.** A RetroArch session loaded the rebuilt core with explicit SWK
    priority and ran the standalone Cube Up cartridge for 12 minutes 36 seconds. Gameplay began
    successfully, and the user-observed gameplay, score digits and piece behavior appeared correct
    with no reported freeze or halt. This is a qualitative, emulator-only session; it was not a
    complete playthrough and no intermediate frames or state were retained.
  - **Limitations.** `$F027` now matches the controlled uninterrupted binary-mode timing formula,
    but the earlier Cube Up corpus timing comparison has not yet been rerun against this rewrite.
    Stack contents, decimal-mode entry, interrupt-visible event timing, and side-effectful graphics
    sources are not fully modeled.

## Detailed runtime API evidence and contracts

### Supporting evidence and validation

This section summarizes the tracing and coverage behind the
[detailed service contracts](#detailed-service-contracts).

### Execution-aware tracer

`gamatebioscalls` runs an authentic BIOS and cartridge to `$6020`, then records control-flow
transitions across the cartridge/BIOS boundary. Unlike a raw byte scan, it observes executed
instructions and classifies:

- Hardware IRQ and NMI vector entry.
- Direct `JSR`, absolute `JMP`, and indirect `JMP` into BIOS space.
- `BRK` vectoring.
- Cartridge callback returns into the BIOS wrapper.
- BIOS calls to `$6023` or `$6026`.
- BIOS `RTI`, `RTS`, or jumps back into cartridge space.

Mapper bank and first-bank selection are captured with each event, so source addresses in the upper
cartridge window remain attributable. The tracer reads opcodes directly from the already loaded ROM
or BIOS image without adding emulated bus accesses. Its TSV output contains addresses, event type,
bank, counts, and first-observed frame, but no ROM or BIOS bytes beyond the single executed opcode
needed to classify a transition.

`tools/gamate-bios-call-sweep.sh` runs the tracer over both BIOS revisions and every cartridge in a
local collection. Its default observation window is 1,000 post-entry frames. Optional input pulses
can be supplied through `GAMATEBIOSCALLS_PRESS` using the same `frame:mask:duration` form as the boot
diagnostic.

### Call-surface baseline

The baseline now covers all 62 catalogued cartridges under both BIOS revisions for 1,000 post-entry
frames. The final four titles were added as an eight-case extension to the established matrix:

- 124/124 combinations completed without tracer overflow or execution failure.
- Every cartridge made at least one direct call into the BIOS.
- Every direct entry targeted one of 18 slots from `$F000` through `$F033`, spaced exactly three
  bytes apart.
- The complete direct-event multiset was identical across BIOS revisions: cartridge, source address,
  mapper bank, target slot, transition type, call count, and first-observed frame all matched.
- Per BIOS, the run observed 163,208 direct cartridge-to-BIOS calls from 1,109 distinct
  source/bank/target event rows.
- Direct entries were `JSR` except for tail jumps from Nightmare of Santa Claus to `$F027` and from
  Tennis to `$F015`. No indirect jump, `BRK`, fall-through, or target outside the service table was
  observed.
- All 62 titles received periodic cartridge IRQ callbacks at `$6026` during the window.
- No `$6023` NMI callback occurred because the unattended sweep supplied no link traffic.

The identical call surface demonstrates a stable BIOS ABI. The two firmware revisions may implement
or relocate helpers differently behind the table, but commercial cartridges use the same public
entry slots and produce the same observed call schedule.

### Observed slot use

Counts below are for one BIOS revision; the other revision produced an identical table. “Titles” is
the number of distinct cartridges reaching the slot, and “calls” is the aggregate over the 1,000
frame window.

| Service slot | Titles | Calls | First frame | Observed entry form |
| --- | ---: | ---: | ---: | --- |
| `$F000` | 8 | 8 | 6 | `JSR` |
| `$F003` | 30 | 3,725 | 2 | `JSR` |
| `$F006` | 26 | 3,233 | 5 | `JSR` |
| `$F009` | 41 | 2,052 | 3 | `JSR` |
| `$F00C` | 61 | 129 | 1 | `JSR` |
| `$F00F` | 39 | 103 | 1 | `JSR` |
| `$F012` | 39 | 19,518 | 5 | `JSR` |
| `$F015` | 42 | 20,912 | 5 | `JSR`, tail `JMP` |
| `$F018` | 15 | 24 | 5 | `JSR` |
| `$F01B` | 13 | 18 | 5 | `JSR` |
| `$F01E` | 19 | 110 | 5 | `JSR` |
| `$F021` | 14 | 46 | 5 | `JSR` |
| `$F024` | 39 | 65 | 1 | `JSR` |
| `$F027` | 25 | 3,598 | 5 | `JSR`, tail `JMP` |
| `$F02A` | 22 | 4,779 | 1 | `JSR` |
| `$F02D` | 22 | 104,545 | 3 | `JSR` |
| `$F030` | 8 | 181 | 408 | `JSR` |
| `$F033` | 1 | 162 | 408 | `JSR` |

The former 300-frame sweep window would have missed `$F030` and `$F033`. `$F033` was observed only
in Tornado during this baseline; `$F030` appeared in eight titles. This directly motivated changing
the standard compatibility and BIOS-call sweep defaults to 1,000 frames.

Subsequent RAM tracing identifies `$F030` as the BIOS pseudorandom service. It preserves X and Y,
repairs a zero input state before advancing a 16-bit feedback state at `$0012-$0013`, and returns
the new `$0012` low byte in A. A nonzero input can itself produce zero. `$0014` is scratch feedback
overwritten by each call. This name is based on measured state transitions and cartridge use, not
on another emulator's label.

The table alone does not establish semantics for the other slots. Names such as drawing, delay,
formatting, or input must not be assigned until register, RAM, and hardware effects are measured
independently.

### Replacement-firmware implications

The minimum viable replacement BIOS is substantially larger than reset, protection, and interrupt
dispatch. Every observed cartridge depends on the `$F000-$F033` table, and most use multiple slots.
A BIOS-free implementation must therefore provide:

1. All 18 observed service entry points at their stable addresses, or a demonstrably equivalent
   high-level interception boundary.
2. Calling conventions, register/flag preservation, RAM effects, and hardware side effects for each
   used service.
3. Tail-call behavior for `$F015` and `$F027`, not only ordinary subroutine returns.
4. Periodic IRQ dispatch to `$6026` and link NMI dispatch to `$6023`.
5. Correct interaction between BIOS helpers and interrupts that occur while a helper is running.

The corpus-wide use of the table favors a small resident clean-room firmware over setting PC directly
to `$6020`. A direct jump without the table would fail immediately in all 62 titles observed here.

### Interrupt callback validation

The earlier claim in the boot analysis that both BIOS wrappers restore the entire interrupted CPU
context was incorrect. A purpose-written callback replaced A, X, and Y at a synthetic cartridge
instruction boundary, then returned normally. Under both BIOS revisions, the IRQ path restored
interrupted A and Y but retained the callback's X; the NMI path restored A but retained its X and Y.
P, PC, and S were restored in these probes. When `$00C` disabled the callback, A, X, Y, P, PC, and S
were preserved by both paths. The controlled matrix covered all 256 stack pointers, both callback
enable states, and all N/V/D/I/Z/C combinations for NMI or those with I clear for IRQ, in all 32
first-call cartridge/BIOS contexts (38,912 cases). These observations used a private in-memory
cartridge copy, and NMI was injected directly rather than delivered by UART. Callbacks that modify
the interrupted stack, generate nested interrupts, or depend on other machine state are not covered
by this result.

### Detailed service contracts

The following sections define the current executable contracts. The two method summaries explain
how calls were paired and classified; each service section then owns its exact formulas, edge cases,
and unresolved behavior.

### Call/return pairing method

Pair each direct cartridge-to-service-table entry with its matching BIOS-to-cartridge return while
allowing IRQ/NMI callbacks to cross the boundary in between. For every completed call, retain only
derived behavioral metadata:

- entry and exit CPU registers, flags, and stack pointer;
- expected return boundary and whether execution returned there;
- elapsed master clocks and entry/return frames;
- changed-byte counts and address extents for RAM and VRAM, without retaining byte contents;
- changed AY-register mask and AY, LCD, VRAM, mapper, UART, IRQ, and NMI counter deltas.
- entry and exit VRAM address, scroll, LCD mode flags, AY address, and mapper-bank state.

The detailed completed-call report remains local and separate from the compact boundary-event report.
This is now implemented as the optional final output argument to `gamatebioscalls` and
`tools/gamate-bios-call-sweep.sh`. Calls still executing when the observation window ends are reported
as open rather than incorrectly paired. Direct tail jumps obtain their expected return from the
existing cartridge stack frame.

The full paired sweep completed all 124 cartridge/BIOS cases under a stricter validator that
fails a run on any unmatched BIOS return or pairing-stack overflow:

- 326,334 service calls completed within the observation windows: 163,167 per BIOS revision.
- Another 41 calls per BIOS began before the final frame boundary and remained legitimately open.
- Every slot's completed-call count matched exactly between BIOS revisions.
- For a given cartridge, source, slot, mapper state, and input/output register tuple, the complete
  signature multiset was identical between BIOS revisions.
- Phase-sensitive frames, elapsed clocks, interrupt inclusion, and resulting memory/peripheral
  summaries sometimes differed, as expected from the known 58-master-clock cartridge-entry offset.

The balanced register signatures strengthen the conclusion that both BIOS revisions expose the same
calling convention. They do not yet identify the meaning of any slot.

| Slot | Completed calls | Clock range | Calls changing VRAM | Calls changing AY registers | Calls spanning IRQ/NMI |
| --- | ---: | ---: | ---: | ---: | ---: |
| `$F02D` | 209,088 | 196–114,978 | 42,694 | 60 | 1,584 |
| `$F015` | 41,824 | 594–23,158 | 34,596 | 62 | 3,034 |
| `$F012` | 39,034 | 494–10,692 | 7,276 | 36 | 2,516 |
| `$F02A` | 9,558 | 202–114,436 | 8,956 | 8 | 396 |
| `$F003` | 7,424 | 42–268,662 | 0 | 1,842 | 7,362 |
| `$F027` | 7,192 | 6,326–309,980 | 3,064 | 472 | 4,826 |
| `$F006` | 6,454 | 42–168,820 | 0 | 1,352 | 6,262 |

These are observational categories, not semantic labels. In particular, a call that spans an IRQ can
include callback memory or peripheral effects in its summary. The interrupt counters make those cases
separable during clustering. `tools/gamate-bios-call-summary.py` reproduces the per-slot aggregate
table from a local completed-call report.

### Signature-clustering method

Group completed calls by service slot, input/output register tuple, memory-change shape, hardware
effects, and timing range. Begin with `$F02D`, `$F015`, and `$F012`, which together dominate the
observed call volume, then cover `$F02A`, `$F003`, `$F006`, and `$F027`. Treat clusters as candidate
calling conventions, not semantic names, until targeted perturbations confirm them.

This stage is now in progress. The completed-call report and summary tool retain hardware-state
transitions in addition to write counters, allowing a helper that changes LCD configuration to be
distinguished from one whose writes merely occur while the prior configuration remains active.
Selected-slot summaries also report register preservation, status-bit behavior, timing grouped by
input A, and the most frequent hardware-state transitions.

### Pseudorandom state transition: `$F030`

For an uninterrupted call, interpret RAM `$012` as the low byte and `$013` as the high byte of
an unsigned 16-bit state. Let `s` be that input, except replace zero with `$FFFF` before applying
the following transition. Bits are numbered from zero:

```
feedback = bit(s, 4) XOR bit(s, 10)
next = ((s << 1) | feedback) & $FFFF
RAM[$012] = next & $FF
RAM[$013] = next >> 8
RAM[$014] = bit(s, 10) << 7
```

The zero repair applies to the **input**, not the output. For example, `$8000` becomes `$0000`;
the next call repairs that input and returns `$FFFE`. Thus the previously stated invariant that
the service maintains a nonzero state was incorrect.

| Property | Uninterrupted contract |
| --- | --- |
| Inputs | RAM `$012-$013`; entry A, X, Y, carry, and the previous `$014` do not affect the transition. |
| Return | A is the new `$012`; X, Y, and S are preserved. |
| Status | C is bit 15 of `s` after zero repair; N and Z describe returned A; I, D, and V are preserved. Incoming N, Z, and C do not affect the result. |
| Scratch | `$014` is overwritten with `$00` or `$80` as above and read during the call. No other non-stack RAM is written; only `$012-$013` are read before being written. |
| Stack | For a normal JSR returning with S, the tested calls write stack locations `S-2` and `S-3` modulo 256 and read the stacked return address. The read-before-write map also includes `S-4`; stack contents are not a stable public interface and must not be copied as firmware data. |
| Timing | 174 master clocks (87 CPU cycles) for nonzero input; 188 clocks when the input is zero. |
| Hardware effects | No VRAM, LCD, AY-register, mapper, UART, scroll, or hardware-address-state changes. Time-dependent hardware continues to advance. |

`gamatebiosf030` checks this equation for every one of the 65,536 input states, using two distinct
register/status/scratch profiles, at the first `$F030` caller context of each of the 27 cartridge
images observed in the four existing 1,000-frame campaigns, under both BIOSes. These are 26 distinct
titles, including both Bomb Blaster dumps. In each context it also tests every A, X, Y, and prior
`$014` byte and all 64 combinations of N, V, D, I, Z, and C for seven selected states. All
7,489,152 calls matched (138,688 per context). Stack access and wrapping
were checked separately at every S for those seven states in one synthetic return context per BIOS:
1,792 calls per revision. The diagnostic uses an independently constructed return address after
locating each authentic context; it does not preserve or publish firmware or cartridge payload.

The selected campaigns were no input for Dino Ball, Dino Bibo, Fortune 'n Luck, Hot Hero, Magic
Jigsaw, Tornado, Witty Apee, and World Cup Soccer; long Start for Baseball, both Bomb Blaster
dumps, Cosmic Fighter, Devil Castle, Enchanted Bricks, Flipuzzle, Further Adventures of Hannibal
The Cat, Insect War, Mighty Tank, Pipemania, Riddle of the Ancient Tomb, Snowman Legend, and
Vindicators; menu actions for Brick Blaster, Nightmare of Santa Claus, and Tennis; and controller
cycle for Fist of Thunder and QuizFighter. Each schedule's occurrence was selected from its existing
1,000-frame campaign. The schedules use `frame:mask:duration` pulses:

- Long Start: `90:0x40:60,400:0x40:60,750:0x40:60`.
- Menu actions: `90:0x80:20,130:0x40:60,260:0x10:12,310:0x20:12,500:0x40:30,580:0x10:12,630:0x20:12`.
- Controller cycle: use the [standard schedule](BIOS_REPLACEMENT_ANALYSIS.md#umc-versus-swk-current-62-cartridge-input-comparison).

Build the diagnostic with `cmake --build build --target gamatebiosf030`; invoke it as
`build/gamatebiosf030 BIOS_FILE CARTRIDGE_FILE full` for the exhaustive matrix. `sample` selects a
smaller state set, `stack` checks stack wrapping, and `irq` and `nmi` run synthetic-callback cases.
`interleave-irq` and `interleave-nmi` compare a controlled single-write interrupt matrix with the
event model below; `interleave-all-irq` and `interleave-all-nmi` extend the matrix to every byte
value. `interleave-flags-irq` and `interleave-flags-nmi` test the D/V-set profiles described below.
`nested-irq` and `nested-nmi` test a callback that calls `$F030` once before returning.
An optional decimal occurrence argument selects an authentic call before testing; input schedules
use `GAMATEBIOSCALLS_PRESS` as in the other BIOS diagnostics. These modes require local,
user-supplied BIOS and cartridge files and are not part of the production core.

Exhaustive enumeration of the resulting mathematical transition graph gives seven cycles of
lengths 7, 85, 85, 85, 595, 595, and 595, with a maximum transient of 10 calls. The observed boot
seed `$358A` lies on a 595-call cycle. This is a property of the specified transition, not a
physical-hardware measurement or a claim that every possible title uses each state.

#### Interrupt interaction

The operation is not atomic. With input `$1234`, a deliberately injected IRQ after the low byte
was updated allowed a purpose-written cartridge callback to observe the intermediate state
`$1269`; the uninterrupted and eventual result was `$2469`. In a second experiment, an IRQ after
the service wrote `$014` let a synthetic callback set `$014=$80` before it was read; the result
changed from `$2469` to `$2468`. In a third, the callback set `$012=$80` after the service's final
read: A returned `$69` while the final RAM state was `$2480`. In a fourth, a callback reentered
`$F030` after the outer call wrote scratch for input `$0400`. The final state was `$1003`, rather
than `$1002` from two uninterrupted sequential calls.

Each scenario was reproduced at all 27 cartridge first-call contexts under both BIOSes, using either
an injected IRQ or an injected NMI (432 interrupted calls). The callback was installed only in a
private in-memory cartridge copy after the authentic call was reached. It is not commercial
cartridge data; the NMI tests inject the interrupt directly and do not simulate UART link traffic.

Separate address watches on seven synthetic state inputs under both BIOSes observed the low-byte
update before the high-byte update, with `$014` written and then read before those updates. The
zero-input path first writes `$FF` to both state bytes. An additional exploratory matrix injected
one IRQ at each modeled instruction boundary for inputs `$0000`, `$1234`, and `$8000`, with a
callback setting one of `$012-$014` to `$80`: 288 calls per BIOS in one context. Derived output
signatures matched between revisions but varied with injection point, including cases where A and
the final low byte differed. These observations identify real intermediate state and preclude an
atomic read/modify/write substitute when callbacks can access these bytes. They do not define
every possible IRQ/NMI injection point, callback mutation, nesting case, or instruction-level
timing. A replacement must preserve the necessary interrupt-visible ordering; full equivalence for
arbitrary asynchronous callbacks remains unverified.

The following event model was derived independently from those watches and controlled callback
writes. Times are emulator instruction-start offsets in master clocks, excluding interrupt work;
they are **not** physical bus-cycle measurements. The zero-repair path uses the offsets in the
second column.

| Nonzero path | Zero-repair path | Observed event or modeled effect |
| ---: | ---: | --- |
| 26, 32 | 26, 32 | Sample `$012`, then `$013`; if both samples are zero, take the repair path. |
| — | 46, 52 | Write `$FF` to `$012`, then `$013`. |
| 44, 74 | 58, 88 | Sample `$013`; write its bit 2 as bit 7 of `$014`. |
| 80, 102 | 94, 116 | Sample `$012` and then `$014`; XOR their bits 4 and 7 for feedback. |
| 112, 122 | 126, 136 | Shift the then-current `$012` left with feedback; shift the then-current `$013` left with the former low byte's bit 7. |
| 156 | 170 | Load A from the then-current `$012`; N/Z describe A and C is the former high byte's bit 7. |
| 174 | 188 | Return, absent interrupt work. |

The model describes the tested intervention class: one IRQ or NMI callback writes one of
`$012-$014` once and otherwise returns normally, with the write applied at the interrupted
instruction boundary. It was checked with eight synthetic input states, five callback byte values,
each target byte, and every modeled instruction boundary in each of the 27 cartridge contexts
under both BIOSes, using IRQ and NMI separately. Each combination was run with D/V clear and set;
the D/V-set NMI profile also entered with I set. All 813,240 interrupted calls matched. A second
matrix used the same eight states, three targets, boundaries, contexts, BIOSes, and IRQ/NMI, but
exercised all 256 callback byte values with entry P=`$20`. All 20,818,944 cases matched. Neither
matrix proves behavior for arbitrary callback programs, nested asynchronous interrupts, or bus-cycle
timing. In particular, callbacks that inspect or alter the interrupted stack and CPU context,
generate other interrupts, or affect other RAM or hardware have not been exhaustively modeled.

A separate reentrancy matrix tested one callback that invokes `$F030` uninterrupted and returns,
without further interrupt injection. The prediction applies the uninterrupted transition to
`$012-$014` at the interrupted outer boundary, then resumes the event model. For the same eight
synthetic states, every outer instruction boundary, entry P=`$20`, IRQ and NMI, 27 cartridge
contexts, and both BIOSes, all 27,108 cases matched A, X, Y, S, P, and `$012-$014`. This covers
one level of service reentry, not arbitrary asynchronous interrupt nesting.

#### Catalog audit of `$F030` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle schedule repeated during frames 1,001–2,000. All 124 baseline runs completed without
unsupported opcodes and registered pressed controller reads. The trace observed 12,274 completed
calls across 58 BIOS/cartridge pairs, with none open at the cutoff.

The state bytes are caller-facing outputs: `$012` was first-read before rewrite in 12,236 calls and
`$013` in 11,904. Inverting each byte separately after each return changed the full-window replay in
54 and 48 caller pairs respectively; inverting both changed 54. A and carry are also primary: A was
first-read in 9,444 calls and flipping it changed 40 pairs; C was first-read in 8,414 and flipping it
changed 16. X and Y are preserved outputs used by some callers: their first reads occurred in 7,542
and 8,038 calls, and independent X/Y mutations changed 10 and 16 pairs. Keep A, C, X, Y and the
`$012-$013` next state primary, along with D/I preservation and stack balance.

N and Z were first-read in six calls each, but inverting either flag alone changed none of the 58
caller-pair replays, so both are secondary for this catalog. V was first-read in 24 calls and is
preserved by the service, but inverting it alone also changed none of the 58 replays; retain its
measured preservation in the contract while treating it as secondary output evidence. `$014` is
written to the documented scratch value, but the trace found no first caller read before rewrite;
inverting `$014` alone changed none of the 58 replays. `$014` is secondary. The transition still
reads `$014` internally during the call as specified above; this classification concerns its
returned value after service exit.

Each perturbation replay covered the complete 2,000-frame input schedule and compared executed PCs,
frame clocks, video, VRAM, non-stack RAM, AY registers and audio. No link traffic was supplied. This
primary/secondary split reflects these observed paths and does not prove that every possible future
caller ignores N/Z or `$014`.

### Fixed bitmap writer: `$F000`

`gamatebiosprobe` boots an authentic BIOS and cartridge to the normal `$6020` entry boundary, changes
only explicitly named entry-state fields, and invokes one public service slot with a synthetic
subroutine return. It reports derived register, timing, address-range, hash, and write-count data; it
does not emit BIOS instructions, RAM contents, or VRAM contents. IRQ timing is reset before the call
so that a narrow service probe is not contaminated by a periodic cartridge callback.

A controlled `$F000` matrix varied A, X, Y, status, incoming VRAM address, scroll, LCD flags, AY
selection, mapper state, VRAM fill, and RAM `$015`. Both BIOS revisions produced identical derived
results throughout the matrix.

| Property | Controlled contract |
| --- | --- |
| Input RAM | `$015` is the only non-stack RAM location read before it is written. It is the cached raw LCD-control value. |
| Return | A/X/Y become `$38/$40/$20`; S is restored; C/N/V clear and Z sets. The catalog calls preserve I and enter and return with D clear. P is `$22` or `$26` in those calls. |
| Timing | 3,278 master clocks (1,639 CPU cycles), with no interrupt included. |
| VRAM | 64 writes to 64 unique addresses; final address `$128B`. With a common initial fill, the final full-VRAM hash and changed-address extent were identical across all tested inputs and both BIOSes. |
| LCD state | Writes cached control from `$015` while forcing row increment; the service's drawing sequence determines the final plane. Other cached mode bits remain effective. |
| Preserved hardware state | Scroll X/Y, AY selection, current bank, and first bank. |
| Other hardware effects | No AY-register, mapper, UART, IRQ, or NMI effects. |

The invariant final VRAM result established that the service draws a fixed bitmap. A subsequent
black-box visual check invoked `$F000` separately under the user-supplied UMC/NCR and Bit BIOSes
in Superwhizkid, using a purpose-written synthetic cartridge, initially clear VRAM, `$015=$00`,
and masked IRQs. The 32×8 output appeared as a **© BIT** mark under both revisions; each call
completed in 3,278 master clocks with 64 VRAM writes. This identifies the observed image but does
not establish how every game positions it on screen or prove physical-hardware appearance. The
image was inspected temporarily and its bytes and rendered output were not retained in the project.

A clean-room replacement must not copy that firmware-resident asset: it can use an independently
authored image, or omit the drawing only after compatibility testing demonstrates that callers do not
depend on the pixels. The observed `$015` dependency and LCD/VRAM side effects remain part of the ABI
even if the replacement artwork differs.

#### Catalog audit of `$F000` outputs

The local user-supplied UMC/NCR and Bit Corporation BIOSes and all 62 cartridge images were run in
Superwhizkid for 2,000 post-entry frames per pair. The comparator's `controller_cycle` schedule
repeated in frames 1–1,000 and 1,001–2,000. All 124 pairs finished and registered controller reads
with input pressed. Ten cartridge images called `$F000` under each BIOS. Both BIOSes completed 16
calls each, of which 14 ran uninterrupted and two spanned a periodic IRQ. There was no link traffic.

A temporary diagnostic paired the service entry and return by PC and stack depth. After each
return it recorded the first instruction read or overwrite of A/X/Y and the individual CPU flags,
tracked RAM and VRAM accesses by physical byte, and recorded LCD scanout and data-port state
consumption. IRQ status pushes and dummy bus reads were identified separately. Reads by later
services and interrupt handlers counted as well as reads by cartridge code. Each run continued
through frame 2,000. Authentic firmware was executed as a black box. Only addresses, access counts,
register summaries, and comparison digests were retained in temporary storage.

| Output | Read before overwrite across 32 returns | Replacement contract |
| --- | --- | --- |
| 64 bitmap bytes | LCD scanout sampled all 64 on every return before any was overwritten. There were no CPU data reads of the bytes. | Keep the two-plane bitmap write and use independent artwork. |
| LCD display modes from `$015` | The LCD consumed the returned blank, window, plane swap, and refresh stop settings on every return. | Keep the display modes and the LCD setup needed to draw the bitmap. |
| Final VRAM address, plane selection, and increment mode | All 32 returns had these fields overwritten before the next use of the LCD data port. | Track the authentic final state as secondary. Row increment still matters during the blit. |
| A, X, C, Z, N | Overwritten before a read on all 32 returns. | Secondary. |
| Y | First read on four returns by the IRQ wrapper's register save in Mighty Tank and Vindicators, once per title under each BIOS. The other 28 overwrote it before a read. | Secondary based on the context saves and the Y perturbation below. |
| V | First read on 14 returns by a status push in the IRQ wrapper. The other 18 overwrote it before a read. | Secondary based on the status saves and the V perturbation below. |
| D and I | Subsequent CPU execution consumed both flags on all 32 returns. D was always clear. I matched its entry state and controlled IRQ delivery. | Preserve D and I. The sweep exercises D clear. |
| RAM and stack residue | The 28 uninterrupted calls each wrote `$000-$003`, `$018-$019`, `$01C-$01F`, and five stack bytes. No read of those results was observed before overwrite or the end of the run. The four IRQ-spanning calls also left consumed IRQ and callback state at `$00B`, `$011`, and `$0B7`. | Balance the stack and retain live IRQ and callback effects. Treat the service's final scratch and stack contents as secondary. |

In the 20 BIOS/cartridge pairs that reached the slot, follow-up replays inverted Y or V separately
after every return. A third replay inverted A/X, C/Z/N, the final VRAM address, plane, and increment
mode together. All three variants matched their corresponding baselines in the executed PC
sequence, frame clocks, video, VRAM, non-stack RAM, AY registers, and audio through frame 2,000.
The comparison excludes the stack page, including the bytes used to save Y or status. A fourth
replay inverted all these outputs together with the ten service scratch bytes. All 20 pairs still
matched when the comparison excluded those ten RAM bytes between the perturbation and the next
write to each byte. Keeping those bytes in the comparison exposed the deliberate mutations while
they remained in RAM.

This classifies post-return outputs for the exercised paths. It leaves LCD write timing, in-call
scratch and interrupt visibility, decimal-mode calls, and future callers outside the conclusion.
The 3,278-master-clock uninterrupted baseline still applies.

### Packed-digit formatter: `$F033`

The unattended 1,000-frame sweep observed `$F033` only in Tornado, but the existing input-driven
1,000-frame campaigns expose 16 cartridge images: Boom, Brick Blaster, Devil Castle, Enchanted
Bricks, Famous 7, Fist of Thunder, Magic Jigsaw, Marauder, Mars Voyage, Money Maze, Monster Pitfall,
Myth of Asamia, Nightmare of Santa Claus, Pipemania, Tornado, and Treasure Hunter. This corrects the
earlier description of Tornado as the only observed caller.

The uninterrupted formatter model covers all nibble values and a special Y input. Decimal digits
are one use; `$A-$F` are also accepted and produce selectors `$3A-$3F`. These correspond to `A-F`
in the WhizLang default font, though the displayed glyphs depend on the cartridge's font. Let the
six nibbles of A, X, Y, in high-to-low order, be `d[0]` through `d[5]`.

1. If input Y is `$FF`, set the last two characters to spaces and consider only `d[0..3]`.
   Otherwise consider all six nibbles.
2. Set `first` to the index of the first nonzero considered nibble, except that the search stops
   at index 4 for Y=`$FF` and at index 5 otherwise.
3. Before `first`, write spaces. Starting at `first`, write `$30 + d[i]` for each considered
   nibble; the two suffix spaces for Y=`$FF` remain spaces.

| Property | Uninterrupted model |
| --- | --- |
| Output | `$06` at `$0A1`, followed by the six selectors at `$0A2-$0A7`. Nibbles `$A-$F` yield `$3A-$3F`, except that Y=`$FF` produces two trailing spaces. |
| Return | A=`$06`; X and S are preserved; Y=`first`. For Y=`$FF` and A=X=`$00`, `first` is 4 and all six characters are spaces. |
| Status | N and Z clear. C clears only for Y=`$FF` and A=X=`$00`; otherwise C sets. B, I, D, and V are preserved, and bit 5 is set. |
| Timing | For Y other than `$FF`, `222 + 44 * first` master clocks when `first < 5`, or 422 when `first = 5`. For Y=`$FF`, `190 + 44 * first` clocks. |
| RAM | No non-stack RAM is read before being written; only `$0A1-$0A7` are written outside the stack. |
| Stack | For a normal JSR returning with S, the tested calls write `S-2` and read-before-write `S-3`, `S-1`, and S, modulo 256 within the stack page. |
| Hardware | No VRAM, LCD, AY, mapper, UART, scroll, or hardware-address-state changes; time-dependent hardware continues to advance. |

For example, `$12/$34/$56` produces `123456`, `$00/$00/$01` produces five spaces and `1`, and
`$00/$00/$FF` produces six spaces. The latter is not equivalent to formatting the invalid nibbles
`$F/$F`. The previous blanket statement that decimal mode changes this service was not supported by
the new controlled comparisons; D-set behavior is included in the model rather than excluded.

Across the four existing completed-call campaigns, 2,470 uninterrupted `$F033` calls matched the
candidate register, status, and timing model; 42 interrupt-spanning calls were excluded. These
campaign totals may overlap, and none of these calls used Y=`$FF`, invalid nibbles, or D set. The
formatter output bytes themselves are not present in the completed-call reports.

`gamatebiosf033 matrix` tested 526,848 synthetic calls in the first `$F033` context of each of the
16 cartridge images under each BIOS revision: 16,859,136 matches. Per context, it tested all
65,536 A/X pairs with Y=`$00`, `$99`, and `$FF`, plus 65,536 mixed 24-bit values, each with D
clear and set. For five additional inputs it exercised every entry-status byte and every stack
pointer, checking non-stack RAM access, stack wrapping, and the cartridge return dummy read.
Uninterrupted output, registers, timing, and peripheral effects were checked in every call.
Tornado used the no-input campaign; the other 15 used long Start pulses
`90:0x40:60,400:0x40:60,750:0x40:60`. The inputs were synthetic and the cartridge and BIOS files
remained read-only.

The uninterrupted model also matched all 16,777,216 A/X/Y combinations under each BIOS revision
with D clear and with D set: 67,108,864 calls in total. D-clear runs used the Tornado no-input
context; D-set runs used the Brick Blaster long-Start context. Entry I was set in these exhaustive
runs. They checked output, registers, status, timing, and peripheral effects, but do not replace
the broader context, stack, status, or interrupt matrices.

Build the diagnostic with `cmake --build build --target gamatebiosf033` and invoke
`build/gamatebiosf033 BIOS_FILE CARTRIDGE_FILE matrix`. `full-binary` and `full-decimal` enumerate
the 24-bit input domain with D clear and set, respectively. `interleave-irq`, `interleave-nmi`,
`interleave-flags-irq`, `interleave-flags-nmi`, `reentrant-irq`, and `reentrant-nmi` test
synthetic callbacks; `context-irq` and `context-nmi` test callback register preservation, and
`register-irq`, `register-nmi`, `register-early-irq`, `register-early-nmi`, and
`register-range-nmi` test register interference below. The `GAMATEBIOSCALLS_PRESS`
environment variable selects the input schedule, and each mode starts at the first observed `$F033`
call. These diagnostics require user-supplied local BIOS and cartridge files and do not alter the
production core.

#### Formatter interrupt-visible ordering

The output buffer is not written atomically. Address watches on five synthetic inputs at the first
call context of all 16 cartridge images under both BIOSes gave identical traces. The following
event model describes the observed output-buffer operations; offsets are emulator instruction-start
master clocks from service entry, excluding interrupt work, not physical bus-cycle measurements.

| Offset | Observable event |
| ---: | --- |
| 20, 58 | Write the characters derived from the low and high nibbles of A to `$0A3`, then `$0A2`. |
| 76, 110 | Write the characters derived from the low and high nibbles of X to `$0A5`, then `$0A4`. |
| 138, 172 | For Y other than `$FF`, write its low and high characters to `$0A7`, then `$0A6`. |
| 128, 134 | For Y=`$FF`, write spaces to `$0A6`, then `$0A7`. |
| 182 or 150 | Begin examining `$0A2` for Y other than `$FF`, or for Y=`$FF` respectively. |

Examine successive positions through `$0A6`, 44 clocks apart. If the current character equals
`$30`, it is replaced by a space 20 clocks after its examination; otherwise stop. The final length
write to `$0A1` occurs 22 clocks after the first nonzero-character examination, or two clocks
after the hypothetical next examination if the first five characters were zero. Carry is set if
the stopping character is at least `$30`, or if all five examined characters were zero. The
candidate model treats an interrupt callback's single buffer-byte write as occurring at the
interrupted outer instruction boundary.

Synthetic single-write IRQ and NMI callbacks matched this model for seven inputs, six callback
values (`$00`, `$20`, `$2F`, `$30`, `$31`, and `$FF`), all seven buffer addresses, and every
outer instruction boundary in all 32 caller/BIOS contexts (1,257,984 interrupted calls), with entry
P=`$20`. An equally sized matrix set D and V on entry; its NMI profile also set I. All 2,515,968
cases matched.
Callbacks were installed only in a private in-memory cartridge copy; direct NMI injection did not
simulate UART link traffic. This does not establish arbitrary callback programs, nested
asynchronous interrupts, physical bus timing, or callbacks that inspect or modify stacked state.

Another matrix used a callback that saves X/Y, invokes `$F033` once with a synthetic input, restores
X/Y, and returns without further interrupts. Applying the uninterrupted inner formatter result at the
outer interruption boundary and then resuming this event model matched all 209,664 cases: each of the
same seven outer and inner inputs, every outer instruction boundary, IRQ/NMI, and all 32 contexts,
with entry P=`$20`. This is one level of service reentry, not arbitrary asynchronous nesting.

Callbacks that change registers are outside that single-write model. In a synthetic call with
A/X/Y=`$12/$78/$9A`, an NMI callback that sets X=`$34` and Y=`$56` at outer offset 182 redirects
the formatter's next indexed RAM access. When RAM `$0F8` was deliberately initialized to `$30`,
that location became `$20` and Y returned `$57`, even though `$0F8` is outside the normal output
buffer. NMI at the adjacent tested boundaries, offsets 178 and 190, did not change `$0F8`. The
corresponding IRQ controls did not redirect the access because the IRQ wrapper restored Y. All
192 probes across those three offsets, both interrupt types, and all 32 caller/BIOS contexts
matched. A replacement cannot assume the uninterrupted RAM write set applies when callbacks clobber
registers. The example uses synthetic data and direct NMI injection, not a link-driven hardware
observation. With `$0F8` left at its authentic caller-context value instead, the same NMI returned
carry clear in 10 of the 32 contexts and set in the other 22; the underlying RAM bytes were not
retained.

With the same synthetic input and an NMI callback setting Y=`$5E`, a second controlled probe used
S=`$F0`, set stack-page `$100` to `$30`, and set `$000` to `$31`. At offset 182, `$100` became `$20`
and Y returned `$5F`; `$000` remained `$31`. Thus this redirected access can reach stack-page RAM,
not merely wrap within zero page. The adjacent-boundary and IRQ controls did not change `$100`.
All 384 tests of both target addresses, three boundaries, IRQ/NMI, and 32 caller/BIOS contexts
matched. The test did not overwrite a live return address and does not establish the consequences
of doing so.

For the same outer input and NMI boundary, a synthetic callback set Y to each value `$06-$FF` and
initialized RAM at `$0A2 + Y` to `$30` immediately before returning. Across all 32 caller/BIOS
contexts, each of the 8,000 cases left that target as `$20` and returned Y=`(Y + 1) & $FF`.
The targets span `$0A8-$1A1`; the `$FF` case wraps the returned Y to zero. The callback
initialization matters: an earlier probe found an NMI wrapper could change a targeted location
before the callback ran. These tests avoid live stack entries and do not establish the behavior
of overwriting them.

Earlier callback boundaries can also change the formatted digits. With the same input and callback
X=`$34`, an IRQ or NMI at offset 0 yielded X-derived characters `34`; at offset 68 they were
the mixed pair `38`; at offset 86 they remained `78`. An NMI additionally replaced the
Y-derived characters with the callback's Y digits, whereas an IRQ restored the original Y digits.
All 384 tests across both callback-Y values, three boundaries, both interrupt types, and all 32
contexts matched. These are selected timing examples, not an exhaustive model of register clobber.

#### Catalog audit of `$F033` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with
the controller-cycle input schedule repeated in the second 1,000 frames. All 124 baseline runs
passed and registered pressed controller reads. The tracer observed 2,902 completed calls across
40 BIOS/cartridge pairs, including 26 calls spanning an IRQ. No calls remained open at the cutoff,
and no link traffic was supplied.

All seven output bytes `$0A1-$0A7` were read before rewrite in the catalog. In Boom, each byte
was individually inverted after every return. Each of the seven mutations changed its 2,000-frame
replay under both BIOSes. The seven-byte formatted result remains primary.

Replays that inverted A/C/Z/N/V together or X/Y together after every return matched all 40
BIOS/cartridge baselines. The trace observed no read of returned A, Z or N before overwrite. X was
read after one Marauder return per BIOS; Y was saved by its IRQ wrapper. C and V were also first
read in IRQ-wrapper status saves. The mutations provide evidence that these register and status
results can be secondary for the exercised callers. I and D remain preserved and stack balance
remains required.

The replays compared executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio
through frame 2,000. Stack history was excluded and deliberately mutated output bytes were
normalized until rewritten. Both authentic BIOSes were executed as black boxes. The classification
covers the exercised paths; in-flight callback interference, other input schedules and link
activity remain outside this post-return conclusion.

### Strided RAM initializer: `$F024`

`$F024` is a fixed strided-RAM initializer when entered under the commercial calling convention with
decimal mode clear. It operates on two interleaved 16-byte address sequences:

- `$023, $02B, ... $09B` (16 locations, stride 8); and
- `$028, $030, ... $0A0` (16 locations, stride 8).

| Property | Controlled contract with D clear |
| --- | --- |
| Input registers | Tested A/X/Y values are ignored. |
| RAM effect | Reads and then writes all 32 listed locations, leaving every one as `$FF`; no other non-stack RAM is accessed. |
| Return | A and Y become `$80`; X becomes `$00`; S is restored. |
| Status | Z and V are set; N and C are clear; I is preserved. |
| Timing | 824 master clocks (412 CPU cycles), independent of tested registers and initial target bytes. |
| Hardware effects | None: VRAM/LCD state, scroll, AY selection/registers, mapper state, UART, IRQ, and NMI remain unchanged. |

Both BIOS revisions produced identical results. The address shape is consistent with initializing two
fields across sixteen eight-byte records, but the owning data structure and field meanings are not
yet established, so the narrower name **strided RAM initializer** is retained. Setting D changes the
loop arithmetic and result; no observed commercial call enters that mode, and D-set behavior is not
part of the replacement contract.

#### Catalog audit of `$F024` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each. The
controller-cycle schedule repeated in the second 1,000 frames. All 124 baseline runs passed and
registered pressed controller reads. The tracer observed 264 completed calls across 86
BIOS/cartridge pairs, including ten calls spanning an IRQ. No calls remained open at the cutoff,
and no link traffic was supplied.

Every one of the 32 initialized record fields was read before rewrite after at least one return.
Temporary post-return replays inverted the initialized fields together. Execution or output changed
in 80 of the 86 caller pairs. One deliberately mutated UMC Fist of Thunder run reached unsupported
opcodes; its unmodified run passed. Separate Bit and UMC replays in the 4-in-1 and Baseball found
that changing either strided field group affected the run.

Replays that inverted A/C/Z/N/V together matched all 86 baselines. Inverting X/Y together changed
only Magic Jigsaw under both BIOSes. Separate Bit and UMC replays isolated Y as the dependency;
inverting X alone matched. The service does not write LCD state. As a preservation control,
inverting the inherited LCD address, plane and increment after return changed Myth of Asamia under
both BIOSes; this does not attribute an LCD write to `$F024`.

The replays compared executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio
through frame 2,000. Stack history was excluded and mutated record bytes were normalized until
rewritten. Both authentic BIOSes were executed as black boxes. This classifies outputs for the
exercised paths. D-set entry, link traffic and in-flight interrupt effects remain outside the
return-value conclusion.

### Fixed plane-0 rectangle clear: `$F00F`

`$F00F` is a fixed plane-0 VRAM rectangle clear. Logical plane/address coverage from the controlled
probe establishes 25 rows of 31 consecutive bytes:

- rows 230 through 254;
- byte columns 0 through 30 (pixel columns 0 through 247); and
- plane 0 only.

Equivalently, it writes zero to `$1CC0-$1CDE`, then the corresponding 31-byte span every `$20`
addresses through `$1FC0-$1FDE`. It deliberately leaves byte column 31 and row 255 untouched.

| Property | Controlled contract |
| --- | --- |
| Input registers | Tested A/X/Y values are ignored. |
| Input RAM | Reads cached LCD control at `$015`; no other inherited non-stack RAM is read. |
| VRAM effect | Writes zero to 775 unique plane-0 locations forming the fixed 31-byte × 25-row rectangle. Initial VRAM contents do not affect coverage or output. |
| Return | A, X, and Y become zero; S is restored; final VRAM address is `$1FFE`. |
| Status | C and Z are set; N is clear; I, D, and V are preserved across tested entry states. |
| Timing | 15,930 master clocks (7,965 CPU cycles). |
| LCD state | Selects plane 0 and forces row increment while retaining the other cached mode bits from `$015`. Scroll is preserved. |
| Scratch RAM | Leaves `$018-$01A/$01C-$01D` as `$1F,$E6,$00/$FF,$19` and `$0A8` as zero. |
| Other hardware effects | No AY-register, mapper, UART, IRQ, or NMI effects. |

Both BIOS revisions produced identical register, RAM, VRAM, timing, and hardware results. The cleared
rectangle's later software purpose is not yet established. A later `$F027` section records a
tentative relationship to its background selector map; the measured contract does not assume it.

#### UMC live-region snapshot and access experiment

A focused UMC-only trace instrumented 1,000 post-entry frames in the local 62-cartridge corpus.
At every completed `$F00F` entry, it recorded plane-0 VRAM rows `$E6-$FE` and columns `$00-$1E`,
producing a 775-byte raw snapshot and a row-major image. It also watched plane-0 VRAM reads and
writes in that rectangle, cartridge-ROM reads, CPU PCs, and the `$000-$001` pointer used by BIOS
stream routines. The same snapshot region and call inventory were previously covered under both
UMC and Bit; UMC and Bit produced byte-identical snapshots for all 103 matched UMC/Bit call pairs.

Across the 1,000-frame sweep, `$F00F` appeared in 206 completed calls: 103 under UMC and 103 under
Bit, across 39 unique titles. Of the UMC snapshots, 51 were entirely zero and 52 contained
nonzero data. The nonzero entries were concentrated in eight title identities:

- Basketball
- both Bomb Blaster revisions
- QuizFighter
- Robin Hood
- Time Warrior
- Volcano Panic
- Witty Apee

The nonzero samples were not stale `$F00C` residue or `$F00F` output. The data was present before
the call in the measured game state, and subsequent writes to that region came from cartridge code
or BIOS stream routines. The first write in each observed pattern was classified as live data rather
than a `$F00F` zero write:

- Basketball wrote at cartridge PC `$75B0`, sourcing cartridge-ROM bytes through pointer `$AB46`.
- Bomb Blaster wrote both through BIOS PC `$F584` and cartridge PC `$8646`; the BIOS stream read
  cartridge-ROM pointer `$824E`.
- QuizFighter wrote through BIOS PC `$F584` and cartridge PC `$6667`; the BIOS stream read
  cartridge-ROM pointer `$A847`.
- Robin Hood wrote through cartridge PC `$7A79`, sourcing cartridge-ROM pointer `$C6F5`.
- Time Warrior wrote through BIOS PC `$F584`, sourcing cartridge-ROM pointer `$67BB`.
- Volcano Panic wrote through BIOS PC `$F584`, sourcing cartridge-ROM pointer `$AF87`.
- Witty Apee wrote through BIOS PC `$F53B`, sourcing cartridge-ROM pointer `$ABD5`.

These BIOS PCs are instruction locations inside already known services, not new service slots.
The public JSR/JMP table remains limited to `$F000-$F033` at the existing entry intervals.
The PC evidence should therefore be read as writer/read-loop attribution inside those routines:

- `$F584` appears in measured stream/writer loops. Bomb Blaster reaches it around repeated
  `$F012` glyph runs; Time Warrior, QuizFighter, and Volcano Panic reach it around `$F021`
  or `$F01E` row/tile streams.
- `$F53B` appears in Witty Apee's frame-6 `$F01B`/`$F027` stream activity.
- `$F6E8`, `$F6F8`, `$F708`, `$F9C1`, and `$F9D1` are additional read-loop or stream-instruction
  locations observed during already identified `$F021`, `$F01E`, or compositor activity.
- UMC and SWK assign different physical addresses to replacement or authentic routine bodies;
  the values above identify UMC instruction PCs, not stable cross-BIOS function boundaries.

Read tracing showed that the resulting data was subsequently consumed. Robin Hood read the region
at cartridge PCs `$76A1` and `$A8AE`. Volcano Panic read it through BIOS PCs `$F6E8`, `$F6F8`,
`$F708`, `$F9C1`, and `$F9D1`. Witty Apee read it through cartridge PC `$88FF`/`$8B05` and BIOS
PC `$F6E8`/`$F6F8`/`$F708`. Bomb Blaster, QuizFighter, Basketball, and the other patterned titles
also showed cartridge or BIOS read PCs in the region.

The experiments establish an origin distinction:

- `$F00F` itself writes zeros to the fixed 31-byte × 25-row plane-0 rectangle.
- The rectangle is sometimes subsequently populated with game/compositor data.
- That data is sourced from cartridge ROM or generated by cartridge code and may be read later.
- The evidence does not establish a single universal software purpose shared by every title.

These findings are diagnostic emulator observations, not physical-hardware measurements.
In particular, the exact physical bus-cycle effects and the semantic names of title-specific
buffers remain unresolved. No commercial ROM or BIOS payload bytes are needed to record the
address, PC, operation, pointer, and source-kind observations above.

#### Catalog audit of `$F00F` outputs

The local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each,
with the controller-cycle schedule repeated in the second 1,000 frames. All 124 runs passed.
Temporary diagnostic replays inverted returned fields after each completed call and compared
executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers, and audio to the
corresponding baseline through frame 2,000. The stack page was excluded, and mutated scratch
was normalized until overwritten. Authentic firmware was executed as a black box. No link
traffic was supplied.

The 2,000-frame catalog audit observed 380 completed calls across 108 BIOS/cartridge pairs.
The clear's bytes were read by the CPU after 80 calls. LCD scanout did not sample the cleared
bytes before overwrite in this schedule. Baseball consumed returned A. A targeted Bit replay
changed when A alone was inverted, while a combined C/Z/N/V mutation matched. Across all 108
pairs, changing X/Y together matched the baseline. The BIOS and cartridge subsequently read
`$018`, `$019`, and `$01C` in Riddle of the Ancient Tomb and `$0A8` in Fantasy Travel.
Individual Bit replays changed when those values were inverted. QuizFighter and Tough Guy also
changed when `$0A8` was inverted. The trace recorded no first read of `$01A` or `$01D`.
Changing the final LCD increment mode alone changed Boom and Myth of Asamia in Bit replays. The combined scratch and LCD-address mutation changed 12 BIOS/cartridge pairs. Separately
inverting the final address or plane matched all 12 baselines. Scratch mutations changed eight
pairs, and increment-mode mutations changed four.

### Command-stream tile-row blitter: `$F018`

Directly invoking `$F018` from cartridge-entry state does not supply the RAM parameter block it
expects. `gamatebiosprobe` therefore supports `occurrence=N`: it runs the cartridge to the Nth
authentic entry into the selected service, retains the real stack and caller RAM, applies any named
perturbations, and measures the matching return. This mode turns Tornado's formerly non-returning
synthetic probe into a balanced call.

With IRQs masked to separate the service from callbacks, Tornado's first `$F018` call has these
direct effects:

- 231,396 master clocks;
- 5,120 VRAM writes and 6,401 LCD-register writes;
- both planes, byte columns 0-19, over rows 0-31 and 56-151;
- `$FF` output over the first 32-row region and zero over the later 96-row region for its authentic
  source inputs;
- final VRAM address `$1313`, with plane 1 and row increment selected; and
- no AY, mapper, UART, or interrupt effects in the masked probe.

Entry A/X/Y perturbations do not change this result. Caller RAM supplies the real inputs. In Tornado,
`$000-$001` points to a 77-byte cartridge control stream. `$006-$009` supply two pointer-like lookup
bases: changing either low byte shifts one eight-byte cartridge-read span and changes the associated
plane output; making the two bases equal makes the two plane results correspondingly equal.

Diagnostic-only ROM coverage records physical offsets, never cartridge values. The authentic Tornado
call performs 5,275 BIOS-initiated cartridge reads from only 94 unique offsets: the 77-byte stream,
two eight-byte lookup spans, and one additional byte. The total is consistent with two passes over
the control stream plus one lookup read per output byte.

An opt-in `rom_trace` probe records the order of those physical offsets without values. Tornado's
complete trace resolves the broad structure:

- the same control stream is traversed twice, once per bitplane;
- emitted graphics are fetched in eight-byte records;
- each emitted eight-row band consists of 20 successive fetches of one such record, matching the
  20 byte-wide VRAM coverage;
- 16 emitted bands account exactly for the 128 written rows per plane; and
- a longer control-only interval coincides with the untouched 24-row gap.

Ordered traces from Baseball, Enchanted Bricks, Galaxy Invaders, Mighty Tank, and Witty Apee show the
same general interleaving of a sequential control stream with eight-byte graphics records. Complex
screens select many records rather than repeating one. Bitwise, in-memory perturbations of Tornado's
control fields resolve the stream grammar without retaining its original bytes:

| Field | Measured interpretation | Perturbation result |
| --- | --- | --- |
| Row selector | Absolute eight-pixel-high VRAM band | A one-bit change moves that band's writes by the corresponding tile-row distance. |
| Tile index | Eight-byte record at `plane_base + index * 8` | A one-bit change shifts only that run's eight-byte ROM-read span by the predicted amount. |
| Run length | Horizontal repetition count in byte columns | Bit changes add or remove exactly eight VRAM writes per column per active plane. |
| `$FF` | End of the current row's run list | Changing it causes subsequent fields to be consumed as another run until a later delimiter resynchronizes parsing. |
| `$FE` | End of the complete stream | Changing the final marker prevents the authentic call from returning cleanly within the probe bound. |

A row begins with its selector, followed by zero or more `(tile_index, run_length)` pairs and `$FF`.
After `$FF`, the next byte is another row selector or `$FE`. Tile index zero is transparent: it
advances the horizontal position by the run length without reading graphics or writing VRAM. This
explains Tornado's 24-row untouched interval: those rows consist entirely of transparent runs rather
than a special skip opcode. Nonzero indices fetch one eight-byte vertical tile record and repeat it
horizontally. Baseball's trace repeatedly fetches only the next two control bytes between different
eight-byte records, independently confirming that one row may contain multiple run pairs. The BIOS
traverses the complete stream again with the other plane's base pointer.

This identifies `$F018` as a command-stream-driven, two-plane tile-row blitter. The stream supports
transparent and repeated-tile runs, but no independently observed command currently establishes a
more general compression scheme; the earlier generic “decompressor” label is therefore withdrawn.

The operation is not fixed-size across software. First authentic calls from six representative titles
range from 640 to 5,120 VRAM writes and 40,716 to 236,184 master clocks. The caller comparison below
tests whether its parameter-block roles remain consistent across that variation.

#### Catalog audit of `$F018` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames, using the
controller-cycle input schedule twice. All 124 runs passed. There were 220 completed calls across
50 BIOS/cartridge pairs. The CPU read generated VRAM after 32 calls, while the LCD sampled it
after 186 calls. Interrupt callbacks and display events can occur during the service.

After every return, temporary replays inverted A/C/Z/N/V together or X/Y together. Both mutations
matched their respective baselines across all 50 caller pairs through frame 2,000. The comparison
covered executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio. The stack
page was excluded. A combined mutation of written pointer/scratch bytes and final LCD address,
plane and increment differed in Mighty Tank and Vindicators under both BIOSes. Individual Bit
replays attribute these differences to the RAM mutation. The trace records post-return reads of
`$000-$001` in both games. The remaining scratch bytes had no observed post-return first reads
before rewrite in the catalog. Retain the caller-visible stream pointer. Classify A/X/Y, C/Z/N/V,
other scratch and final LCD address fields as secondary for replacement compatibility. This
2,000-frame audit supersedes the earlier 60-frame audit's X/Y/V compatibility classification.

Both authentic BIOSes were executed as black boxes. Input schedules, link traffic and paths outside
the observation window remain untested. Exact in-flight state and timing remain separate service
requirements.

#### Caller parameter-word comparison

Low-byte XOR perturbations establish the same three pointer roles in every known first-call `$F018`
caller. “Geometry preserved” means clocks and VRAM-write count remain at baseline while the output
hash changes; small ROM-read-count changes can occur when a one-byte base shift crosses an indexed
record boundary.

| Cartridge | `$000-$001` control pointer bit-0 XOR | `$006-$007` first plane base | `$008-$009` second plane base |
| --- | --- | --- | --- |
| 4-in-1 | Malformed; no clean bounded return | Geometry preserved; output changed | Geometry preserved; output changed |
| Baseball | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Devil Castle | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Enchanted Bricks | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Galaxy Invaders | Malformed; no clean bounded return | Geometry preserved; output changed | Geometry preserved; output changed |
| GP Race | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Kung-Fu Fighter | Immediate termination with no VRAM writes | Geometry preserved; output changed | Geometry preserved; output changed |
| Mighty Tank | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Tornado | Malformed; no clean bounded return | Geometry preserved; output changed | Geometry preserved; output changed |
| Vindicators | Runaway/misaligned work before return | Geometry preserved; output changed | Geometry preserved; output changed |
| Witty Apee | Immediate termination with no VRAM writes | Geometry preserved; output changed | Geometry preserved; output changed |

For Tornado, the ordered physical reads make the base-pointer result especially direct: perturbing
`$006` shifts only the first eight-byte graphics span by one byte, and perturbing `$008` shifts only
the second. The stream span does not move. Conversely, perturbing `$000` affects stream parsing rather
than either graphics base. The cross-title matrix establishes these as stable caller ABI fields rather
than a Tornado-specific layout.

Full-byte entry perturbations of `$002-$005` leave clocks, ordered ROM reads, VRAM coverage, write
count, and output unchanged in all 11 callers. Access coverage separates the pairs: `$002-$003` are
overwritten deterministically by every measured call and therefore serve as service scratch/output;
`$004-$005` are neither read nor written and remain caller-preserved. They are not required `$F018`
inputs in the observed first-call population.

### Cross-corpus command-stream structure

The completed-call inventory identifies 15 `$F018` caller titles. Their first authentic calls were
probed under both BIOS revisions with I set to isolate the service (30 contexts). In every context,
the stream parsed from the first cartridge-ROM read using the row/run grammar above, and the
resulting active-column count predicted the measured VRAM writes exactly:
`16 * sum(run_length for nonzero tile indices)`.

Across the 15 per-title streams, there were 249 rows and 1,244 run pairs. Of those pairs, 257 used
the transparent tile index; the streams described 2,791 active and 5,238 total byte columns. Each
stream contained 6-24 rows and 19-194 run pairs. Row spans ranged from 11 through 32 columns; no row
selector exceeded 31 and no run length was zero. All 30 contexts matched the write formula, and the
measured address traces, stream structure, timing, returned registers, write counts, and VRAM hashes
matched between BIOS revisions in all 15 title pairs.

This first-call sweep extended the grammar beyond the previously inspected callers. The executable
model and broader later-call investigation below resolve its previously open ordering, returns,
scratch effects and timing. The sweep used address-only traces and transient local ROM reads to
derive counts; no stream or graphics payload was saved or published.

#### `$F018` executable contract

The diagnostic-only `gamatebiosf018` model reproduces the observed two-pass contract at LCD-port
granularity. The rules below describe terminating streams whose reads use ordinary memory and do
not alias the service's mutable scratch or stack. They are execution evidence from the emulator,
not independent physical measurements.

Inputs and stream:

- `$000-$001` is the little-endian stream pointer. `$006-$007` and `$008-$009` are the plane-0
  and plane-1 tile bases. `$015` is the cached LCD control byte. Entry A, X, Y and C are not
  inputs to the graphics operation.
- The stream consists of rows. A row starts with a row selector, then zero or more
  `(tile_index, count)` pairs, followed by `$FF`. The next byte is another row selector; `$FE`
  in that position ends the entire stream. `$FF` is a valid row selector, and `$FE` is a valid
  tile index; `$FF` is reserved when a tile index is expected.
- Tile index zero is transparent: it advances the column by `count` and emits nothing. A zero
  count therefore advances by zero. A nonzero index emits the selected tile `count` times; a zero
  count emits it 256 times.
- For each plane, the eight source bytes for tile `t` are read from `base + 8*t` through
  `base + 8*t + 7`, with 16-bit address wrapping. They are fetched again for each repeated column,
  not cached. Source graphics and the stream are supplied by the caller.
- Cartridge reads follow that stream/tile order in each pass. Indexed page crossings add the
  corresponding same-page dummy read before the effective read. A final cartridge read at the
  pulled return address is the CPU's RTS dummy read, not stream or tile data.

LCD port sequence:

1. Write `$015 | $40` to LCD register 1, forcing increment-by-row mode.
2. Process the complete stream once with the first tile base, then restart it with the second.
   The initial eight-bit column is `$00` on the first pass and `$80` on the second, and it is reset
   to that value at each row.
3. For each nontransparent output column, write register 4 = column, register 5 = `(row << 3) &
   $FF`, and then the tile's eight bytes to register 7. Increment the eight-bit column after each
   tile. Transparent pairs add their count to the column without issuing LCD writes.

The two passes normally select planes 0 and 1 via register 4 bit 7. This is not a clipping
guarantee: columns past `$7F` can change that bit, and the column wraps modulo 256. Other register-4
bits and the forced increment mode are interpreted by the LCD; the service does not constrain the
stream to the visible 20 columns. With D set, the transparent-column addition uses NMOS decimal
arithmetic; ordinary per-tile column increments remain binary.

Returns and RAM:

- A returns `$FE`; Y is the low byte of the terminator's stream index; S is restored. X returns
  `$FF` if any nonzero tile was emitted, otherwise it retains its entry value.
- `$000` is preserved, and `$001` is the entry high byte plus `terminator_index >> 8`, modulo
  256. Both bytes are written even for an immediately terminating stream.
- `$018` and `$019` are written when a row exists. At return they contain, respectively, the
  final second-pass column and the final row selector.
- `$002-$003`, `$01A` and `$01B` are written when a pair exists. At return, `$002-$003` is the
  second tile base with its high byte incremented by `last_tile_index >> 5`, `$01A` is
  `(last_tile_index << 3) & $FF`, and `$01B` is the last count for a transparent pair or zero
  for an opaque pair. Bytes not written retain their entry values.
- No other non-stack RAM is written in the tested calls. The largest observed masked stack depth
  was six bytes below entry S, excluding the caller's return address. No AY or bank-register
  writes or UART clocks were observed; UART transmit state and scroll registers were preserved.

Status, using the emulator's stored status-byte representation:

`P_out = (P_in & $1C) | $23 | V`

I and D are preserved, N is clear, and Z and C are set. Bit 4 is the emulator's stored,
non-physical B bit. V begins with entry V and is updated in stream order across both passes:

- A transparent pair sets V to the NMOS signed-overflow result of adding its count to the current
  column with carry clear. D selects decimal addition and its NMOS overflow behavior.
- A nonzero tile index of `$20` or greater clears V. A nonzero index below `$20` leaves V
  unchanged. Rows with no pairs do not change V.

Timing, in master clocks, for a call without an interrupt:

```text
144 + 260*rows + 472*pairs + 64*sum(tile_index >> 5)
    + 660*opaque_columns + 4*stream_crossings + 16*stream_wraps
    + 2*tile_crossing_reads
```

`rows`, `pairs`, and `sum(tile_index >> 5)` count the stream once, not once per pass.
`opaque_columns` sums nonzero-tile counts, interpreting zero as 256. `stream_wraps` is
`terminator_index >> 8`; `stream_crossings` counts each stream index `i` through the terminator
for which `(pointer & $FF) + (i & $FF) > $FF`. `tile_crossing_reads` counts, across both passes
and every repeated tile, the individual source-byte indexes `j = 0..7` for which
`(base & $FF) + ((tile_index << 3) & $FF) + j > $FF`. The high-byte tile adjustment does not
change that crossing test. The decimal flag and `$015` do not independently change these clock
terms.

#### Validation and limits

- The four standard 1,000-frame input campaigns covered all 62 cartridges under both BIOSes.
  At every reached entry the checker replayed a snapshot with I set: 326 calls, 163 per BIOS, in
  25 titles. All returned with zero ordered cartridge-read, LCD-port, register/status, non-stack
  RAM, checked-peripheral, or clock mismatches. No entry had D set.
- Replays with the original interrupt state also matched all port and return-state checks; 246
  spanned an IRQ or NMI. Elapsed time was nonnegative relative to the masked model, and calls
  without an interrupt had identical timing. This does not establish behavior when a handler
  itself changes the stream, scratch memory or LCD ports.
- Under both BIOSes and in two title contexts, `selftest` passed 1,373 cases covering all tile
  indices, row selectors, LCD-control values, count bytes and source low bytes, plus zero-page and
  other RAM sources and multi-page streams. `selftest-open` passed 1,280 cases covering all entry
  status bytes with pending interrupts cleared for the short synthetic calls. `selftest-flags`
  passed all 65,536 pairs of transparent counts in each of binary and decimal mode. An additional
  1,200 seeded varied streams matched each BIOS in Tornado.
- The model checks ordinary RAM, cartridge and BIOS reads; it explicitly rejects memory-mapped
  I/O and mutable scratch or stack aliases as sources. No claim is made for those aliases,
  unterminated streams, unobserved callback interference, or every possible future game path.
  The checker writes synthetic ROM contents into a private in-memory copy.

### Plane-0 row-run stream service: `$F01B`

`$F01B` is fully defined for every observed calling context and for the synthetic edge classes
listed below. It clears a fixed 25-row band of plane 0, then decodes a caller-supplied row/run
stream into LCD port writes. An independent model in `tests/gamatebiosrowstream.c` (service
argument `F01B`) reproduces the BIOS's LCD port-write sequence, returned registers and status, RAM
side effects, stack use, and exact elapsed clocks.

#### Contract

Inputs:

- RAM `$000-$001` is a little-endian pointer to the stream. The stream may be in cartridge ROM or
  RAM. Byte `i` is read from `pointer + i` through an indexed-indirect walk; `$000` is never
  written.
- RAM `$015` is the caller's cached LCD control byte.
- Entry A, X, and Y are ignored. Entry C is ignored. Entry D affects row arithmetic, described
  below; every authentic call enters with D clear.

LCD port sequence, all at `$5000-$5007`:

1. Write `$015` verbatim to register 1.
2. Clear rows `$E6-$FE` (25 rows). For each row in ascending order, write register 5 = row,
   register 4 = `$00`, then 32 writes of `$00` to register 7.
3. Decode the stream:
   - Byte 0 is a row offset. Offset `$FE` terminates the stream.
   - Any other offset selects absolute row `$E6 + offset`, computed with carry clear. The service
     writes register 5 = row, then register 4 = `$00`.
   - The next byte is a value. Value `$FF` is an escape: the following byte is a new row offset,
     which is again absolute from `$E6`, not relative to the previous row. Offset `$FE`
     terminates.
   - Any other value is followed by a count byte. The service writes the value to register 7
     `count` times, with count `$00` meaning 256. It then reads the next value.

Consequences:

- Register 4 is always `$00`, so every write targets plane 0 from the start of the selected row.
- Value `$FF` cannot be emitted as data.
- Row offsets wrap modulo 256. For example, offset `$19` selects row `$FF`, and offset `$1A`
  selects row `$00`.
- Register-1 bits, including the increment-by-row bit 6, apply to the same port sequence. The
  BIOS does not alter its port sequence when that bit is set.

Returns and side effects:

- A=`$FE` and X=`$00`. Y is the low byte of the terminator's stream index. S is restored.
- The service uses at most 2 stack bytes below its entry S, not counting the caller's return
  address.
- `$001` becomes the entry value plus `index >> 8`, where `index` is the terminator's stream
  index. It is written only when the index wrapped past `$FF`.
- `$01A` is written only if at least one value/count pair was decoded. It then holds the last
  emitted run value.
- No other RAM below `$400` is written outside the stack page.
- No AY or bank-register writes occur, the UART is not clocked, UART transmit state is
  unchanged, and the scroll registers are not written.

Status:

`P_out = (P_in & $1C) | $23 | V`

- N is clear; Z and C are set; I and D are preserved.
- V is the signed overflow of the last `$E6 + offset` row addition, computed with carry clear.
  With D clear, V is set for offsets `$80-$99`. If there is no row addition, V retains its entry
  value.
- Bit 4 is the emulator's stored, non-physical B bit, carried through from entry.

Timing in master clocks, with CPU cycles in parentheses:

```text
15362 (7681)
+ 140 (70) * row_commands
+ 134 (67) * pairs
+  18 (9)  * (run_bytes - pairs)
+   2 (1)  * crossing_reads
+   8 (4)  * Y_wraps
```

- `row_commands` counts non-terminating offsets.
- `pairs` counts decoded value/count pairs.
- `run_bytes` is the sum of counts, with `$00` counted as 256.
- `crossing_reads` counts stream indexes `i` from 0 through the terminator index for which
  `(pointer & $FF) + (i & $FF) > $FF`. These are the indexed-indirect page-crossing penalty reads.
- `Y_wraps` is `index >> 8`.
- `$015` and decimal mode do not affect timing.
- Interrupts add only handler time.

Decimal mode:

- The service does not clear D.
- With D set, each row is the NMOS decimal-mode addition of `$E6 + offset` with carry clear, and V
  follows the same decimal sequence.
- Every other port write, return value, RAM effect, and timing value is unchanged.

No authentic caller enters with D set. A replacement BIOS therefore needs binary row addition only
to match the corpus. D-set behavior also depends on the emulator's CPU decimal implementation,
which is not a physical measurement.

Interrupts:

- The service does not mask interrupts.
- All authentic calls enter with I clear, and most take IRQs mid-service.
- An interrupt changes neither the service's port sequence nor its register and status results.
  This assumes the game's own handler does not use the LCD ports, which held in the corpus.

Practical note: a cartridge address read immediately before return, such as `$A0BE` or `$794C`
depending on the title, is the CPU's RTS dummy read at the pulled return address. It is not a
service input.

#### Validation

- **Authentic corpus:**
  - Coverage: the four standard 1,000-frame input campaigns (no input, long Start, menu actions,
    and controller cycle) across all 62 cartridges and both BIOS revisions, 496 runs.
  - At every `$F01B` entry, an I-masked copy of the machine was replayed and compared with the model.
  - Calls and titles: 242 calls, 121 per BIOS, in 23 titles.
  - Results: zero port, register, status, RAM, peripheral, or clock mismatches.
  - Stream properties: all streams came from cartridge ROM. The maximum stream used 334 pairs, 800
    run bytes, 25 row commands, 2 Y wraps, and 395 crossing reads.
  - Two-wrap streams appear in Nightmare of Santa Claus and Treasure Hunter.
  - No authentic call produced a row-addition overflow or entered with D set.
- **Unmasked replay:**
  - Coverage: the 23 caller titles under the same campaigns.
  - Results: all 242 calls entered with I clear, 224 spanned at least one IRQ or NMI, and all
    returned. Every call had zero port, register, or status mismatches.
  - Timing: extra elapsed time was 0 to 1,628 master clocks, consistent with handler execution
    alone.
- **Synthetic streams:**
  - Method: the checker snapshots Baseball's first entry and replays caller-style streams through
    the authentic BIOS under both revisions.
  - Coverage:
    - 400 random RAM streams;
    - 200 RAM streams with random entry A, X, Y, and P (D clear) and random `$015`;
    - 120 private-copy ROM streams with up to 4 Y wraps and 1,244 crossing reads;
    - 120 `$015` values with bits 1-3 set;
    - 120 D-set entries.
  - Edge cases: these cases include count `$00`, escape-only rows, offset `$FF`, row wrap, and
    overflowing offsets.
  - Results: every case matches under both BIOS revisions.

#### Corrections to earlier `$F01B` findings

- The earlier formula mapping `$015` to final LCD flags was not a BIOS transformation. The BIOS
  writes `$015` verbatim to register 1. The formula was the earlier probe's re-encoding of the
  emulator's decoded register-1 fields. Bits 1-3 had no observed effect because the emulator does
  not model them, not because the BIOS discards them.
- The "sparse" bit-6 coverage was LCD increment-by-row mode applied to the same port sequence. It
  was not a separate BIOS addressing mode.
- The common `$1CC0-$1FDF` region is the fixed 25-row clear of rows `$E6-$FE`.
- Cosmic Fighter's extent to `$1FF3`, and caller-dependent final VRAM pointers, come from stream
  content. One example is an offset selecting row `$FF`.
- The `$000`/`$001` XOR results follow from pointer semantics. Shifting the pointer redirects
  decoding into unrelated bytes, which explains the large and caller-dependent changes in clocks
  and registers.
- The earlier status formula `(P_in & $0C) | $23` is the V-clear case of the full formula.
- The format, source mapping, return-Y rule, and timing previously listed as unresolved are
  resolved above.
- Earlier counts of 34 calls in 12 titles came from a narrower no-input call inventory. The full
  campaign corpus contains 242 calls in 23 titles, including Incantational Couple.

#### Limits

- D-set behavior inherits the emulator's NMOS-style decimal arithmetic and is outside every
  observed caller.
- Behavior when a stream never terminates is not part of the contract.
- The fixed-window campaigns do not prove that other titles never call `$F01B`.
- Synthetic ROM streams were written only into the checker's private in-memory copy.

#### Catalog audit of `$F01B` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle schedule repeated during frames 1,001–2,000. All 124 baseline runs completed
without unsupported opcodes and registered pressed controller reads. The trace observed 100
completed calls across 50 BIOS/cartridge pairs, with none open at the cutoff.

The primary service effect is its plane-0 clear and row/run VRAM output. The tracer recorded 80,040
VRAM writes and 20,894 first CPU reads of those bytes before overwrite; no LCD scan read occurred
before overwrite in this campaign. Returned A was never first-read before rewrite; X and Y were
first-read in 14 and 18 calls, C in 2, and V in 32. Inverting A/C/Z/N/V together, X/Y together, the
service-written `$001/$01A` bytes, or the final LCD address/plane/increment state changed none of the
50 caller-pair replays. Those return values, pointer/scratch residue and final LCD state are secondary
for this campaign. D/I preservation and stack balance remain primary service requirements.

The perturbed replays covered 2,000 frames and compared executed PCs, frame clocks, video, VRAM,
non-stack RAM, AY registers and audio. No link traffic was supplied. This classification is bounded
to the observed catalog and controller-cycle schedule.

### Caller-supplied two-plane graphics service: `$F01E`

The historical observations in this section are extended by the executable contract below.

The 1,000-frame slot inventory records 110 `$F01E` entries per BIOS across 19 titles. The paired
balanced-call corpus contains 216 calls, 108 per BIOS across 18 titles. All reported fields match
between revisions. A returns `$FE`, X returns `$FF`, and S is preserved in every completed call;
Y varies across callers. Calls report 0-7,984 VRAM writes, with LCD writes exactly
`5 * (VRAM writes / 4) + 1`. Since 212 of the 216 completed calls span IRQs, these aggregate counts
and elapsed times include callback work.

Controlled first-call probes in Famous 7, Time Warrior, Volcano Panic, and Robin Hood set I to
isolate the service and were paired across both BIOS revisions. The measured service time varies
from 52,184 clocks in Famous 7 to 453,760 in Time Warrior, consistent with work driven by caller
data rather than a fixed-cost helper. The isolated probes had no AY, mapper, UART, IRQ, or NMI
effects. Separate A, X, and Y perturbations in Famous 7 and Time Warrior did not change their
measured graphics output or ROM-read profile. In these two contexts, Y's return value was also
independent of the tested entry Y; its result differs by context, so no general return rule is
established.

The access maps in Time Warrior, Volcano Panic, and Robin Hood read `$000-$001`, `$006-$009`, and
`$015`; the first pair is also rewritten, while `$006-$009` and `$015` are preserved. In Time Warrior,
one-bit XORs to `$000-$001` change the ROM-read coverage and operation. XORing bit 0 of `$000`
specifically produces a 144-clock return with no VRAM writes, while changing `$001` selects a
different read/output profile. These tests were consistent with `$000-$001` supplying a ROM-side
control or descriptor address, but did not establish its format.

In Time Warrior, `$006-$007` and `$008-$009` act as separate 16-bit source bases for the two VRAM
planes. One-bit XORs to either byte of the first pair changed the streamed output hash for plane 0
only; XORs to either byte of the second pair changed plane 1 only. Each change preserved the tested
write count and coverage while shifting the corresponding ROM-read coverage. Output bytes were
streamed directly into per-plane hashes and counts; no graphics payload was retained.

`$015` is an active LCD-control input in the tested contexts: XORing its low bit changes the final
LCD flags from `$03` to `$23` in both Famous 7 and Time Warrior, without changing their VRAM output
hashes or write counts. The bit's physical-hardware meaning remains unmeasured. At this stage the
exact control-stream grammar, source units and record layout, return-Y rule, and status-flag
contract were not yet established.
Controlled whole-RAM hashes differed between BIOS revisions in the four probed titles despite
matching access maps and measured operation fields. The paired-snapshot follow-up below localizes
those differences to pre-existing, unchanged stack bytes. These are emulator observations, not
physical-hardware measurements.

#### Cross-corpus source-byte perturbations

The four existing 1,000-frame campaign reports identify `$F01E` calls in 24 titles. For each title,
the earliest campaign with calls under both BIOS revisions supplied the first authentic call
context. I-masked baselines and independent XOR-1 perturbations to `$006`, `$007`, `$008`, and
`$009` produced 240 probes, all of which returned.

Each tested byte was read before being written in all 48 title/BIOS contexts and was never written.
Perturbing `$006` or `$007` changed the plane-0 output hash in 46 contexts and never changed the
plane-1 hash. Perturbing `$008` or `$009` changed the plane-1 output hash in 46 contexts and never
changed the plane-0 hash. No perturbation changed either plane's address coverage or the VRAM/LCD
write counts, and returned registers were unchanged. The address-sequence summary changed in 46
contexts for each byte. Timing changed in 42 contexts for `$006` (deltas -8 to +36 master clocks)
and 40 for `$008` (deltas -10 to +36); `$007` and `$009` did not change timing.

Baseline and perturbed checked output signatures, per-plane hashes and coverage, RAM access maps,
and captured ROM-address sequence summaries agreed between BIOS revisions in all 24 title pairs.
Whole-RAM hashes and changed-byte summaries were excluded from those comparisons. Two of the 48
sequence comparisons per byte involved a trace over the diagnostic capture limit, so full sequence
equality is not claimed for those comparisons. The results support `$006-$007` as plane-0 source
inputs and `$008-$009` as plane-1 source inputs across this caller set, but did not establish the
exact address transform or stream grammar. VRAM bytes were hashed as they streamed from the
diagnostic and were not retained. These are emulator observations, not hardware measurements.

#### Cross-corpus `$000-$001` perturbations

The same 24 first-call contexts were probed with I set using a baseline and independent XOR-1
perturbations to `$000` and `$001` (144 probes total). All returned. Each byte was read before
being written and was rewritten by the service in all 48 title/BIOS contexts.

Both perturbations changed the address-sequence summary and timing in all 48 contexts. XORing
`$000` changed both plane hashes and both planes' coverage in 44 contexts, changed write counts in
32, and changed the returned register signature in all 48. Its timing deltas ranged from -453,616
to +1,084 master clocks. XORing `$001` changed both plane hashes, both coverages, and write counts
in all 48 contexts; the returned register signature changed in 28. Its timing deltas ranged from
-412,844 to +47,848,702 master clocks. These are deliberately perturbed inputs, not normal-call
timing bounds.

Baseline checked outputs and address-sequence summaries agreed between BIOS revisions in all 24
title pairs. Perturbed `$000` comparisons agreed in all 24 pairs; `$001` comparisons agreed in 23.
Whole-RAM hashes and changed-byte summaries were excluded. Two of the 48 `$000` sequence
comparisons and 14 of the 48 `$001` comparisons involved a trace over the diagnostic capture limit;
full address-sequence equality is not claimed for those comparisons. Both bytes are behaviorally
influential and rewritten, but these low-bit tests did not establish whether they encoded a pointer,
descriptor, or mutable parser state.

#### `$F01E` executable contract

For terminating streams whose reads use ordinary memory and do not alias mutable scratch or stack,
the diagnostic-only `gamatebiosf01e` model specifies the observed service as follows. Its grammar
is related to `$F018`, but each selector here represents exactly one column and has no count byte.

Inputs and stream:

- `$000-$001` is the little-endian stream pointer; `$006-$007` and `$008-$009` are the first- and
  second-pass tile bases. `$015` is the cached LCD control byte. Entry A, X, Y, and C do not affect
  graphics output.
- A row begins with a row selector followed by zero or more tile selectors and `$FF`. The next byte
  begins another row; `$FE` in row-selector position terminates the stream. `$FF` is a valid row
  selector, and `$FE` is a valid tile selector.
- A zero tile selector advances the column by one without writing a tile. Any other selector `t`
  emits eight bytes read from `base + 8*t` through `base + 8*t + 7`, with 16-bit wrapping.
  The stream and selected graphics are read again during the second pass.
- Cartridge reads follow stream and tile order, including indexed page-crossing dummy reads.
  An additional read at the pulled return address is the CPU's RTS dummy read, not stream data.

LCD port sequence:

1. Write `$015 | $40` to LCD register 1, forcing increment-by-row mode.
2. Process the entire stream using the first tile base, then restart it using the second. At each
   row, start the eight-bit column at `$00` for the first pass or `$80` for the second.
3. For each nonzero tile selector, write register 4 = column, register 5 = `(row << 3) & $FF`,
   then the eight source bytes to register 7. Increment the column modulo 256 after each tile.
   A zero selector advances the column without issuing LCD writes.

Register-4 bit 7 normally selects the plane, but the service does not clip columns: exceeding
`$7F` can change the selected plane. With D set, the zero-selector column addition uses NMOS
decimal arithmetic; ordinary output-column increments are binary.

Returns and side effects:

- A=`$FE`; Y is the low byte of the terminator's stream index; S is restored. X=`$FF` if any
  nonzero tile was emitted, otherwise entry X is retained.
- `$000` is preserved, and `$001` becomes the entry high byte plus `terminator_index >> 8`, modulo
  256. Both bytes are written even for immediate termination.
- If any row exists, `$018` and `$019` contain the final second-pass column and row selector.
- If any tile selector exists, `$002-$003` contains the second tile base with its high byte
  incremented by `last_selector >> 5`, `$01A` is `(last_selector << 3) & $FF`, and `$01B` is
  one for a zero selector or zero for a nonzero selector. Unwritten bytes retain their entry values.
- No other non-stack RAM writes were observed. The maximum measured masked stack depth was six
  bytes below entry S. No AY or bank-register writes or UART clocks were observed; UART transmit
  state and scroll registers were preserved.

Status, using the emulator's stored status-byte representation:

`P_out = (P_in & $1C) | $23 | V`

I and D are preserved, N is clear, and Z and C are set. Bit 4 is the emulator's stored,
non-physical B bit. V begins with entry V and updates in stream order over both passes:

- A zero selector sets V to the NMOS signed-overflow result of adding one to the current column
  with carry clear. D selects decimal addition and its NMOS overflow behavior.
- A selector of `$20` or greater clears V. A nonzero selector below `$20` and a row without
  selectors leave V unchanged.

Timing in master clocks without interrupts:

```text
144 + 260*rows + 392*selectors + 64*sum(selector >> 5)
    + 660*opaque_columns + 4*stream_crossings + 16*stream_wraps
    + 2*tile_crossing_reads
```

Rows, selectors and the selector sum count the stream once, not once per pass. `opaque_columns`
is the number of nonzero selectors. `stream_wraps = terminator_index >> 8`. `stream_crossings`
counts stream indexes `i` through the terminator for which
`(pointer & $FF) + (i & $FF) > $FF`. `tile_crossing_reads` counts individual tile-byte reads
across both passes for which `(base & $FF) + ((selector << 3) & $FF) + j > $FF`, with `j` from
0 through 7. Neither D nor `$015` changes these clock terms.

#### `$F01E` validation and limits

- The four standard 1,000-frame campaigns covered all 62 cartridges under both BIOSes. The 808
  calls, 404 per BIOS in 25 titles, all matched the masked model for ordered cartridge addresses,
  LCD port values, return registers and status, non-stack RAM writes, selected peripheral state,
  and elapsed clocks. None entered with D set. The four earlier no-input title/BIOS jobs were
  included without rerunning them.
- All 808 original-interrupt-state replays matched port and return-state checks; 736 spanned an
  IRQ or NMI. Elapsed time was nonnegative relative to the masked model, and calls without an
  interrupt had identical timing.
- Both BIOSes passed 838 synthetic boundary cases, including zero-page, ordinary RAM, and BIOS
  tile sources; 1,280 entry-status cases; 1,024 transparent column/decimal/overflow cases; and
  1,200 seeded varied streams in Time Warrior.
- Paired first-call snapshots in Famous 7, Time Warrior, Volcano Panic, and Robin Hood differed
  only in one or two stack bytes before the call. Those bytes remained unchanged, and the calls
  introduced no new RAM differences, explaining the earlier whole-RAM hash discrepancies in
  these four contexts. No stack contents were published.
- The checker excludes side-effectful I/O and mutable scratch or stack aliases as sources.
  Unterminated streams and interrupt handlers that modify the source, scratch, or LCD ports
  are outside the tested contract.

#### Replacement timing-shape follow-up

The timing follow-up compares the synthetic streams and model above with both UMC/NCR and Bit.
The revised SWK parser keeps the pass marker on the stack, restores the selector-group timing cost, and uses
the same index-advance path for ordinary selectors and index wraps. It does not introduce a new
caller-RAM scratch byte.

- In 838 boundary/layout, 1,280 entry-status and 1,024 transparent/decimal/overflow cases, SWK
  matched the model's LCD values, ordered cartridge addresses, full return registers/status,
  checked RAM and peripherals, with a constant **+34 master clocks**. Both authentic BIOSes
  matched the model and its timing in the same matrices. Stack contents and final `$18-$1B` are
  not compared by this diagnostic.
- The prototype suite checks every selector, crossing penalties, both stream-wrap positions, and
  all 256 return stack pointers. It also checks that `$1E` remains unchanged.
- In separate 1,000-frame no-input executions of Time Warrior, Famous 7, Volcano Panic and Robin
  Hood, each BIOS reached 78 calls in total. Masked replays had zero modeled timing residual under
  either authentic BIOS and +34 on every SWK call. SWK matched the checked port, cartridge-read,
  return-register/status, RAM and peripheral results. All 78 SWK live-entry replays spanned an
  interrupt and passed the checker's port and return-state checks; this does not establish exact
  live elapsed time or interrupt phase.
- Before this change, the 36 Time Warrior calls in a separate SWK execution were **5,850-16,134
  clocks short** in masked replay. The old 314,334 versus 324,556-clock observation was an earlier
  sampled context, not a current result or a matched-snapshot comparison with this run.
- In separate 1,000-frame Time Warrior runs, video hashes matching either authentic BIOS rose
  from 355 to 599 frames without input and from 481 to 572 with controller-cycle input. VRAM
  matches remained 0 and 289 frames respectively. This comparison excludes audio samples,
  AY phase and master-clock equality, and does not establish full gameplay equivalence.
- A trial matching the fixed term used an extra `$1E` output scratch byte; it was rejected because
  its liveness for `$F01E` callers has not been established. The retained +34-clock overhead,
  LCD/ROM event timestamps and cross-bus order, stack footprint, mutable aliases, and arbitrary
  callback/NMI interference remain open. The masked stack-depth maximum in these four SWK title
  runs was four bytes below entry S, versus six for the authentic runs.
- The full four-test CTest suite passed. The neighboring `$F018` 1,373-case boundary and
  1,280-case entry-status matrices also passed. These are bounded emulator observations, not
  physical measurements or proof of complete gameplay equivalence.

- `$F01E` fixed-overhead phase probe (rejected local experiment):

    - A diagnostic-only synthetic stream compared LCD/source events for immediate termination,
      one transparent selector, and one opaque selector. The measured behavior confirms that
      the +34-clock residual is constant wrapper work rather than selector/data cadence.
      For immediate termination, UMC's first/second terminator reads are at 52/108 and return
      is 144; SWK is 50/120 and returns at 178. The two local deltas are therefore a 70-clock
      versus 56-clock first-pass transition and 58-clock versus 36-clock second-pass return.
    - For the transparent one-row stream, UMC returns at 796 and SWK at 830 while ordered ROM
      reads and LCD values remain identical. Opaque streams show the same 34-clock endpoint
      residual with their eight-byte source cadence otherwise intact. This rules out tile
      selector-group arithmetic, source-byte costs and LCD write costs as the origin of the
      fixed overhead.
    - The remaining excess is in the two-pass wrapper: the pass marker and original `$001`
      pointer high are pushed, recovered with stack inspection during rows/tiles, then popped
      at termination. Removing branch-local work only shortened part of the first transition
      while leaving 11 CPU cycles around final marker removal and status-preserving return.
      Replacing marker/bit-stack behavior would require a new persistent scratch value or
      self-modifying firmware state; the corpus has not established such storage as safe.
    - A corrected 1,000-frame `$1E/$1F` ownership audit covered 110 completed `$F01E` calls
      across the local cartridge collection and excluded BIOS-internal accesses by instruction
      owner. No cartridge code accessed either byte while `$F01E` was active, and no audited
      post-return path read either byte before the observation window ended. The same audit saw
      108 post-call writes of `$001` and no post-call read. This is bounded liveness evidence for
      the sampled calls, not permission to change the final authentic scratch value or arbitrary
      interrupted callbacks.
    - A minimal black-box stack trace used an empty synthetic stream: UMC returned in 404 master
      clocks and SWK in 438. UMC pushed the original stream-low and stream-high bytes at clocks
      12 and 24, then pulled both around the pass boundary; SWK instead pushed stream-high and a
      zero marker at clocks 30 and 40, popped them, pushed marker `$02`, and removed it at final
      return. This confirms that the exact fixed-cost boundary is bookkeeping, not the row,
      selector or tile-source path.
    - Replacing the row's stack-inspection sequence with `PLA/PHA` preserved output and state but
      changed the per-row coefficient: an ordinary one-row case became 16 clocks faster than
      UMC rather than just removing the fixed 34 clocks, and long streams accumulated large
      underflow. It was rejected.
    - A direct `$1F` pass-marker trial kept the 4 KiB service layout only by compacting the
      wrapper. Without preserving the entry byte it changed final `$1F`, return status in
      multi-column cases and non-constant timing; preserving the byte restored the state checks
      but retained the fixed residual after the added setup/restoration work and needed extra
      image space. Neither form was retained.
    - No F01E firmware candidate is retained. A correction must remove the fixed wrapper
      cost without changing the 144-clock empty-stream boundary, ordered stream/tile reads,
      two-pass marker behavior, final A/X/Y/P, stack balance or mutable caller scratch.
      The existing +34 result remains preferable to a partial timing shape improvement.

#### `$F01E` same-page terminator dispatch

- Local experiment, with UMC as a black-box reference: placing the existing stack-based terminator
  handler in an already reserved code gap permits a same-page conditional branch instead of a
  branch-over-jump on both terminators. The two middle F027 record-copy steps move to the
  vacated handler space without changing their instructions or the IRQ and later segment addresses.
  The row-marker conversion uses shifts instead of a page-crossing branch, and the zero known
  from the selector-group loop clears `$1B`; both preserve the measured per-row and per-selector
  costs. No caller RAM scratch is added.
- An earlier placement after the tile loop crossed a page and saved only four clocks. The first
  marker-conversion trial also used only one shift before rotation, losing the second-plane column
  bit and failing LCD values. Both were corrected before retaining this version.
- The masked residual drops from +34 to **+26 master clocks** for all 838 boundary, 1,280
  entry-status, and 1,024 transparent/decimal/overflow cases, including wrapped streams. All
  checked port values, cartridge-read order, registers/status, RAM and peripheral results match
  the model. The same residual holds for all 78 masked calls reached in 1,000-frame no-input runs
  of Time Warrior, Famous 7, Volcano Panic and Robin Hood; all 78 live-entry checks span interrupts
  and pass their output and return-state checks. The prototype regression covers all selectors
  and all 256 stack-pointer values, and verifies that `$1E/$1F` remain unchanged. The earlier image
  fails its new timing assertion.
- Identical-entry F027 replay of Brick Blaster covered 142 calls, masked and live: all 284
  variants matched the previous SWK image in duration, LCD event values and timestamps, frame and
  accumulation hashes, VRAM and checked return state. The adjacent `$F018` 1,373-case boundary
  and 1,280-case status matrices and all four CTest tests passed. The BIOS remains 4 KiB.
- UMC-relative, identical-entry F01E replay across the same four titles compared 156 masked/live
  variants. Frame equality improved in two variants and LCD accumulation equality in five; neither
  measure lost equality in the other sampled variants. Ordered LCD values matched in all cases.
  Time Warrior's first live call remains +26 clocks, with event offsets from -24 to +306 clocks;
  this is not full event-phase alignment. The reusable `gamatebiosf01eimpact` diagnostic retains
  the replay method; the existing `gamatebiosf027impact` uses the same implementation.
- In independent 1,000-frame no-input runs of those four titles, video matches against UMC were
  unchanged. Time Warrior's per-frame audio matches changed from 359 to 357; all ten lost matches
  had different per-frame sample counts, while eight were gained. Its continuous audio stream also
  changed: with a 19-stereo-sample offset inferred from the first-frame counts, 11 channel samples
  gained exact UMC equality and 18 lost it, out of 1,577,432 compared; total absolute sample error
  decreased. This offset is an approximation, not proof of identical sample phase.
  These finite comparisons do not establish an overall audio improvement or rule out gameplay or
  callback regressions. Intermediate flags and instruction/IRQ boundaries changed, and arbitrary
  callback mutation, NMI interference, aliases and physical-hardware behavior remain unverified.
- Additional 1,000-frame no-input baseline/candidate boots covered 32, 64, 128, 256 and 512 KiB
  cartridges and the 4-in-1 mapper. Five reports were identical; GP Race retained its displayed
  final video/audio hashes, RAM/VRAM hashes and activity counts but differed in final PC and AY
  active-sample counts. This is a bounded diagnostic comparison, not a full collection sweep.

#### `$F01E` pass-marker and dispatch experiments

- Two further local candidates used UMC and Bit BIOSes as black-box references. Changing the
  second stack marker from `$02` to `$FE` eliminated a final reload and reduced the masked
  residual to +22 master clocks. Inlining terminator dispatch reduced it further to +18; this
  also relocated the `$F018` add-four helper and adjusted row timing. Both candidates retained
  the two-pass output and timing shape in the tested uninterrupted cases; neither was retained.
- A synthetic cartridge callback that changes A, X and Y exposed a correctness tradeoff missed
  by uninterrupted checks. For each authentic BIOS, four stream shapes were tested at 2-clock
  IRQ-deadline increments, with 2,400 cases each with and without the callback. Relative to the
  previous SWK image, neither candidate lost an existing match without the callback. With it
  enabled, the +22 candidate lost eight previously matching cases and the +18 candidate lost
  eleven, even though both gained more matches than they lost in this grid. Some losses changed
  VRAM bytes; another changed returned X. This is a bounded synthetic comparison, not proof of
  behavior for arbitrary callbacks or IRQ phases.
- For the +18 candidate, 78 identical-entry calls each against UMC and Bit were replayed with
  IRQs both masked and live. Per BIOS, one variant gained frame equality and seven gained LCD
  accumulation equality, with no losses in either measure; checked event values, VRAM and return
  state matched. The 838 boundary, 1,280 status and 1,024 transparent/decimal/overflow cases
  retained their checked behavior with +18 masked timing. Adjacent `$F018` matrices and 142
  Brick Blaster `$F027` calls were also compared without an observed regression.
- Eight 1,000-frame, no-input SWK baseline/candidate boots covered 32 through 512 KiB cartridges
  and the 4-in-1 mapper. Final video and VRAM hashes matched in all eight; four final audio hashes
  and six final PCs differed, and two final RAM hashes differed. This does not establish gameplay
  or general audio equivalence. The new synthetic IRQ callback tests preserve three of the
  authentic-reference matches and fail against the rejected candidates. The firmware remains
  unchanged at the +26-clock residual while a safer reduction is investigated.

#### `$F01E` post-return consumer audit

- A reusable `gamatebiosf01econsumers` diagnostic now separates authentic return residue from
  demonstrated cartridge requirements. It runs each authentic call to its matching return,
  traces cartridge reads of `$000-$003` and `$018-$01B` until the next `$F01E` entry or 60 frame
  boundaries, and forks selected returns for independent A, X, Y, status-bit and RAM perturbations.
  The deliberately perturbed field is normalized before serialized-state comparison so unchanged
  residue alone does not count as consumption.
- The direct trace covered 442 completed calls across all 62 cartridges, both authentic BIOSes,
  and the 1,000-frame no-input and controller-cycle schedules. Every call wrote each of
  `$000-$003` and `$018-$01B`. No cartridge instruction read any of those bytes before an
  intervening write in the traced window. This includes and strengthens the earlier narrower
  `$001`, `$1E` and `$1F` ownership observations; it remains a finite execution result rather than
  a universal clobber guarantee.
- The perturbation audit sampled up to three returns per cartridge/BIOS/schedule case, totaling
  160 returns with a 60-frame horizon. A, N, Z and C produced no framebuffer or serialized-state
  difference after normalizing the perturbed field. The eight tested RAM bytes likewise produced
  no downstream difference. X, Y and V are actual compatibility outputs: X affected 14 samples,
  Y affected 12 and V affected 10. The effects occurred in One Million Whys and Riddle of the
  Ancient Tomb under both schedules and BIOSes; Fortune 'n Luck also consumed Y without input.
  D affected all 160 samples and I affected 148 because changing preserved CPU mode directly
  changes arithmetic or interrupt execution; they are machine context, not disposable residue.
- Compatibility policy from this bounded audit: retain X, Y, V, D and I. A, N, Z, C and final
  `$000-$003`/`$018-$01B` values are not demonstrated caller requirements in the tested paths.
  Authentic values remain part of the descriptive hardware contract, but replacement-firmware
  tests may relax them only when the corresponding write or residue is not otherwise observable.
  Callback/NMI observation during the call, longer horizons and unexercised game paths remain open.
  In particular, removing the final `CMP #$FE` would preserve A, X, Y, C, V, D and I while changing
  only N/Z and shortening every uninterrupted call by four master clocks; its IRQ-boundary and
  corpus effects are evaluated below.

#### `$F01E` return epilogue timing correction

- The replacement epilogue no longer executes its final `CMP #$FE`. The preceding terminator
  comparison already sets C; `LDA #$FE` preserves C, V, D and I and sets the required A while
  changing N/Z to the unused values identified by the consumer audit. The stack, X/Y, graphics,
  RAM accesses and all earlier instruction boundaries are unchanged. This is a replacement
  compatibility policy, not a claim about authentic firmware status flags.
- The masked residual is +22 instead of +26 master clocks in all 36 Time Warrior calls in a
  1,000-frame run; its ordered ROM and LCD values, checked RAM, retained registers/status and
  peripheral results matched. The synthetic prototype suite, including its three IRQ callback
  cases, and all five CTest targets passed. This is a narrower change than the rejected `$FE`
  pass-marker candidate, whose callback regressions involved changed intermediate execution.
- A 1,000-frame no-input paired comparison covered all 62 local cartridges against UMC, comparing
  the previous and revised SWK firmware. Summed matching LCD frames improved from 54,797 to
  54,818 (+21); matching VRAM frames improved from 54,915 to 54,926 (+11). Gains and losses both
  occurred: Volcano Panic gained 4/8 LCD/VRAM matching frames, Mars Voyage 10/5 and QuizFighter
  8/5; Insect War lost 4/8, Mighty Boxer 1/4, and GP Race lost three LCD matches while gaining
  one VRAM match. The largest per-title losses are smaller than the aggregate gains. These are
  frame equality counts, not proof of complete gameplay or audio equivalence. The same paired
  runs also compared the 1,000-frame controller-cycle schedule across all 62 cartridges: LCD
  matches rose from 58,781 to 58,796 (+15), and VRAM matches rose from 58,981 to 58,986 (+5).
  The two Bomb Blaster variants each lost three LCD and three VRAM matches under this schedule;
  these losses are included in the net figures. Exhaustive IRQ deadlines and NMI remain open.

#### `$F01E` further return and wrapper trials

- A local candidate removed the remaining `LDA #$FE` from the return epilogue, leaving the
  second-pass stack marker in A. The uninterrupted Time Warrior calls retained checked graphics,
  ROM order, RAM, X/Y and status policy with a constant +18-clock residual; the prototype suite,
  including its three IRQ callback cases, passed. The 62-cartridge, 1,000-frame paired comparison
  against the retained +22 image nevertheless regressed: no-input LCD/VRAM matching frames went
  from 54,818/54,926 to 54,815/54,918, and controller-cycle matches went from 58,796/58,986 to
  58,789/58,980. Mars Voyage lost 10/5 and Insect War lost 6/3 no-input LCD/VRAM matches, even
  though QuizFighter gained nine LCD matches. This version was rejected under the net-gain rule.
- A second local trial held the original stream page in `$1E` rather than below the pass marker
  on the stack. The earlier bounded `$1E/$1F` ownership audit permits testing that scratch
  location, but does not establish arbitrary callback safety. The current prototype still measured
  +22 clocks in its uninterrupted timing cases despite the estimated one-cycle pass-transition
  saving, and its IRQ callback return-state check failed. The reason the saving did not appear
  in the endpoint timing was not isolated. Shortening the adjacent reserved helper gap by one
  byte still left the +22 timing assertion passing and the callback check failing. Both variants
  were restored. Neither experiment changes the retained +22 firmware.
- A larger wrapper redesign remains the next plausible route to zero: it must account for both
  pass transitions, stack and callback state, branch-page placement, and the per-row/tile timing
  coefficients together. Removing a final instruction alone does not meet the corpus criterion.

#### `$F01E` pass-transition and pass-state follow-up

- Replaying the saved-page-in-`$1E` variant with the diagnostic checker established the expected
  **+20-clock** uninterrupted residual across all 36 Time Warrior calls. The earlier prototype
  suite's apparent +22 result was a test-setup discrepancy; it is superseded by the measured
  replay. Its checked graphics, ordered ROM reads, retained registers and peripherals matched,
  while the standard RAM checker correctly flagged the newly written `$1E` scratch byte.
- The synthetic transparent-selector callback case at an IRQ deadline of 560 master clocks
  returned X=`$55` instead of callback X=`$44` with the direct `$1E` trial. Reversing the
  terminator branch polarity shifted one CPU cycle from the first-pass transition to the final
  return and restored this callback case while keeping the +20 endpoint. All 838 boundary,
  1,280 status and 1,024 transparent/flag synthetic cases then matched checked outputs with a
  uniform +20 residual; all 36 Time Warrior masked and live checks passed under the adjusted
  scratch policy.
- A paired 62-cartridge, 1,000-frame comparison of this branch-reordered +20 variant against
  the retained +22 image showed net regressions: no-input LCD/VRAM matches changed from
  54,818/54,926 to 54,814/54,921, and controller-cycle matches changed from 58,796/58,986
  to 58,792/58,979. Devil Castle lost four VRAM matches, and Mars Voyage lost three LCD and
  three VRAM matches in the no-input schedule. The variant is rejected despite its service-level
  timing and callback gains; the original stack/high-page path and checks were restored.
- A separate pass-state prototype used `$1E` for the saved stream page and `$1F` for the plane
  marker, with padding to retain the measured per-row and per-selector costs. Its handler no
  longer fit the fixed local gap; extending that gap by two bytes and shortening the adjacent
  helper gap by two made it assemble, but the final 4 KiB link failed with a 27-byte overflow in
  the later `SMALL_REDRAW` segment. It was not run or retained. A full redesign must first recover
  space and then revalidate F018/F027 and IRQ phase, because this firmware layout couples their
  addresses to F01E's placement.
- These are local emulator and synthetic experiments against UMC as a black-box reference. No
  authentic implementation code or payload was examined or retained. The main new constraint is
  that saving a cycle at the first pass can move a callback's X restoration boundary; transferring
  that cycle to the final return repairs the tested callback but still worsens aggregate frame
  equality. A route to zero needs both a new state layout and a deliberately calibrated internal
  event phase, not only a shorter endpoint.

#### `$F01E` redesign space preparation

- The independent firmware now shares the `BIT CORPORATION` suffix of its cartridge identity
  string with the protection handshake. This frees 15 bytes for the unchanged `$F018` add-four
  helper, which formerly occupied the same-page gap immediately before the `$F01E` body. The gap
  is now available for a new pass wrapper, and a linker assertion keeps its end in the terminator
  branch's page. Another assertion keeps the indexed protection-string reads within one page.
  Existing segment and service-body addresses are unchanged; the helper's instructions and their
  execution time are unchanged. Firmware bytes in the old string location are no longer the same,
  so arbitrary callers using those internal bytes as graphics remain outside this validation.
- This is preparation, not a new `$F01E` implementation: its masked residual remains **+22 master
  clocks**. The previously attempted pass-state design overflowed by 27 bytes; the recovered
  15-byte contiguous gap does not by itself establish that the design will fit, nor that it will
  preserve callbacks or improve frame equality. Its location and helper relocation also leave
  IRQ/NMI return-address observations and arbitrary callback behavior open.
- All five CTest targets passed, including synthetic boot timing and `$F01E` callback cases.
  `$F01E` boundary, entry-status and transparent/decimal/overflow matrices retained +22 clocks
  and matching checked outputs in 838, 1,280 and 1,024 cases respectively. The relocated `$F018`
  helper passed its 1,373 boundary and 1,280 entry-status cases.
- Old/new SWK controller-cycle comparisons ran 1,000 frames each in Time Warrior, Volcano Panic,
  Brick Blaster and the 4-in-1 cartridge. All 1,000 LCD and VRAM frames matched in each game.
  These comparisons exclude audio samples, AY phase, and absolute clock equality. The synthetic
  replay used the Time Warrior and Brick Blaster contexts.

#### `$F01E` zero-delta pass-state redesign

- The replacement service now stores the entry stream page and a pass sentinel in `$01E-$01F`
  instead of keeping its high page and marker on the CPU stack. Terminator dispatch is inline,
  and the final `RTS` shares a reclaimed same-page gap with the relocated F027 record-copy
  helper. The parser uses Y for stream/tile indexing, preserving X across transparent selectors
  and reserving `X=$FF` for opaque output. Timing-only work is placed after row and selector state
  has been restored so the established coefficients remain exact without overwriting callback X.
- The F01E independent model now reports **zero master-clock residual** for all 838 boundary,
  1,280 entry-status and 1,024 transparent/decimal/overflow cases. The prototype's exact empty,
  crossing, wrapping, all-selector and stack-pointer cases also use the authentic model term with
  no fixed addition. The model checks ordered ports and cartridge reads, A/X/Y, retained V/D/I,
  checked RAM/peripherals and stack balance; the replacement policy permits N/Z/C differences
  and writes `$01E-$01F` as pass scratch.
- Three synthetic IRQ callback cases span opaque and transparent paths. The redesign preserves
  callback A/X/Y and the retained V/D/I policy while maintaining its exact endpoint and checked
  LCD/VRAM output. A 1,000-frame Time Warrior replay completed all 36 calls with zero masked
  residual, all checked live-entry values matching, and no open mismatch. All 36 live replays span
  an IRQ; this remains a bounded phase result, not general callback/NMI or alias validation.
- F018's relocated helper passed its 1,373 boundary and 1,280 entry-status matrices, and all five
  CTest targets passed. In 1,000-frame UMC comparisons, ordinary LCD/VRAM equality changed:
  Time Warrior from 617/609 to 625/615, Volcano Panic from 926/925 to 962/956, while Brick Blaster
  remained 716/717 and the 4-in-1 remained 675/669. The controlled LCD/VRAM counts likewise rose
  from 984/980 to 993/986 in Time Warrior and from 926/925 to 962/956 in Volcano Panic, with the
  other two titles unchanged. These exclude audio samples, AY phase and absolute master-clock
  equality and do not establish full gameplay or hardware equivalence.

#### Catalog audit of `$F01E` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle schedule repeated during frames 1,001–2,000. All 124 baseline runs completed
without unsupported opcodes and registered pressed controller reads. The trace observed 240
completed calls across 50 BIOS/cartridge pairs, with none open at the cutoff. Each call wrote the
eight candidate output bytes `$000-$003` and `$018-$01B`.

The two-plane VRAM stream is the primary service effect. The trace recorded 663,808 VRAM writes,
23,796 first CPU reads, and 593,547 first LCD scan reads before overwrite. Post-return first reads
occurred for A in 46 calls, X in 102, Y in 98, C in 46, and V in 132; N and Z were not first-read.
The full-catalog mutation runs showed that X alone changes the One Million Whys replay under both
BIOSes. Y alone changed none of the 50 caller pairs in this campaign. Flipping A/C/Z/N/V together,
or each of those five fields individually, changed no caller-pair replay.

The eight-byte RAM mutation changed Riddle of the Ancient Tomb under both BIOSes. The tracer found
one first read of `$01B` per BIOS, and byte-isolated mutation confirmed `$01B` alone caused both
changes; the other seven bytes had no first read before rewrite and their isolated mutations changed
neither replay. Keep `$01B` primary; the remaining `$000-$003/$018-$01A` residue is secondary.

Changing final LCD address, plane and increment together changed eight caller pairs: Famous 7,
Hot Hero, One Million Whys, and QuizFighter under both BIOSes. Isolated mutations attribute all eight
changes to the final increment-by-row mode. Changing final address or plane alone changed none.
Keep the final LCD increment mode primary and address/plane residue secondary.

The earlier 60-frame post-return sample reported Y and V effects in selected callers. The new
2,000-frame controller-cycle replay did not reproduce those effects under independent Y or V
mutation, while it confirmed X. This section records the newer campaign's classification for its
tested schedule; the shorter sample remains historical evidence and does not establish behavior
under this full-window run. D/I preservation and stack balance remain primary service requirements.

All perturbation replays compared executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers
and audio through frame 2,000. No link traffic was supplied. Other input schedules and callback
programs remain outside this catalog classification.

### Plane-0 row-literal stream service: `$F021`

`$F021` is fully defined for every observed calling context and for the synthetic edge classes
listed below. It is the literal-byte sibling of [`$F01B`](#plane-0-row-run-stream-service-f01b):
the LCD preamble, row commands, escape, terminator, pointer handling, return registers, and status
rule are the same, but each data byte is written once instead of being decoded as a value/count
pair. The independent model in `tests/gamatebiosrowstream.c` (service argument `F021`) reproduces
the BIOS's LCD port-write sequence, returned registers and status, RAM side effects, stack use, and
exact elapsed clocks.

#### Contract

Inputs:

- RAM `$000-$001` is a little-endian pointer to the stream. The stream may be in cartridge ROM or
  RAM, and it is read sequentially from `pointer + i`. `$000` is never written.
- RAM `$015` is written verbatim to LCD register 1.
- Entry A, X, Y, and C are ignored. Entry D affects row arithmetic exactly as in `$F01B`; every
  authentic call enters with D clear.

LCD port sequence:

1. Write `$015` to register 1.
2. Clear rows `$E6-$FE`. For each row, write register 5 = row, register 4 = `$00`, then 32 writes of
   `$00` to register 7.
3. Decode the stream:
   - Byte 0 is a row offset. Offset `$FE` terminates the stream.
   - Any other offset selects absolute row `$E6 + offset`, computed with carry clear. The service
     writes register 5 = row, then register 4 = `$00`.
   - Each following byte other than `$FF` is written once to register 7. These bytes may include
     `$FE`.
   - `$FF` is an escape: the next byte is a new absolute row offset, or `$FE` to terminate.

The value `$FF` therefore cannot be written as data. All output goes to plane 0, starting at
column 0 of each selected row. Register-1 bits such as increment-by-row change how the LCD applies
the same port sequence; the BIOS does not alter the sequence.

Returns and side effects:

- Without callback interference, A=`$FE` and X=`$00`. Y is the low byte of the terminator's
  stream index. S is restored.
- `$001` advances by `index >> 8` and is written only when the index wraps.
- No other RAM below `$400` is written outside the stack page. Unlike `$F01B`, `$F021` does not
  write `$01A`.
- The service uses at most 2 stack bytes below its entry S, not counting the caller's return
  address.
- No AY or bank-register writes occur, the UART is not clocked, UART transmit state is unchanged,
  and the scroll registers are not written.

Status:

`P_out = (P_in & $1C) | $23 | V`

V is the signed overflow of the last row addition, computed exactly as in `$F01B`, or the entry V
when the stream has no rows.

Timing in master clocks, with CPU cycles in parentheses:

```text
15362 (7681)
+ 140 (70) * row_commands
+  66 (33) * literal_bytes
+   2 (1)  * crossing_reads
+   8 (4)  * Y_wraps
```

- `literal_bytes` counts bytes written after row commands.
- Crossing reads and Y wraps are defined as in `$F01B`.
- `$015` and decimal mode do not affect timing.
- In the observed cartridge calls, interrupts added only handler time.

Interrupts:

- The service does not mask interrupts, and authentic calls enter with I clear.
- In the observed cartridge calls, whose handlers did not use the LCD ports, interrupts changed
  neither the port sequence nor the returned register and status results. The tested synthetic
  callback can instead leave its X value at return when it interrupts after the clear loop;
  arbitrary callback mutations are not characterized.

#### Validation

- **Authentic corpus:**
  - Coverage: the four standard 1,000-frame input campaigns across all 62 cartridges and both BIOS
    revisions, 496 runs.
  - Calls and titles: 406 calls, 203 per BIOS, in 19 titles.
  - Results: an I-masked replay at every entry had zero port, register, status, RAM, peripheral, or
    clock mismatches.
  - Stream properties: every stream was in cartridge ROM. The largest call used 25 row commands,
    800 literal bytes, 3 Y wraps, and 387 crossing reads. No authentic call entered with D set or
    produced an overflowing row addition.
- **Unmasked replay:**
  - Results: all 406 calls entered with I clear, and 280 spanned interrupts. Every call returned
    with zero port, register, or status mismatches.
  - Timing: interrupts added at most 1,918 master clocks of handler time.
- **Synthetic streams:**
  - Method: the checker snapshots Volcano Panic's first entry and replays streams under both BIOS
    revisions.
  - Coverage:
    - 150 RAM streams with random entry A, X, Y, P (D clear), and `$015`;
    - 150 private-copy ROM streams with up to 4 Y wraps and 1,151 crossing reads;
    - 150 D-set entries.
  - Edge cases: these include escape-only rows, offset `$FF`, literal `$FE`, row wrap, and
    overflowing offsets.
  - Results: every case matches.
- **Earlier inventory:** that inventory listed 14 caller titles. The broader campaigns also find
  `$F021` calls in Baseball, Incantational Couple, Legend of Dragon Knight, Pipemania, and the 4-in-1
  cartridge.

#### Corrections to earlier `$F021` findings

- The `$015` "flag mapping" and bit-6 "sparse addressing pattern" are the same artifacts corrected
  for `$F01B`. The BIOS writes `$015` verbatim to register 1, and bit 6 is LCD increment-by-row mode
  applied to an unchanged sequence.
- The `$000`/`$001` XOR results follow from pointer redirection. An XOR on `$000` moves the start by
  one byte. An XOR on `$001` moves it by a page.
- The common `$1CC0-$1FDF` coverage is the fixed 25-row clear.
- Per-title Y, write counts, and timing follow from stream content through the formula above.
- The previously unresolved source grammar, ROM mapping, return-Y rule, status flags, and timing are
  resolved above.
- Devil Castle's use of both services is explained by their shared preamble and row grammar. They
  are distinct entry points with different data encodings, not aliases.

#### Limits

- D-set behavior lies outside all authentic calls and inherits the emulator's decimal arithmetic.
- Non-terminating streams are not part of the contract.
- The fixed campaigns do not prove that other titles never call `$F021`.

#### Catalog audit of `$F021` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle schedule repeated during frames 1,001–2,000. All 124 baseline runs completed
without unsupported opcodes and registered pressed controller reads. The trace observed 128
completed calls across 38 BIOS/cartridge pairs, with none open at the cutoff.

The primary service effect is the plane-0 clear and literal-row VRAM output. The tracer recorded
102,400 VRAM writes and 11,338 first CPU reads of those bytes before overwrite; no LCD scan read
occurred before overwrite in this campaign. X and Y were first-read in 12 and 10 calls, and V in 70.
Inverting A/C/Z/N/V together, X/Y together, the written `$001` pointer byte, or the final LCD
address/plane/increment state changed none of the 38 caller-pair replays. These register, pointer and
LCD-state return values are secondary for this campaign. D/I preservation and stack balance remain
primary service requirements.

The perturbation replays covered the full 2,000-frame schedule and compared executed PCs, frame
clocks, video, VRAM, non-stack RAM, AY registers and audio. No link traffic was supplied. The
classification is limited to this catalog and controller-cycle schedule.

### Fixed-height tile-run contract: `$F012`

`$F012` draws a horizontal run of eight-row glyph tiles from a descriptor. The contract below is
resolved from emulator observation. It reproduces all 36,518 uninterrupted authentic calls in the
1,000-frame corpus and 293,780 synthetic calls (four title/BIOS runs of 73,445 calls each). No mismatches were
found in cartridge read addresses, VRAM write addresses and planes, VRAM output, registers, status
flags, or exact master-clock duration.

#### Catalog audit of `$F012` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with
the controller-cycle schedule repeated in the second half. All 124 pairs passed. No link traffic
was supplied. Temporary replays compared the executed PC sequence, frame clocks, video, VRAM,
non-stack RAM, AY registers and audio against each BIOS/cartridge baseline. Stack history was
excluded, and perturbed scratch bytes were normalized until rewritten.

The 2,000-frame campaign reached 60,260 completed calls. The display sampled written VRAM after
25,608 calls, while the CPU read it after 1,178. Inverting A/C/Z/N/V together after every return
matched all 96 BIOS/cartridge caller pairs through the end of the run. Inverting X/Y together
changed six pairs, covering Baseball, Famous 7 and Kiki Inland under both BIOSes. Separate Bit
replays attributed the Baseball change to X and the Famous 7 change to Y. Inverting written
scratch and final LCD address/plane/increment together changed ten pairs. Isolated Bit replays
showed increment-mode dependencies in Boom, Devil Castle, Fortress of Fierceness, Kiki Inland and
Pipemania. No post-return first reads of the tracked scratch bytes were observed.

Keep X and Y primary. Track A/C/Z/N/V and the scratch residue as secondary. This 2,000-frame
audit supersedes the earlier 60-frame audit's V compatibility classification. Keep the LCD state
in the contract while the remaining group differences are resolved.

The classifications describe the exercised paths. In-flight scratch, callback
interference, and event timing retain the separate requirements in the detailed contract. Both
BIOSes were executed as black boxes.

#### Calling convention

| Input | Meaning |
| --- | --- |
| RAM `$000-$001` | Little-endian pointer `P` to the descriptor. The descriptor may be in cartridge ROM or work RAM. |
| X | Destination pixel X. Only `X >> 3` is used; the low three bits have no effect. |
| Y | Destination pixel row of the first glyph row. |
| A | Ignored. |
| RAM `$015` | Cached LCD-control byte. Each tile writes `$015 | $40` (row-increment mode) to the LCD control register; the value is retained after return. |
| D flag | Must be clear. Decimal-mode entry is unsupported (see below). |

The descriptor is a width byte `W` at `P`, followed by one selector byte per tile. Selector `t`
(0-based) is read from `P + ((1 + t) & $FF)`: the index is eight bits wide. `W = 0` draws 256
tiles, and its final tile rereads the width byte as selector `$00`. If a descriptor read falls on a
different page from `P`, the read is preceded by a dummy read 256 bytes lower and costs two extra
master clocks. Descriptors in RAM and ROM take the same time.

#### Glyph lookup

Each selector chooses one eight-byte glyph from a font in the cartridge's fixed `$6000` window,
immediately after the normal `$6020` entry area. The font is supplied by the cartridge and is not
part of the BIOS. Its contents are not reproduced here. With index `i`, the glyph begins at
`base + 8 * i`:

| Selector | Glyph index `i` | `base` |
| --- | --- | --- |
| `$00-$20` | 1 | `$6021` |
| `$21-$40` | `((s - $2F) & $1F) + 1` | `$6021` |
| `$41-$60` | `((s - 1) & $1F) + 1` | `$6079` |
| `$61-$FF` | `((s - 1) & $1F) + 1` | `$6149` |

Selectors `$00-$20` all use glyph 1. `$2F-$40` map to indices 1-18, and `$21-$2E` wrap to indices
19-32. `$41-$60` index one 32-glyph segment. `$61-$FF` index another segment, and that mapping
repeats every 32 selectors. Row `r` reads `base + 8 * i + r`. A glyph row on a different page from
`base` is preceded by a dummy read 256 bytes lower and costs two extra master clocks. One trailing
read at the return address minus 1 follows during `RTS`.

#### Output

- **Copy:** Glyph byte `r` is copied unchanged to VRAM. This identity transform was tested on all
  256 input values. It does not depend on the row, the low bits of X, or `$015`.
- **Destination:** Tile `t` writes rows `r = 0..7` in order, to row `(Y + r) & $FF` and byte column
  `c & $1F`. Here `c` is an eight-bit counter that starts at `$80 + (X >> 3)` and increments by one
  per tile. The VRAM address is `((Y + r) & $FF) << 5 | (c & $1F)`.
- **Plane:** Bit 7 of `c` selects the plane. Runs start on plane 1. A run switches to plane 0 when
  `c` wraps past `$FF`; with `X >> 3 = 31`, for example, the switch occurs at tile 97. The plane is
  not taken from `$015`.
- **No transparency:** Every tile writes all eight destination bytes. An all-zero glyph row still
  overwrites the destination.
- **LCD writes:** Each tile makes 11 LCD writes: one control write, two address writes, and eight
  data writes.

#### Returned state

| Observable | Contract |
| --- | --- |
| A, Y | The width byte (`$00` for 256-tile runs). |
| X | `(8 * i_last) & $FF`, where `i_last` is the glyph index of the final selector. |
| S | Restored. Stack bytes `$1F9-$1FB` are written. |
| N, Z | N clear, Z set. |
| I, D | Preserved. |
| C | Depends only on the final selector: set for `$20-$2E`, `$81-$A0`, and `$C1-$E0`; otherwise clear. Entry C has no effect. |
| V | Updated by each selector above `$20`: set for `$80-$E0`, otherwise clear. Selectors `$00-$20` leave V unchanged, so it can carry from an earlier tile or from entry. |
| Scratch | RAM `$018-$01B`. |
| Other hardware | Scroll, AY, mapper, and UART state are preserved. |

#### Timing

Duration, in master clocks from the first service instruction through `RTS` and excluding the
caller's `JSR`, is:

`68 + sum(tile_cost) + 2 * (glyph page-crossing rows + descriptor page crossings)`

| Selector | `tile_cost` |
| --- | ---: |
| `$00-$1F` | 440 |
| `$20` | 428 |
| `$21-$40` | 456 |
| `$41-$60` | 440 |
| `$61-$FF` | 426 |

CPU cycles are half these values. Timing does not depend on glyph contents, X, Y, `$015`, the
descriptor's memory type, or entry flags other than D.

#### Decimal mode

With D set at entry, 41 of the 256 single selectors change their reads and returned registers. The
affected selectors are `$21-$2E`, `$30-$3E`, `$40`, and `$50-$F0` in steps of `$10`. Of these, 12
also change timing and 14 change C or V. Both BIOS revisions agree. No authentic call entered with D
set, so a replacement BIOS may treat D-set entry as undefined.

#### Evidence

- **Corpus:** `gamatebiosf012` ran every caller title under both BIOS revisions for the standard
  1,000-frame window: 39 titles and 78 runs. It reproduced the 39,034 balanced calls in the
  completed-call corpus, 19,517 per revision. Of the 36,518 uninterrupted calls, 35,564 used ROM
  descriptors and 954 used RAM descriptors. Six titles used RAM descriptors, and two used only RAM
  descriptors. All 36,518 matched the model exactly, including clocks and C/V, with no D-set entries.
  Per revision, authentic selectors fell in `$20` (11,293 tiles), `$2F-$40` (16,193), `$41-$60`
  (51,066), and `$61-$FF` (11,264). Widths ranged from 1 through 18. The 2,516 calls that span an IRQ
  or NMI were excluded because their summaries include callback work.
- **Synthetic matrix:** The matrix was run on two titles under both BIOS revisions. In each run, the
  first authentic call was snapshotted, a RAM descriptor was installed, and the service was replayed
  for:
  - every single selector with 10 entry-flag sets (2,560 cases);
  - all 65,536 ordered selector pairs;
  - 740 width, column-wrap, and page-crossing cases;
  - width 0;
  - every `$015` value;
  - every selector under decimal entry.

  The transform test rewrote one glyph byte at a time in a private in-memory ROM copy, which was
  restored afterward. All four runs passed with zero failures and produced identical decimal-mode
  deviations.
- **Earlier studies:** First-call address traces, RAM-bit toggles, single-byte XOR perturbations, and
  the Mighty Boxer descriptor study are consistent with this contract. The earlier eight-read and
  16-read tile forms are the page-crossing dummy reads described above. Earlier timing deltas came
  from selector classes and page crossings.

#### Corrections to earlier findings

- **Identity copy:** Output is an identity copy of the glyph byte. The earlier statement that the
  Mighty Boxer mapping was "not a copy or bit reversal" was wrong. The exhaustive in-memory perturbation test
  supersedes it. The pairing error in the earlier analysis was not re-audited.
- **No 16-entry mapping:** There is no separate 16-entry or 89-entry lookup table.
- **Plane source:** The plane comes from bit 7 of the column counter, not from `$015`.
- **RAM descriptors:** The two "one-tile contexts without descriptor reads" used RAM descriptors.
  The cartridge-ROM trace could not see them. RAM `$000-$001` is a direct pointer: in the earlier
  experiment, toggling a pointer bit moved the descriptor, not the glyph run, so no linear shift of
  the glyph reads was expected.
- **BIOS-specific trace:** The single BIOS-specific trace under `$001` XOR `$01` is consistent with
  the moved pointer reading RAM whose prior contents differ between BIOS revisions. This explanation
  is inferred and was not separately traced. The service itself agreed between revisions in every
  controlled comparison.

#### Limits

- **Selectors outside the corpus:** Costs and flags for selectors `$00-$1F` and `$21-$2E` come only
  from the synthetic tests.
- **Untested conditions:** Interrupt-spanning behavior and D-set entry are not part of the
  contract.

`tools/gamate-bios-f012-summary.py` checks the write shape, return registers, status invariants,
stack balance, and unrelated hardware effects against the completed-call report. That report has no
selector or glyph-address columns, so exact timing and glyph addressing are checked by
`gamatebiosf012`. The validator reports zero mismatches across all 36,518 uninterrupted calls.

#### Bomb Blaster frame-9 glyph write phase

The first LCD difference after controlling `$F000` artwork occurs at frame 9 in both Bomb Blaster
dumps. Four pixels within x=10–15, y=67 differ while frame-boundary VRAM agrees. In the ordinary
dump, the `$F012` call from `$830C` enters at master clock 30,796,028 in both runs with destination
X=8, Y=64. UMC writes plane 1, logical VRAM `$0861`, at 30,796,676. Previous SWK writes it at
30,796,700. The LCD samples that row at 30,796,686 and again at 30,796,848, so SWK's write misses
the first plane-1 sample. These timestamps come from observational LCD callbacks and row-event
boundaries. No original glyph contents are retained.

Replaying the call from an identical UMC entry state reproduces the captured-frame and LCD
accumulation mismatch with IRQs enabled. Both calls take 862 clocks with one IRQ, 11 equal ordered
LCD values and equal final VRAM. Masked calls take 524 clocks each. UMC's first four masked data
writes occur at 214/246/278/310 clocks, versus 262/286/310/334 in previous SWK. SWK's setup delay
and faster row cadence produce the difference.

The replacement now uses a paired-row loop for the first half of selectors `$41–$60`,
replacing the fixed setup wait with work between those row writes. An absolute zero-page-alias
store preserves the complete duration. The remaining rows use the shared unrolled writer.
The first four masked writes are now 214/244/278/308 clocks. The same-entry live and masked
replays match the captured frame, accumulation, final VRAM, total duration and ordered LCD values.
In continuous execution, the disputed write occurs at 30,796,674, twelve clocks before the first
plane-1 sample. Both dumps now match controlled LCD pixels and VRAM at frame 9. Their controlled
LCD output stays matched through frame 549, with the next difference at frame 550.

Moving setup waits after the complete glyph or between the unrolled rows also cleared some early
pixels, but introduced later pixel differences. Those broader trials were rejected. The paired-row
schedule advances the first half of the glyph. Its first four writes alternate between the UMC
timestamp and two clocks early for this page-crossing shape. The change targets the measured
selector family. General LCD and IRQ timing remain partial, including the control/address writes
and later row phases.

Space for the paired-row loop comes from sharing the existing bare return instruction and
computing the final selector family's V flag using its documented binary-mode predicate. For
selectors above `$60`, adding `$9F` with carry clear overflows exactly for `$80–$E0`. The
padded calculation retains that family's duration. Service and segment boundaries stay fixed.
Decimal-mode entry remains outside the supported contract.

The prototype adds a purpose-written glyph test with row-67 plane-1 samples at clocks 320 and 482.
UMC and revised SWK capture both samples. The previous SWK fails the phase assertion. The test
also checks the 524-clock duration and eight resulting pixels. All five CTest targets pass.
The 73,445-case glyph diagnostic retains its before/after binary-mode summaries, including its
existing relaxed flag/read-footprint results. Among the 256 unsupported decimal cases, the C/V
mismatch count changes from 177 to 178, with other reported decimal counts unchanged. The
prototype retains exact duration checks for all selectors, all 65,536 selector pairs, width-zero
runs and wrapping descriptors.

Before/after 1,000-frame controller-cycle boot diagnostics cover Bomb Blaster, Brick Blaster and
Mighty Tank. Brick Blaster and Mighty Tank reports agree throughout. Bomb Blaster's frame-60 audio
hash changes, while its sampled video, frame-1,000 audio, endpoint PC/RAM/VRAM and reported activity
counts agree. Continuous sample-aligned audio has not been compared in this experiment.

The full paired UMC/SWK comparison covers all 62 cartridges for 1,000 controller-cycle frames
each, including 16–512 KiB images and the 4-in-1 mapper. Every run completes. Raw LCD/VRAM matches
change from 55,284/55,264 to 55,283/55,266. With `$F000` controlled, the counts change from
59,343/59,367 to 59,344/59,367. Both Bomb Blaster dumps gain one controlled LCD match (940 to
941) and lose one controlled VRAM match (951 to 950). Their maximum pixel and VRAM differences
are unchanged. Devil Castle loses three LCD matches and one VRAM match. Mars Voyage gains one
VRAM match, Snowman Legend gains one LCD and two VRAM matches, and Tornado gains one LCD match.
No title's maximum pixel or VRAM difference increases. Other comparison rows are unchanged.
The retained correction fixes the demonstrated frame-9 sampling error and gives closer write
timestamps, with these measured cross-title tradeoffs. The refreshed current table uses firmware
SHA-256 `cdca56189349bf5f844b294d418b4e9513be590dbb41cc46fbdd97552ee88561`.

#### Bomb Blaster frame-550 service inventory

The current comparison reports the next controlled LCD difference at frame 550 after the frame-9
glyph sampling issue is corrected. A completed-call inventory through post-entry frame 551, using
current SWK firmware SHA-256
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`, found 37 `$F015` calls
entered during frame 550 under each BIOS and no `$F027` call in that frame. The calls have identical
service order, duration, and per-call IRQ counts; SWK enters every corresponding call 16 master
clocks earlier. One call in that group spans an IRQ in both runs, while the other 36 do not.

The earliest IRQ-phase divergence is before that frame-550 burst. In a no-input service trace, the
frame-7 `$F021` call begins at the same master clock with IRQ clock 22,794 under both BIOSes. Each
call lasts 24,460 clocks and takes one IRQ, but SWK accepts it at call offset 9,988, two clocks
before UMC's 9,990. The first later observed IRQ-clock difference is at frame-8 `$F000` entry: SWK
is two clocks ahead, although master clocks still match. Instruction addresses are omitted because
the BIOS layouts differ and the PCs do not establish equivalent instruction boundaries.

Subsequent IRQ-spanning `$F012` calls change that relative IRQ phase while preserving each call's
duration and master-clock entry. In the completed-call sequence, the phase offset changes from +2
to 0 during a frame-8 glyph call, then to +4 during a later frame-8 call, +8 during a frame-9 call,
and +12 during a frame-10 call. The first master-clock drift occurs when the frame-10 `$F003` wait
returns in frame 13: it begins at the same master clock with SWK's IRQ clock 12 clocks ahead, takes
eight IRQs in each run, and returns 16 clocks earlier under SWK. The corresponding Bomb Blaster
`$F015` calls in frame 550 inherit the established 16-clock master-time lead and have equal
durations. This places the beginning of the timing chain in `$F021`, with later phase changes in
`$F012` and the first visible master-time slip at `$F003`.

The remaining plan is to trace the IRQ-spanning `$F012` calls that move the phase from +2 to +12,
then trace the `$F003` poll/exit boundary and connect the resulting 16-clock lead to the first
frame-550 pixel and plane/row data write. Replays should hold entry state constant and compare IRQ
enabled/masked paths. Do not add a fixed delay to `$F015`; its observed calls have matching duration
and inherit the offset at entry.

#### `$F021` one-cycle acceptance trial

A temporary SWK-only timing candidate replaced the service-entry two-cycle NOP with a three-cycle
jump to the next instruction. Two same-cycle branch substitutions reclaim its added code bytes
without changing the row path's cycle count or flags. The candidate image SHA-256 is
`b397517335e74194abcab892567df03dd9df69705859518797ddf0c01a3a3255`. In the no-input Bomb Blaster
frame-7 call, SWK's single IRQ acceptance moved from call offset 9,988 to 9,990, matching UMC.
However, `$F021`'s complete call duration increased by two master clocks. The focused row-stream
model also reported a clock mismatch.

The candidate completed the full 62-cartridge, 1,000-frame UMC comparison. Controlled LCD matches
fell from 61,307 to 61,288 (−19), VRAM matches fell from 61,445 to 61,420 (−25), and exact audio
buffers fell from 40,644 to 38,030 (−2,614). LCD gained two titles and lost six; VRAM gained four
and lost five; audio gained two and lost fourteen. The largest audio losses were Fantasy Travel
(−637), Famous 7 (−439), and both Bomb Blaster images (−363 each). The candidate is rejected: an
isolated IRQ match does not justify the duration and corpus regressions. Further `$F021` work needs
to move the acceptance boundary while keeping the complete call duration exact; the timing shift
cannot be spent as a fixed entry delay.

### Two-plane bitmap-copy contract: `$F015`

The combined completed-call corpus contains 41,824 balanced `$F015` calls, evenly split between BIOS
revisions. Of those, 38,790 do not span an IRQ or NMI. Every non-interrupted call fits one copy,
register, and timing contract; the other 3,034 are excluded from direct timing classification because
their summaries include interrupt callback work.

| Input | Meaning |
| --- | --- |
| X | Starting horizontal pixel coordinate; destination byte column is `X >> 3`. |
| Y | Starting destination row. |
| RAM `$000-$001` | First-plane source pointer. It is replaced with the second pointer during the call. |
| RAM `$002-$003` | Second-plane source pointer; preserved. |
| RAM `$015` | Cached raw LCD-control value; mode bits are retained and row increment is forced. |
| RAM `$01C` | Horizontal pixel extent; byte-column count is `$01C >> 3`. |
| RAM `$01D` | Vertical row count. |

Entry A is ignored. The routine copies a contiguous, column-major source rectangle into plane 0,
then repeats from the second pointer into plane 1. For each byte column it programs the plane, column,
and starting row, then streams the column's source bytes with row increment enabled. Existing VRAM is
overwritten rather than merged. As in `$F02D`, either 8-bit loop count becoming zero executes 256
iterations rather than skipping the operation.

For `columns = $01C >> 3`, `rows = $01D`, and `bytes_per_plane = columns * rows`:

| Observable | Contract |
| --- | --- |
| ROM data reads | `2 * bytes_per_plane`, followed by the cartridge-side `RTS` dummy read described below. |
| VRAM writes | `2 * bytes_per_plane`, one complete rectangle per plane. |
| LCD writes | `1 + 2 * columns * (2 + rows)`. |
| Baseline clocks | `234 + columns * (132 + 76 * rows)`. |
| Page-cross penalty | Two additional master clocks for each ordinary indexed source read that crosses a 6502 page. |
| Encoded 256-row shape | One independent 256-row helper matches UMC/Bit/SWK at 19,822, 39,410, 58,998 and 78,586 clocks for 1-4 byte columns. |
| Registers | X preserved; A returns the final copied byte; Y returns `bytes_per_plane & $FF`. |
| Status | C and N clear, Z set; I, D, and V preserved. |
| Stack | A normal JSR balances S. A cartridge tail-JMP into the service consumes the pre-existing return address, as expected for the service's final RTS. |
| Scratch | `$018/$019` hold raw plane/column and starting row; `$01C` becomes the byte-column count; `$01E/$01F` are loop/index scratch. `$000-$001` finish equal to the second source pointer. |
| Other hardware | Scroll, AY, mapper, and UART state are preserved; final LCD state selects plane 1 with row increment. |

Observed clean shapes use widths of 1–20 byte columns and heights of 2–72 rows. The most common
shape is 1×8 bytes per plane (24,148 calls). Baseball provides a controlled 4×8 example; Mighty Boxer
provides 6×32 and wrapping-Y examples. Source-pointer perturbations shift only the corresponding
contiguous ROM span, and VRAM-fill perturbations confirm unconditional overwrite behavior. Both BIOS
revisions produce identical controlled ROM reads, timing, output, registers, and LCD effects.

Each authentic trace contains one additional cartridge read after the source spans. It occurs at the
stacked return address during the BIOS `RTS`, so it is the modeled NMOS dummy bus read rather than a
source byte or inline argument.

`tools/gamate-bios-f015-summary.py` derives dimensions from LCD/VRAM write counts and validates the
copy shape, baseline timing, bounded page-cross penalties, registers, status, stack convention, and
unrelated hardware effects. It reports zero mismatches across all 38,790 available non-interrupted
calls.

#### Catalog audit of `$F015` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with
the controller-cycle schedule repeated in the second half. All 124 pairs passed. No link traffic
was supplied. Temporary replays compared the executed PC sequence, frame clocks, video, VRAM,
non-stack RAM, AY registers and audio against each BIOS/cartridge baseline. Stack history was
excluded, and perturbed scratch bytes were normalized until rewritten.

The 2,000-frame campaign reached 77,616 completed calls. The display sampled written VRAM after
67,889 calls, while the CPU read it after 1,104. Inverting A/C/Z/N/V together after every return
matched all 98 BIOS/cartridge caller pairs through the end of the run. Inverting X/Y together
changed four pairs, covering Fortress of Fierceness and One Million Whys under both BIOSes.
Separate Bit replays attributed the Fortress change to Y and the One Million Whys change to both X
and Y. Inverting written pointer/scratch and final LCD address/plane/increment together changed
20 pairs. Separate Bit replays found a RAM mutation dependency in both Bomb Blaster images and
increment-mode dependencies in several titles. The trace recorded reads of `$000-$001` after
returns in both Bomb Blaster images and a read of `$000` in Famous 7 and One Million Whys.

Keep X/Y, the returned pointer and the dimension inputs primary. Track A/C/Z/N/V and the non-input
scratch residue as secondary. This 2,000-frame audit supersedes the earlier 60-frame audit's V
compatibility classification. Keep the LCD state in the contract while the remaining group
differences are resolved.

The classifications describe the exercised paths. In-flight scratch, callback
interference, and event timing retain the separate requirements in the detailed contract. Both
BIOSes were executed as black boxes.

#### Caller-required outputs and LDK follow-up

The table above records observed UMC behavior, not a requirement that every returned bit be
reproduced. The 969-return post-return perturbation audit across 47 titles found no later use of A
or N/Z/C within its 60-frame observation windows. X, Y, and V affected later state in a few titles;
`$01D` was read by Kill Shot. Accordingly, SWK intentionally does not guarantee A or N/Z/C for
`$F015`. “A returns the final copied byte” is an observed result to retain as evidence, but it must
not be used as a caller-compatibility requirement without a consumer or a broader counterexample.
The summary validator's omission of A is deliberate. It checks selected X/Y/status, stack, timing,
write-shape and unrelated-hardware observations, but not A or byte-for-byte copied output; its
zero-mismatch total must not be read as validating those omitted observations.

A focused Legend of Dragon Knight replay compared completed `$F015` calls through post-entry frame
30 under UMC and SWK. The calls had matching dimensions and source-pointer inputs. Their complete
VRAM hashes matched both at entry and return, including the early calls where A differed (for
example, `$FF` versus `$8C`), ruling out a lasting copied-VRAM content difference at those call
boundaries. A temporary LCD-write diagnostic then compared event order, values, addresses, and
master-clock stamps for 756 uninterrupted `$F015` calls. Every call had the same ordered writes;
755 also had the same total duration. SWK's LCD writes consistently occurred early relative to UMC:
6 clocks for the first control write and 28, 30, 36, or 38 clocks for later writes. The remaining
single-call count/timing exception is outside this uninterrupted comparison.

The 1,000-frame comparison's first video mismatch is frame 22, while the first whole-call duration
residual appears at frame 27. The first differing pixels are `(106,7)` and `(108,7)`. In the first
`$F015` call recorded in frame 22, write event 72 stores the same `$C7` value to plane 1, address
`$04ED`, under both BIOSes. With scroll Y=`$20`, this is the byte containing those screen pixels.
UMC performs the write after row-event 23 (line 7, plane-1 pass); SWK performs it before that event.
The UMC framebuffer therefore samples the old byte and the SWK framebuffer samples `$C7`, despite
identical write order and final VRAM. This directly explains the first visible mismatch and confirms
`$F015`'s internal LCD event phase as the culprit. The event log retained only timestamps and derived
LCD fields, not cartridge/BIOS payloads.

#### `$F015` ordinary-path phase correction

- The replacement routine now moves fixed work from its return tail into the service entry and
  column/plane transitions. The control write, each address pair and every data write in the first
  frame-22 LDK call have the same call-relative master-clock timestamp as UMC. The call still
  completes in 2,994 master clocks with 73 ordered LCD writes, 64 VRAM writes and matching final
  VRAM. A synthetic two-column, 16-row case records the same 73-event UMC-derived cadence through
  both graphics planes and is now asserted in the firmware prototype suite.
- The redesign preserves the existing ordinary-copy formula and the exact 1-4-column, 256-row
  encoded-copy durations. It also retains the replacement status/scratch policy: X/Y/V/D/I are
  checked, while A/N/Z/C and final `$000-$001`/`$018-$01F` residue are not treated as caller
  requirements. The separate 256-row helper's bounded synthetic IRQ acceptance is now two clocks
  earlier than UMC at the existing 10,000-clock deadline; this does not affect the ordinary
  two-column/16-row LDK timing lock but remains an open phase edge.
- A 22-frame controller-cycle LDK comparison changed from baseline SWK equality on 20/7 LCD/VRAM
  frames with the next LCD mismatch at frame 22 to 21/18 equal frames and no later mismatch in
  that window. At 30 frames the counts changed from 25/11 to 29/26. These runs exclude audio
  samples, AY phase and master-clock equality and do not prove full gameplay equivalence. The
  focused probe retained only address/timing/value observations; no BIOS or cartridge payload was
  retained.

### Plane-0 rectangle fill: `$F02A`

A controlled Baseball call identifies `$F02A` as a column-major rectangle fill with a caller
supplied byte, normally in plane 0. RAM `$01C` supplies the horizontal pixel extent and RAM `$01D`
supplies the vertical row count. The byte-column count is `$01C >> 3`; both BIOS revisions agree on
the call.

For `columns = $01C >> 3` and `rows = $01D`, with ordinary nonzero counts:

| Observable | Contract |
| --- | --- |
| VRAM writes | `columns * rows`, all in plane 0. |
| LCD writes | `1 + columns * (2 + rows)`. |
| Master clocks | `126 + 58 * columns + 18 * columns * rows`. |
| Registers | A and S are preserved; X and Y return zero. |
| Status | C and N clear, Z sets, I and D are preserved, and V is preserved. |
| Scratch | `$018-$01A` hold service scratch and `$0A8` receives the plane-0 selector. |
| Other hardware | Scroll, AY, mapper, and UART state are preserved. |

The baseline 1×1 call writes A once at `(X >> 3, Y)` and takes 202 master clocks. Width and height
perturbations produce the corresponding column-major coverage and the LCD/write/timing equations
above. The expanded form is equivalent to `126 + columns * (58 + 18 * rows)` for ordinary
nonzero dimensions. As with the 8-bit loops in the neighboring fill services, a derived zero count is interpreted
through 256 iterations; a 256×256 controlled probe therefore reaches 65,536 writes, but the general
normal-dimension formula should remain the primary contract. The plane-0 description applies to
ordinary nonzero widths: a zero-derived 256-column probe beginning at X=`$F8`, Y=`$FE`, with one
row, wrote all 32 byte columns on **both** planes under each BIOS revision. All 256 LCD column
selectors followed the raw eight-bit counter across bit 7 and its wrap; describing that extreme case
as plane-0-only is incorrect. This observation does not establish every zero-count combination.

The validated completed-call corpus contains 9,414 `$F02A` calls, evenly split between BIOS revisions.
Excluding 394 interrupt-spanning calls leaves 9,020 uninterrupted calls. An added
`tools/gamate-bios-f02a-summary.py` derives dimensions independently from LCD/VRAM write counts and
reports zero mismatches for timing, register/status behavior, and unrelated AY/bank/UART activity.
The only measured ROM read is the stacked cartridge `RTS` dummy address, not a semantic data read.

#### Catalog audit of `$F02A` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle input schedule repeated during frames 1,001–2,000. All 124 corrected baseline runs
completed without unsupported opcodes and registered pressed controller reads. The trace observed
13,953 completed calls across 74 BIOS/cartridge pairs; five calls were still open at frame 2,000 and
are excluded from returned-output classification. The earlier pass without access-diagnostics hooks
is discarded.

The output boundary consists of the rectangle's VRAM writes, returned registers and status, the
service-written scratch bytes `$018-$01A` and `$0A8`, and the final LCD address/plane/increment state.
The tracer records the first caller read or overwrite after return. It recorded first reads of X in
464 calls and Y in 524 calls, while a pairwise mutation of X/Y changed the full-window replay in the
One Million Whys caller under both BIOSes. Mutating X alone and Y alone each reproduced that change.
X=Y=0 are primary outputs.

The `$0A8` plane selector was read before rewrite once per BIOS, in Fantasy Travel. Inverting `$0A8`
alone changed that replay under both BIOSes; inverting `$018-$01A` alone did not. Keep `$0A8`
primary. `$018-$01A` had no first read before rewrite. Inverting the final LCD address, plane and
increment together changed none of the 74 caller-pair replays. Those LCD residue values and
`$018-$01A` are secondary.

Inverting A together with C/Z/N/V after each return matched all 74 caller-pair baselines. These
returned values are secondary for the exercised paths. D/I preservation and stack balance remain
primary service requirements. The rectangle's VRAM writes are the central primary effect; the trace
recorded 2,695,928 writes, with 68,386 first CPU reads and 858,750 first LCD scan reads before the
corresponding bytes were overwritten.

The paired replays covered 2,000 frames and compared executed PCs, frame clocks, video, VRAM, non-stack
RAM, AY registers and audio. No link traffic was supplied. This output classification describes the
catalog and input schedule above; it does not claim every caller shape or callback boundary.

### Sprite and background compositor: `$F027`

The validated completed-call report contains 7,026 `$F027` calls, evenly split between BIOS revisions.
Of those, 2,366 do not span an IRQ or NMI. Early controlled calls exposed caller-dependent effects;
the later isolated-record model below resolves their shared graphics structure.

#### Four structural families, not four fixed cases

The executable contract has four genuine operation families. Records 0-7 select the large geometry
and records 8-15 select the small geometry; each record independently gates a background redraw and
a current-object draw. This produces large redraw, small redraw, large object, and small object as
distinct paths with different geometry, access counts, stack depth, fixed cost, and—for objects—
horizontal-shift slope. These families are properties of the observed authentic ABI, not divisions
chosen for the replacement implementation.

Each family is nevertheless a parameterized timing spectrum rather than one scalar test case.
Redraw cost depends on every captured map selector and its source-page crossings. Object cost depends
on `X & 7`, its selector or selectors, both graphics-source pointer alignments, and indexed-read page
crossings. A call may combine any subset of the 16 redraw gates and 16 object gates. The authentic
target is therefore the 6,326-clock common scan plus the sum of every enabled, parameterized
operation—not one of four whole-call durations. Replacement validation must cover all record classes,
all eight object shifts, and representative selector/page-crossing classes before a family can be
called timing-equivalent.

The controlled comparison covers first authentic occurrences in four titles and both BIOS revisions:
Baseball, Fortune 'n Luck, Nightmare of Santa Claus, and Time Warrior. The first three each perform
32 VRAM writes and 106 LCD writes, but take 14,202, 14,026, and 16,490 clocks respectively. Time
Warrior performs 160 VRAM writes and 515 LCD writes in 47,024 clocks. Six further titles were tested
at their first VRAM-writing occurrence (the second service occurrence): Money Maze, Pipemania, Mars
Voyage, Witty Apee, Devil Castle, and Kill Shot. Across the ten selected productive calls, VRAM
writes range from 32 to 1,488 and LCD writes from 106 to 2,930. A, X, Y, and S are preserved in all
ten; status changes vary. The ordered ROM reads and perturbation effects differ by caller.

In Baseball, low-byte XOR at `$006` shifts one eight-byte cartridge read span by one byte, while XOR
at `$008` shifts a different eight-byte span. XOR at `$007` and `$009` moves the corresponding
observed spans to another 256-byte page. These effects support address inputs in Baseball's call context. They do not generalize as fixed
one-span pointers: XOR of `$006` shifts one address span in Baseball and Nightmare, shifts both spans
in Fortune 'n Luck, and changes several read spans in the other tested callers. XOR of `$008` shifts
one span in Baseball and Nightmare, while in Time Warrior it adds a read and two clocks. Those
probes alone did not establish the shared roles of `$006-$009`, which are identified below.

The table gives VRAM/LCD write counts for baseline and selected RAM perturbations. Each perturbation
was applied independently; the `$023/$028/$030` columns show setting that byte to zero.

| Caller | Baseline | `$023=0` | `$028=0` | `$030=0` |
| --- | ---: | ---: | ---: | ---: |
| Baseball | 32/106 | 128/409 | 176/281 | 176/281 |
| Fortune 'n Luck | 32/106 | 128/409 | 176/281 | 176/281 |
| Nightmare of Santa Claus | 32/106 | 128/409 | 176/281 | 176/281 |
| Time Warrior | 160/515 | 160/515 | 304/690 | 304/690 |
| Money Maze | 256/848 | 352/1,151 | 400/1,023 | 400/1,023 |
| Pipemania | 96/187 | 192/490 | 240/362 | 240/362 |
| Mars Voyage | 480/1,515 | 480/1,515 | 624/1,690 | 624/1,690 |
| Witty Apee | 960/1,912 | 960/1,912 | 960/1,912 | 960/1,912 |
| Devil Castle | 96/303 | 96/303 | 240/478 | 240/478 |
| Kill Shot | 1,488/2,930 | 1,584/3,233 | 1,632/3,105 | 1,632/3,105 |

Thus these early probes showed caller-dependent effects, without yet recovering the record format.
Both BIOS revisions matched for every measured title/perturbation pair.

Entry A, X, Y, and S are preserved in these ten selected baseline calls. The ten-title evidence
initially suggested a caller-RAM-driven blitter family without a recovered graphics format. The
record fields and their effects are now identified below.

#### Expanded caller comparison

The first productive `occurrence=1` was probed with IRQs masked in 14 additional titles:
Box Forum, Brick Blaster, Dino Ball, Enchanted Bricks, GP Race, Galaxy Invaders, Kung-Fu Fighter,
Magic Jigsaw, Mighty Tank, Mini Golf, Myth of Asamia, Tough Guy, Vindicators, and Volcano Panic.
The later four-title corpus extension also includes Incantational Couple; both of its authentic
`$F027` occurrences were probed. Across these 16 contexts, both BIOS revisions matched in return
registers/status, timing, ordered cartridge-address reads, VRAM coverage, and output hash. The new
contexts range from 32 to 1,248
VRAM writes and 13,962 to 172,762 master clocks.

Single-bit XORs at each byte `$006-$009` and zeroing `$023`, `$028`, or `$030` were then tested in
Box Forum, Dino Ball, Galaxy Invaders, Tough Guy, GP Race, and both Incantational Couple contexts,
under both BIOS revisions. All seven bytes were read before first write and left unwritten in these
contexts. Every pointer-byte XOR changed the ordered cartridge-read sequence, but its effect on read
count and timing varied; for example, changing `$007` in Galaxy Invaders added 168 reads and 8,912
master clocks while preserving VRAM write geometry. The three zeroed fields were likewise
caller-dependent: they sometimes changed only reads/timing/output, sometimes changed VRAM/LCD
geometry, and sometimes had no observed effect. `$030=0` changed geometry in GP Race and the two
Incantational Couple calls, but not in the other sampled contexts. Both BIOS revisions agreed on
every tested perturbation.

Address watches in the five varied titles and both Incantational Couple contexts show a repeatable
read-count shape under both BIOSes: `$006/$007` are each read twice as often as `$008/$009`, with
equal counts within each byte pair; `$023`, `$028`, and `$030` are read once, twice, and twice,
respectively. None of these seven addresses is written by the service in those calls. Together with
the independent address perturbations, this is consistent with `$006-$007` and `$008-$009` serving
as two caller-supplied 16-bit cartridge-address words. Their graphics-plane roles and the record gates
are established by the subsequent synthetic tests.

These probes alone established caller-owned inputs but not a common parameter schema. The isolated
record experiments below now identify a shared graphics-table structure and the two pointer roles.
The analysis uses only derived counts, hashes, coverage, and ROM addresses; RAM-watch final values
and source payloads are omitted.

An IRQ-masked matrix varied `$021` through `$00`, each single-bit value, and `$FF` for the first
call in each of the 25 titles observed to call `$F027` in the 1,000-frame unattended inventory.
Seven second-call contexts were also tested: Devil Castle, Incantational Couple, Kill Shot, Mars
Voyage, Money Maze, Pipemania, and Witty Apee. In all 640 probes, the service read `$021` once and
did not write it; both BIOS revisions agreed on the recorded non-RAM-hash results. ROM address
sequences, VRAM and LCD write counts, and returned CPU registers/status were unchanged by these
variations in each context. Twelve of the 32 contexts changed VRAM coverage; the other 20 had
unchanged coverage, final VRAM hash, and measured timing for these values. The final VRAM address
did vary in Devil Castle's second call, so it is not generally preserved across this input matrix.

In 11 of the 12 coverage-sensitive contexts, the written-address set decomposes into a fixed set
and 96 moving bytes: three byte columns for each of 16 rows in each plane. The moving columns
advance by `$021 >> 3`, wrapping within the 32-byte VRAM row. In Mars Voyage's second call,
overlap prevents the same simple decomposition at its original vertical position; the combined
position probes below separate those writes. For Galaxy Invaders' and Time Warrior's first calls,
all 256 `$021` values were tested under both BIOSes: the same decomposition held, and the
master-clock count was respectively
`172762 + 1516 * ($021 & 7)` and `46796 + 1516 * ($021 & 7)`. The ten-value matrix exhibited the
same timing increment in all 12 coverage-sensitive contexts and no increment in the other 20.
These are context-specific measurements with the inherited VRAM contents, not a general service
timing formula.

The same 32 contexts and ten-value matrix were tested independently for `$022` under both BIOSes.
All 640 probes read it once without writing it; coverage changed in the same 12 contexts and
remained unchanged in the other 20. In all 32, the tested values left measured timing, ROM address
sequence, VRAM/LCD write counts, and returned CPU registers/status unchanged. For each sensitive
context, the coverage decomposed into a fixed set and 96 moving bytes, with the moving rows
advanced by `$022` modulo 256. Galaxy Invaders' and Time Warrior's first calls were also tested at
all 256 values under both BIOSes (1,024 probes), with no coverage-model or timing mismatches.

A combined matrix used `$021={00,07,08,FF}` and `$022={00,01,80,FF}` in each of the 12 sensitive
contexts under both BIOSes (384 probes). All matched a fixed set plus the 96-byte region translated
by `$021 >> 3` columns modulo 32 and `$022` rows modulo 256. Recovering the moving region from a
non-overlapping position also explains the earlier Mars Voyage coverage ambiguity. ROM address
sequences and write counts stayed unchanged, and timing was the context's zero-position time plus
`1516 * ($021 & 7)` throughout this matrix with inherited VRAM. These observations bound two
positioning inputs in these paths, not the full command or timing grammar.

In Time Warrior's first call with VRAM seeded to zero, direct in-memory equality comparisons
verified that each moving three-byte row in both planes equals the zero-offset row shifted right
by `$021 & 7`; its starting byte advances by `$021 >> 3` with row wrapping. This was checked for
`$00-$09`, `$7F`, `$F8`, and `$FF` under both BIOSes. Seeding VRAM to `$FF` changed the resulting
rows, so this is not evidence for unconditional replacement or a fully specified blending rule.
A further zero-filled comparison combined six horizontal values `$00,$03,$07,$08,$0F,$FF` with
eleven vertical values `$00,$01,$07,$0F,$10,$20,$40,$E0,$F0,$F8,$FF`, checking all 16 rows and both
planes under both BIOSes. All 4,224 row/plane comparisons matched the translated, horizontally
shifted zero-position output, including row and column wrap. Positions overlapping fixed writes
were not included in this pixel comparison.

For the same Time Warrior call, further I-masked probes used uniform VRAM fills `$00`, `$FF`, each
single-bit value, `$55`, `$AA`, `$5A`, and `$A5`. With `$021=$00-$07, $022=$20` or
`$021=$F8-$FF, $022=$FF`, all 224 paired comparisons between BIOSes agreed on every written
output byte (448 probes). For each fixed context and written address, the tested fills matched
`output(fill) = output($00) | (fill & output($FF))`, including the 96-byte moving region and the
other written addresses. These comparisons used bytes only in memory. Uniform fills cannot establish
whether an individual destination bit depends only on that bit, nor do they identify the source
format or prove a general blending rule.

The same proposed equation was checked with 12 uniform fills (`$00`, `$FF`, the eight single-bit
values, `$55`, and `$AA`) at inherited positions in the 32 contexts above, with P set to `$24` and
both BIOSes: 768 probes. Of the 32 contexts, 26 wrote VRAM. Coverage was independent of the tested
fills, and the paired revisions agreed on written output and checked return/hardware fields.
However, 28,906 of 139,296 byte comparisons failed the equation, and timing varied with fill in
some contexts. A six-fill localization (`$00`, `$FF`, `$01`, `$80`, `$55`, `$AA`) found failures
in ten contexts with the Bit BIOS (192 probes): first calls in Box Forum, Brick Blaster, Dino Ball,
Enchanted Bricks, Galaxy Invaders, Mini Golf, and Tough Guy, and second calls in Kill Shot,
Pipemania, and Witty Apee. Only timing varied among the checked non-pixel observables in this
localization. For example, Box Forum's first call took 96,206, 99,534, 104,526, and 108,686 clocks
for fills `$00`, `$55`, `$AA`, and `$FF`, respectively, under both revisions. In that call some output bits changed
even when the corresponding input bit was the same in the compared fills. Thus neither the simple
per-bit model nor background-independent timing is universal, even though it holds in the selected
Time Warrior probes. Uniform fills do not isolate the source of the cross-bit or cross-address
dependence.

#### Isolated record and rendering model

Further I-masked experiments isolate the table at `$021-$0A0` into 16 consecutive eight-byte
records. The first eight records draw 16-by-16-pixel objects; the remaining eight draw
8-by-8-pixel objects. With every table byte set to `$FF`, there are no VRAM or LCD accesses.
Setting individual bytes to zero identified two independent activity gates in each record. In the
tested cases the record fields are:

| Offset | Observed role |
| --- | --- |
| `+0`, `+1` | Current pixel X and Y. |
| `+2` | Current graphics selector; `$FF` disables current-object drawing. |
| `+3`, `+4` | Do not change rendered output or call timing in the controlled value sweep below; their semantic role remains unknown. |
| `+5`, `+6` | Background-redraw pixel X and Y. |
| `+7` | `$FF` disables background redraw; other tested values enable it. |

RAM `$006-$007` and `$008-$009` are little-endian bases for plane-0 and plane-1 graphics,
respectively. In the tested binary-mode cases, selector `s` supplies the eight rows at
`base + 8*s`. A small object uses one selector. A large object uses the two-by-two selector
arrangement `s, s+1` on the top and `s+2, s+3` on the bottom, with selector arithmetic wrapping
at 256. For current-object drawing, `$FF` is a disable marker rather than a drawable selector;
`$FF` remains a valid background-map selector.

A controlled perturbation sweep then varied `+3` and `+4` independently through all 256 byte
values in records 0, 7, 8 and 15. Each record was tested as object-only, background-only and
combined, with all other record bytes held fixed. Both UMC and Bit BIOSes read every tested value
before writing that address. Every field retained its input value. Across the sweep, the values did
not change VRAM, framebuffer, LCD-write counts or final LCD state, returned registers, or call
duration. In record 15 only, each tested value was also copied unchanged to RAM `$0303` (`+3`) or
`$0304` (`+4`); the other tested records showed no other RAM output change. The purpose of this
copy is now explained as part of the eight-byte object-record snapshot: record 15 is the last
eight-byte record and is reached with X=`$78`; the first loop copies record fields 0–3 to
`$0300-$0303`, the middle loop copies fields 4–5 to `$0304-$0305`, and the tail copies fields
6–7 to `$0306-$0307`. Because the same `$0303/$0304` values are also the source offsets `+3/+4`,
the harness detects them as echoes. Search of the active `$0303/$0304` path found no later read
that selects those values for rendering or timing; they are snapshot storage, with `+3/+4`
retained in the copied scratch block. This result is limited
to the four record positions and controlled caller shapes tested here.

The evidence supports a narrower statement about the source record: `$F027` reads and preserves
`+3` and `+4` but does not interpret them in the measured rendering, timing, register or scratch
paths. They may instead belong to a caller-owned record format. Current hypotheses are:

- **reserved fields:** obsolete inputs retained for compatibility with an earlier BIOS or data
  structure;
- **game state:** per-object flags, state, timers, velocity or another value used by the cartridge;
- **historical position:** previous X/Y or another coordinate pair, despite `+5/+6` already being
  the measured background-repair position;
- **alignment padding:** bytes included to keep an efficient eight-byte stride and memory layout.

These hypotheses are not mutually exclusive because different callers may place different
metadata in the same reserved bytes. The next investigation should collect cartridge and interrupt
reads/writes at the physical `+3/+4` addresses and classify each access by PC, record, value set
and interrupt state. At authentic `$F027` entries, compare each field with `+0/+1/+5/+6`, the
previous value for the same record and the values written by the cartridge since the preceding
call. Constant values would support padding or reserved input; monotonic values would support
counters/state; copied coordinates would support previous-position hypotheses; and post-`$F027`
reads would identify caller metadata carried through the BIOS without being interpreted by it.
Live perturbations from captured entry states should then replace only these fields and compare
masked and interrupt-enabled execution to distinguish immediate BIOS effects from later cartridge
effects.

#### First commercial-caller field trace

The reusable `gamatebiosf027fields` diagnostic gained a `field-access` mode. It installs access
watchpoints on every mirror of each record `+3/+4` address, aggregates cartridge, BIOS and
interrupt-context accesses by canonical address, PC, bank, read/write kind and dummy status, and
disassembles the first instruction at each site. It also captures the object/background enable
state and field-to-coordinate equalities when execution reaches the documented `$F027` entry.
The first run covered 62 local cartridge images for 1,000 post-entry frames under UMC with the
normal no-input schedule.

Thirty-two cartridges performed at least one non-dummy cartridge operand access to one of these
addresses. The observed uses are heterogeneous rather than one shared BIOS field:

- Common startup loops wrote zero to all 32 fields, which is compatible with table clearing but does
  not show that the game later interpreted the bytes.
- Basketball's interrupt path executed `INC $0074` at `$6399`, cycling record 10 `+3` through every
  byte value. The same callback path read record 4 `+3` at `$9DE6` and wrote it at `$9DF2`/`$9E02`,
  with the observed values belonging to a small state set including `$00`, `$02`, `$03`, `$04`,
  `$08` and `$09`.
- Hot Hero used `$0034/$0035`—record 2 `+3/+4`—as an indirect pointer in repeated
  `ORA ($0034),Y` instructions. Here these bytes clearly belong to cartridge code even though
  their addresses fall inside the nominal record table.
- Dinosaur Park repeatedly read, transformed and wrote paired values in records 4–6; several
  sequences copied one record pair into the next. This supports caller-owned state/data rather than
  a fixed BIOS position input, but the exact game meaning remains unresolved.
- Seven non-dummy interrupt-context access sites appeared in the first trace, spanning Basketball,
  Further Adventures of Hannibal The Cat and Insect War. A representative Basketball run with the
  Bit BIOS repeated the same counter and state instructions.
- Time Warrior made 37 calls through the documented `$F027` entry. Records 0, 8, 9 and one record-15
  call had enabled object/background activity, but `+3/+4` each retained one constant value and no
  cartridge instruction read or wrote them. This is a counterexample to assigning a universally
  active coordinate or state meaning.

The strongest revision to the hypotheses is therefore that the physical RAM range is an
**overlay region**: `$F027` treats `+3/+4` as opaque copied bytes, while callers may leave them
constant, reserve them, reuse them as state, or use them as unrelated pointer/data bytes. For a
claim about a particular game, an access must be correlated with the next or preceding `$F027`
entry and with the record's `+2/+7` enable state. The initial 1,000-frame no-input trace does not
yet establish those temporal relationships for every caller, and many carts call internal BIOS
addresses without executing the table entry as a separately observable CPU PC.

Next, the trace should record call membership around each access (before/inside/after `$F027`),
capture the complete record and the prior field value at each transition, and compare writes against
the record's active status. Focused live perturbations should then use cartridges that first
demonstrate active caller state—rather than addresses merely reused while the corresponding record
is inactive—and distinguish immediate BIOS rendering effects from later game effects.

An enabled background redraw covers a fixed 3-by-3 tile rectangle for a large record or a 2-by-2
tile rectangle for a small one, regardless of the low position bits. Its selector map is in VRAM
plane 0: for tile offset `(c,r)`, the map coordinate is column `((X >> 3) + c) & 31` and row
`($E6 + (Y >> 3) + r) & $FF`. The destination is the corresponding tile at column
`((X >> 3) + c) & 31` and pixel row `((Y & $F8) + 8*r) & $FF`. Both planes are overwritten
with all eight source rows. Selectors are captured before that record's redraw, including tested
cases where the destination overlaps the map.

#### Possible relationship between `$F00F` and `$F027` (hypothesis)

The measured address ranges suggest these services may be related. `$F00F` clears plane 0 at rows
`$E6-$FE`, columns `$00-$1E`. `$F027` reads background selectors from plane 0 at rows
`($E6 + (Y >> 3) + r) & $FF` and columns `((X >> 3) + c) & $1F`. Across all 8-bit X/Y positions,
the possible selector-map locations cover rows `$E6-$FF` and `$00-$07`, across all 32 columns.
Thus every `$F00F` cell is within `$F027`'s possible selector-map area: 775 of the union's 1,088
cells (71.2%) overlap. For any particular `$F027` call, only a 2×2 or 3×3 patch is read, so its
actual overlap with `$F00F` depends on that record's position.

This supports a working hypothesis that `$F00F` and `$F027` participate in a shared plane-0
background-map or workspace convention: `$F00F` could clear/initialize map cells that `$F027`
later interprets as selectors and uses to redraw both graphics planes. The large overlap, shared
plane, and offscreen placement make a relationship plausible, especially since no other software
purpose for `$F00F` is established. It is not yet demonstrated that games call the services in
that sequence or that `$F00F` exists specifically to prepare `$F027` input. Treat the relationship
as a hypothesis, not part of either service's contract.

The diagram maps the full 32×256 plane-0 backing area. Each line is a row band; partial bands are
marked in the row label. `X` is the overlap, `b` is in `$F027`'s possible selector-map union only,
and `.` is outside both. Horizontal positions are byte columns `$00-$1F`.

```text
Rows    LCD backing region             Plane-0 cells by column
        Columns: 00                              1F
                 0123456789ABCDEF0123456789ABCDEF
00-07   Scrollable ($00-$C7)            bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
08-0F   Scrollable                      ................................
10-17   Scrollable                      ................................
18-1F   Scrollable                      ................................
20-27   Scrollable                      ................................
28-2F   Scrollable                      ................................
30-37   Scrollable                      ................................
38-3F   Scrollable                      ................................
40-47   Scrollable                      ................................
48-4F   Scrollable                      ................................
50-57   Scrollable                      ................................
58-5F   Scrollable                      ................................
60-67   Scrollable                      ................................
68-6F   Scrollable                      ................................
70-77   Scrollable                      ................................
78-7F   Scrollable                      ................................
80-87   Scrollable                      ................................
88-8F   Scrollable                      ................................
90-97   Scrollable                      ................................
98-9F   Scrollable                      ................................
A0-A7   Scrollable                      ................................
A8-AF   Scrollable                      ................................
B0-B7   Scrollable                      ................................
B8-BF   Scrollable                      ................................
C0-C7   Scrollable                      ................................
-------- end normal scrollable rows ($C7/$C8) ------------------------------
C8-CF   Other backing rows              ................................
-------- primary window starts ($D0) ---------------------------------------
D0-D7   Primary window ($D0-$DF)        ................................
D8-DF   Primary window                  ................................
-------- primary window ends ($DF/$E0) -------------------------------------
E0-E5   Other backing rows (6 rows)      ................................
E6-ED   Other backing rows              XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXb
EE-F5   Other backing rows              XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXb
F6-F7   Other backing rows (2 rows)     XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXb
-------- fixed Y-scroll starts ($F8) ---------------------------------------
F8-FD   Fixed Y-scroll ($F8-$FF)        XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXb
FE      Fixed Y-scroll                  XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXb
FF      Fixed Y-scroll                  bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
```

The `$F00F` rectangle comprises the `X` cells only: 25 rows × 31 columns = 775 bytes. The full
`$F027` possible-map union comprises `X` and `b`: 34 rows × 32 columns = 1,088 bytes. The normal
scrollable range is `$00-$C7`; the primary fixed window is `$D0-$DF`; and the special fixed
Y-scroll rows are `$F8-$FF`. The bulk of the overlap is outside the normal scrollable range,
although `$F027`'s wrapped map union also includes rows `$00-$07`.

For current-object drawing, the two source planes are shifted right by `X & 7` and written over
the existing destination at byte column `X >> 3` and pixel row Y, wrapping columns and rows.
For each destination bit, two zero source bits leave both background bits unchanged; otherwise
the two source bits replace the background bits. Equivalently, with shifted source bytes
`s0,s1` and destination bytes `d0,d1`, each output plane is
`sN | (dN & ~(s0 | s1))`. A large object reads and writes three bytes per row in each plane
(96 reads and 96 writes); a small object reads and writes two bytes per row in each plane
(32 reads and 32 writes), even when the horizontal shift is zero.

Controlled overlaps indicate background redraws run in record order before current-object draws,
which also run in record order. This explains why the earlier uniform-background equation failed:
background redraw interprets plane-0 map bytes as tile selectors, rather than blending each output
bit independently.

#### LCD and cartridge accesses

The following ordered LCD-write sequence has been checked against the behavioral model in
synthetic cases and eligible authentic replays. The placement of register-6 reads is inferred
from access counts, coverage and output comparisons, not an ordered read trace. `C` is RAM
`$015 | $40`; `x` and `y` are the relevant record coordinates; `q` is 3 for a large record and
2 for a small one. A register-6
read obtains a VRAM byte and a register-7 write stores one. Column register values below are raw
eight-bit values; the LCD uses their low five bits for the column and bit 7 for the plane.

1. For each enabled background redraw, write `C` to register 1. In column-major order, select map
   row `$E6 + (y >> 3) + r` in register 5 and column `(x >> 3) + c` in register 4, then read
   register 6, for `c,r = 0..q-1`. Rows wrap at 256.
2. For each plane and then column, write register 4 = `(x >> 3) + c + $80*plane` and
   register 5 = `y & $F8`, then write the `8*q` source rows to register 7, in increasing tile
   row and pixel-row order.
3. For each enabled current object, write `C` to register 1. For each plane, column, and pixel
   row, select the destination using register 5 = `y + row` and register 4 =
   `(x >> 3) + column + $80*plane`, then read register 6. Rows wrap at 256.
4. Write `C` to register 1 twice for a large object or once for a small one. For each plane and
   column, write register 5 = `y`, register 4 = `(x >> 3) + column + $80*plane`, then the
   16 or 8 composited rows to register 7.

The redraw pass precedes the object pass. Each pass visits records in ascending order. Within
each operation, source reads are plane-major, then column-major, then tile-row-major, with eight
rows per tile. A page-crossing indexed source read is preceded by a dummy read 256 bytes below
its final CPU address. The `RTS` also makes a dummy read at the stacked return address when it
falls in the cartridge window.

In isolated probes, RAM `$015` was read once per background redraw, three times per large sprite
and twice per small sprite, matching the respective register-1 write counts. For each sprite size
under both BIOSes, changing `$015` at an instruction boundary immediately after its first control
write changed the subsequent control writes. An interrupt-aware replacement cannot safely treat
`C` as one entry-time snapshot for an entire sprite; the exact read timestamps remain open.
The same isolated probes read each byte of the plane-0 graphics base twice per selected tile
and each byte of the plane-1 base once per tile. In a separate synthetic small-redraw test,
changing `$006` after the first VRAM write left the first tile sourced from the old base but
made the next tile use the new base under both BIOSes. A whole-call pointer snapshot is therefore
insufficient when those inputs can change concurrently; the exact pointer-read schedule is open.
A further synthetic test enabled and positioned the second sprite record after the first sprite's
first VRAM write; both revisions then drew that second sprite. Thus later sprite records also
cannot generally be treated as an entry-time snapshot.

#### Binary-mode timing and returns

For uninterrupted calls with safe graphics sources, define `T(s)` as 64 times `s >> 5`, plus two
master clocks for each source-row read that crosses an indexed page. For each plane base `B`, row
`r = 0..7` crosses when `(B & $FF) + 8*(s & 31) + r > $FF`. Count both planes.

Start at 6,326 master clocks and add, for every enabled operation:

| Operation | Additional clocks |
| --- | --- |
| Large background redraw | `9,084 + sum(T(s))` over its nine captured map selectors |
| Small background redraw | `4,270 + sum(T(s))` over its four captured map selectors |
| Large current object | `23,326 + 1,516*(X & 7) + sum(T(s))` over its four wrapped selectors |
| Small current object | `7,556 + 540*(X & 7) + T(s)` |

This formula accounts for the previously observed background-dependent timing: map selectors
determine both the graphics and the indexed-page costs. The all-`$FF` table takes 6,326 clocks
and issues no LCD accesses.

In the checked calls A, X, and Y are preserved, and S is restored to the caller. With D clear,
N and Z reflect the restored A, C is set, V is clear, and I and the stored B bit are preserved.
The checked calls leave scroll, AY registers and address, mapper registers, and UART clock accesses
unchanged. LCD state remains unchanged for an empty table; otherwise the final LCD control is
`$015 | $40` and the final address/plane follows the last register-7 write in the sequence above.
Observed non-stack RAM writes are confined to `$000-$003`, `$018-$01F`, and `$300-$3C7`;
the final `$300-$307` bytes matched the final table record in the eligible replays and synthetic
cases.
For an all-disabled table in binary mode, 16 synthetic cases per BIOS also found no writes to
`$000-$003`, `$018-$01F`, or `$308-$3C7`; all eight bytes of `$300-$307` were written and
received the final record.

#### Scratch state and observed consumers

The following final-state model applies to uninterrupted binary-mode calls with stable inputs and
graphics sources unaffected by service writes or read side effects. Start with the entry values;
process enabled redraws in ascending record order, then enabled objects in ascending record order.
Within `$000-$003` and `$018-$01F`, each operation changes only the listed locations. Let `B1`
be the plane-1 graphics base, `x,y` the operation's coordinates, and `s` the last selector in that
operation: the last captured map selector for a redraw, the object selector for a small sprite,
or `(selector + 3) & $FF` for a large sprite.

| RAM | Either operation | Redraw | Object |
| --- | --- | --- | --- |
| `$000-$001` | | unchanged | `$03B0` for large, `$03A0` for small, little-endian |
| `$002` | `B1 & $FF` | | |
| `$003` | `((B1 >> 8) + (s >> 5)) & $FF` | | |
| `$018` | `$80 \| (x >> 3)` | | |
| `$019` | | `y & $F8` | `y` |
| `$01A` | `s` | | |
| `$01B` | | `0` | `1` |
| `$01C` | `0` | | |
| `$01D` | | `0` | unchanged |
| `$01E` | | `x >> 3` | unchanged |
| `$01F` | | `($E6 + (y >> 3)) & $FF` | unchanged |

For each redraw, the `q*q` captured map selectors also overwrite `$308 + c*q + r`, where `q` is
3 or 2 for a large or small record and `c,r = 0..q-1`. The selection uses the map before that
redraw writes VRAM. Later redraws and objects can overwrite the same slots; bytes not written by
any operation retain their entry values.

For each current-object draw in the checked cases, the service also stores the destination before
and after compositing in RAM. Let `h` be the object's height, 16 or 8, and let `c` range over
its three or two destination byte columns. For plane `p = 0,1` and row `r = 0..h-1`, the pre-draw
destination byte is stored at `$308 + 48*p + h*c + r`; the composited byte is stored at
`$368 + 48*p + h*c + r`. The destination coordinates wrap as in the rendering model above.
If later sprites write the same buffer slot, the last such write determines its final value.
In 28,516 eligible masked corpus replays, all buffer slots modeled for drawn sprites matched.
The expanded model compares final values and write sets throughout `$000-$003`, `$018-$01F`
and `$308-$3C7` in 256 overlapping and 2,052 selector/sentinel synthetic cases per BIOS,
with varied initial scratch values.
Another 1,024 isolated redraw cases per BIOS test the column-major selector layout. These
equations describe final values and whether a byte was written, not the timing or intermediate
values of the scratch accesses.
The expanded model also matched all 28,518 masked replays across 62 cartridges, both BIOSes and
four 1,000-frame campaigns, with no skips or mismatches. This run privately included BIOS-window
graphics sources in the two Mini Golf calls discussed below.

For an uninterrupted call, synthetic write-set checks also found contiguous stack writes beginning
at entry S and descending with eight-bit wrap. The span was nine bytes for an empty table, 11
for an isolated redraw of either size, 13 for an isolated large object, and 18 for an isolated
small object. The greatest applicable span matched 256 multi-record cases per BIOS. The isolated
tests covered four entry S values including wrap, four positions and four selectors in records
0, 7, 8 and 15. The span also matched all 7,196 IRQ-masked replays from 62 cartridges and both
BIOSes in the 1,000-frame no-input campaign. Stack contents and individual access times are not
specified by this observation; interrupts can add further stack writes.

The scratch-consumption probe observes bytes written during each authentic call and cartridge-code
reads before an intervening write, until the next `$F027` entry or campaign end. Across the four
1,000-frame campaigns, 62 cartridges and both BIOSes, it tracked 28,482 returns, including
19,846 interrupt-spanning returns; 34 calls remained in flight at the end of their campaigns.
Of 496 cartridge/BIOS/campaign combinations, 24 had apparent read-before-write accesses. Replaying
those combinations distinguished indexed-store dummy reads from read-modify-write instructions:
only Tough Guy's controller-cycle campaign consumed scratch values, at `$39C-$3A3`, once per
address under each BIOS. The last writes to those bytes during the observed call were attributed
to BIOS code outside the tracked interrupt context. At that return they matched rows 4–11 of
plane 1, column 0 of the final large object, as predicted by the buffer model.

This is bounded execution evidence, not a universal caller-clobber guarantee. Interrupt handlers
and code outside the cartridge window are not independently covered as consumers; the recorded
write set may include interrupt-handler writes; a window ends at the next `$F027` entry; and
interrupt-context attribution is diagnostic rather than a proof about nested interrupts.

#### Catalog audit of `$F027` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with
the controller-cycle schedule repeated in the second half. All 124 baseline runs passed and
registered pressed controller reads. The tracer recorded 13,324 completed calls across 66
BIOS/cartridge pairs. Of these, 9,894 spanned an IRQ; eight additional calls remained open at the
cutoff. No link traffic was supplied. The LCD sampled written VRAM after 10,974 returns, and the
CPU read written VRAM after 8,518 returns.

Replays inverted A/C/Z/N/V together after every return and matched all 66 baselines. Inverting X/Y
together changed Box Forum and Nightmare of Santa Claus under both BIOSes. Separate Bit and UMC
replays isolated Y for Box Forum and X for Nightmare. Inverting final LCD address, plane and
increment together changed only Mars Voyage under both BIOSes. Separate replays found the final
increment mode responsible; address and plane mutations matched.

The post-return RAM trace recorded first reads before rewrite at `$39C-$3A3` in Tough Guy under
both BIOSes. Inverting the tracked RAM writes together changed only that title under both BIOSes.
Separating low scratch, the copied record at `$300-$307`, and the remaining compositor buffer
located the effect in the buffer. Each of `$39C-$3A3` independently changed the Tough Guy replay
under both BIOSes. No other tracked scratch address was read before rewrite in this campaign.
These observations refine post-return output requirements; they do not remove in-flight scratch,
LCD-write order, timing or interrupt requirements.

The replays compared executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio
through frame 2,000. Stack history was excluded and mutated scratch bytes were normalized until
rewritten. Both authentic BIOSes were executed as black boxes. Other input paths, link activity,
and callbacks outside this campaign remain untested.

#### Partial event timing

In isolated I-masked tests with all other record gates disabled, a single enabled operation in
record `r = 0..15` first writes LCD register 1 at the following emulator instruction-boundary
master-clock offsets from service entry:

- Background redraw: `166 + 44*r + (r >= 8 ? 6 : 0)`.
- Current object: `1,132 + 340*r + (r >= 8 ? 44 : 0)`.

The tests used X = 0, Y = `$20`, binary mode and synthetic RAM graphics, and both BIOS revisions
agreed for all 32 cases. These are isolated first-event observations, not a schedule for later
events, multiple active records or interrupt-spanning calls, and they are not physical bus timing.

For the first observed calls in Tough Guy, Time Warrior and Box Forum, paired probes forced the
same binary-mode status except for I and reset the periodic IRQ phase at entry. With I clear,
each call took one or two IRQs and had the same final VRAM hash and VRAM-write count as its
I-masked counterpart under both BIOSes. Whole-RAM hashes differed, so this is not machine-state
equivalence. First calls in Pipemania and GP Race took no IRQ in the same setup and serve only
as controls. These few reset-phase probes do not define general interrupt interference.

A broader paired replay cloned each authentic binary-mode entry with its original IRQ phase:
one copy retained its original interrupt state, while the other masked and suppressed IRQs.
Across 62 cartridges, both BIOSes and four 1,000-frame campaigns, all 28,518 entries returned
in both copies. Of these, 19,880 original-state copies took IRQs and none took an NMI. For every
IRQ-spanning pair, final VRAM, compositor scratch, tracked inputs, A/X/Y/S and status other
than I, LCD register state and mapper registers matched, while other non-stack RAM differed.
The 8,638 pairs without an interrupt matched in these categories and elapsed time. There were
no decimal or pending-NMI skips or timeouts. A diagnostic self-test checks the difference
categories and their deliberate exclusion of stack and I.

These are paired emulator replays, not evidence that interrupts are universally harmless: the
comparison excludes stack contents and does not establish ordered access times, full AY/UART
state, injected NMI behavior, or altered handlers. An IRQ-aware
replacement must still allow for live inputs and handler interference.

`tests/gamatebiosf027.c` checks these models using purpose-written RAM graphics and private
in-memory cartridge overlays, without publishing source or output bytes. Under each BIOS revision,
1,024 isolated sprite cases and 1,024 isolated background cases covered every record, all horizontal
bit offsets at ordinary and wrapped columns, two vertical positions, and varied synthetic data.
Another 256 combined cases tested multiple records, overlapping operations and map/destination
aliasing. A further 2,052 cases exercised all 256 selectors in records 0, 7, 8 and 15, including
the current-object disable marker and background selector `$FF`. All compared complete final VRAM
and access counts; the combined and selector cases additionally checked ordered LCD writes, ordered
cartridge reads, returned status and exact timing with varied LCD controls and source-page offsets.
No mismatches were found.

The four standard 1,000-frame campaigns covered 62 cartridges and both BIOSes. Of 28,518 service
entries, 28,516 matched the predicted final VRAM, access counts, ordered LCD writes, ordered
cartridge reads, registers, bounded RAM side effects, selected peripheral state, and exact
masked-replay timing; two accesses beyond the cartridge window were conservatively excluded from
the model.
Both exclusions are the same Mini Golf long-Start call under the two BIOS revisions; a modeled
tile range extends into the BIOS window, ending at `$E0E7`. Its BIOS-sourced output was not
included in that cartridge-only replay.
An opt-in private-memory replay using the local BIOS bytes as graphics input subsequently matched
all 65 Mini Golf long-Start calls per revision, including the formerly skipped call. In that call,
an otherwise identical model with BIOS-window source bytes replaced by zero produced different
final VRAM under each revision. Thus an independent replacement cannot assume BIOS-window source
contents are immaterial in this observed context. The comparison does not expose firmware bytes
or establish that a replacement must reproduce the authentic BIOS's contents.
The replay masks IRQs and is not a measurement of interrupt-spanning call timing. Controlled
decimal-mode probes did not follow this binary-mode model, including an apparently disabled table
that still performed VRAM writes. D-clear entry is therefore a requirement for this specification,
not an assertion that decimal mode behaves identically.

The complete ABI is still open: later bus-event timestamps, intermediate scratch and stack contents,
other live input dependencies, unsupported decimal-mode behavior and interrupt interference
require further work.
The model does not yet establish behavior for side-effectful graphics sources.
Galaxy Invaders reads its inherited
`$021` before later setting it for its first service call; the entry-state implications are in
[`BIOS_ENTRY_RAM_ANALYSIS.md`](BIOS_ENTRY_RAM_ANALYSIS.md).

#### Magic Jigsaw's transient compositor frame split

A baseline 1,000-frame controller-cycle comparison of Magic Jigsaw under UMC and SWK
reproduced the documented replacement mismatch. After first matching at frame 2, video diverged
again at frame 14 and matched on 928 frames. After first matching at frame 5, VRAM diverged again
at frame 13 and matched on 978 frames. Entry master clocks and the `$012-$013` random state are
identical (`$358A`). The controller-cycle call trace reaches `$F030` first at frame 846, well after
this split, so the random service cannot cause its first occurrence.

The frame-12 `$F027` call accounts for the split. Both runs enter it at the same master clock with
the same CPU registers and LCD state, take 107,034 master clocks, accept three IRQs, and issue 720
VRAM data writes. Their ordered address, plane, and value sequences are identical. Their event
timing is not: SWK's first data write is 394 clocks later than UMC's, and the event offset ranges
from 612 clocks late to 458 clocks early over the call. The frame-13 boundary falls 100,334 clocks
after call entry. UMC performs seven plane-0 writes immediately before that boundary, at call
offsets 100,026 through 100,302; SWK performs the corresponding writes after it, at offsets 100,462
through 100,642. The boundary therefore captures seven differing VRAM bytes. Those bytes converge
by frame 14, where progressive LCD rendering shows an 11-pixel difference; pixels match again at
frame 15.

In this campaign, UMC's 66 `$F027` calls all pass the independent output model. SWK produces the
same output and total timing in the 66 isolated replays, while differing in the model's expected
stack write set; the live IRQ comparison reports no VRAM, scratch, input, register, LCD, or mapper
difference between masked and interrupt-enabled replays. These checks do not negate the event-phase
evidence from the full run: the model checks ordered LCD values and total duration, not the complete
per-write timing schedule.

An initial wait-only retiming moved the boundary writes earlier and left the frame-14 video
difference in place. The subsequent implementation reuses the large-object source cursor's
low index bits between rows, reduces the waits before output, and keeps the LCD column and
plane in Y while writing both buffers. SWK now matches UMC's 52-clock source reads within each
tile and 46-clock writes within each column. The source tile transition is 456 SWK / 422 UMC
clocks in the ordinary synthetic case. The first LCD data write follows UMC by two clocks in
both the ordinary and wrapped cases. The five transitions between write columns take
78/78/82/78/78 SWK versus 76/70/76/76/70 UMC clocks. All 96 write timestamps and exact total
duration are asserted in both cases, and the existing synthetic object IRQ checks still pass.
The evidence comes from the emulator's LCD and cartridge-bus callbacks with synthetic data
under both BIOSes.

The continuous Magic Jigsaw replay now shows equal VRAM at frame 13 and equal pixels at frame 14.
The changed frame-12 call enters 20 clocks earlier than UMC and still takes 107,034 clocks,
accepts three IRQs, and issues the same 720 data writes in order.
In the 1,000-frame paired controller-cycle run, the first subsequent differences moved from
frame 14 to 20 for video and from frame 13 to 80 for VRAM. Frame 20 differs by three pixels.
The paired run matches 927 of 1,000 video frames (baseline 928)
and 978 VRAM frames (unchanged). Its maximum differences grew from 99 to 120 pixels and from
9 to 11 VRAM bytes. These later differences remain outside the original seven-write split.

Starting both BIOSes from the same UMC entry snapshot also removes the captured-frame mismatch
in Magic Jigsaw's third live `$F027` replay. The min/max offsets across its 1,434 ordered LCD
events narrow from −458/+612 to −258/+394 master clocks. The 1,000-frame controller-cycle
campaign yields these counts of calls with a captured-frame mismatch:

| Cartridge | Calls per IRQ mode | IRQ enabled, baseline → revised | IRQ masked, baseline → revised |
| --- | ---: | ---: | ---: |
| Magic Jigsaw | 66 | 24 → 11 | 23 → 11 |
| Witty Apee | 60 | 38 → 28 | 40 → 25 |
| Brick Blaster | 195 | 0 → 0 | 0 → 0 |

Across these 642 replays per build, ordered LCD values, final VRAM, and total call duration
match UMC. Scratch writes during a call and arbitrary callback or NMI behavior remain open.

On the same input schedule, the boot diagnostic samples equal SWK video hashes at frames 1,
60, and 1,000 before and after the change. The 1,000-frame runs end with equal VRAM hashes, AY
registers, and IRQ, LCD, VRAM, and AY write counts. Audio hashes at frames 60 and 1,000, the
final PC and RAM hash, and the number of controller reads differ. Both runs have 613 audible
frames. These comparisons leave the later LCD and audio phase differences open.

A paired sweep of all 62 local cartridges compared 1,000 controller-cycle frames per title
against UMC before and after the change. The collection includes 16–512 KiB images and the
4-in-1 mapper.

| Matching frames | Baseline | Revised | Titles improved / regressed |
| --- | ---: | ---: | ---: |
| LCD | 55,147 | 55,284 | 17 / 3 |
| VRAM | 55,208 | 55,261 | 15 / 3 |
| LCD with `$F000` art controlled | 59,201 | 59,343 | 17 / 3 |
| VRAM with `$F000` art controlled | 59,307 | 59,364 | 15 / 3 |

Magic Jigsaw, Legend of Dragon Knight, and Myth of Asamia lose 1, 3, and 3 matching LCD
frames respectively. Cosmic Fighter, Legend of Dragon Knight, and Myth of Asamia lose 4, 3,
and 2 matching VRAM frames. Witty Apee gains 30 LCD matches, with its maximum difference
growing from 123 to 134 pixels. Mars Voyage has no later LCD divergence after first matching
at frame 2 in the revised run. In the refreshed table, Witty first differs again in LCD at frame
16 (previously frame 11) and in VRAM at frame 23; it matches 819 LCD and 830 VRAM frames. The full
current per-title comparison is in the
[replacement analysis](BIOS_REPLACEMENT_ANALYSIS.md#umc-versus-swk-current-62-cartridge-input-comparison).

### IRQ-gated counter wait: `$F003`

The original 1,000-frame report contains 7,424 `$F003` calls. Its 62 uninterrupted calls are evenly
split between the two BIOS revisions and span 19 titles. Every uninterrupted call takes 42 master
clocks and has the same register, RAM-write, status, and hardware-effect shape.

| Observable | Contract |
| --- | --- |
| Entry A | Ignored; A returns zero. |
| Entry RAM `$00B` | Values `$00-$07` wait (8 to 1 IRQs); values `$08-$FF` return immediately. |
| RAM `$00B` on return | Written as zero. |
| Registers | X, Y, and S are preserved. |
| Status | C and Z set; N clear; B, D, I, and V preserved. |
| Ready-path timing | 42 master clocks when the wait condition is already satisfied. |
| Other hardware | No VRAM, LCD, AY, mapper, or UART effects in uninterrupted calls. |

An exhaustive entry-byte matrix tested all 256 `$00B` values in the first authentic call context of
each of the 30 titles observed using `$F003`, under both BIOS revisions (15,360 probes). Values
`$00-$07` took exactly `8 - n` periodic IRQs, where `n` is the entry value; every value `$08-$FF`
returned on the 42-master-clock ready path without an IRQ. All probes returned with `$00B=0`, A=`$00`,
X/Y/S preserved, and status `(P_in & $7C) | $03`. Ready-path probes wrote only `$00B` and had no
peripheral effects. The counter was changed only in the probe's private in-memory machine state.

This establishes the complete byte-domain contract across every observed caller's first call
context. Later call contexts were not individually perturbed. Wait-path timing varies with
title-specific IRQ callback work; RAM and peripheral changes during IRQ-spanning calls must not be
attributed to `$F003` without separating callback effects. The callback's intermediate counter
updates were not traced directly.

#### Catalog audit of `$F003` outputs

The local user-supplied UMC/NCR and Bit Corporation BIOSes and all 62 cartridge images were run
in Superwhizkid for 2,000 post-entry frames per pair. The comparator's `controller_cycle` schedule
repeated in frames 1–1,000 and 1,001–2,000. All 124 runs passed with reads of pressed controller
inputs. Under each BIOS, 37 cartridge images entered `$F003` 5,725 times. Of these calls, 5,718
returned within the window, 606 took the 42-clock ready path, and seven were in progress at the
cutoff. Bomb Blaster's alternate dump also had one call per BIOS whose entry counter already met
the threshold and which took an IRQ before returning. No link traffic was supplied.

The temporary tracer paired calls by return address and stack depth and followed the returned
registers, individual flags, and physical RAM `$00B` through subsequent code. CPU operand reads,
stack saves, and writes were recorded separately. Only derived addresses, counts, register
summaries, and comparison digests were retained in temporary storage. Both BIOSes were executed as
black boxes.

| Output | First-use evidence across 11,436 returns | Replacement contract |
| --- | --- | --- |
| `$00B=0` | Read before rewrite on 11,432 returns. First readers were later BIOS waits, the IRQ counter update, and cartridge code in Dino Ball and Volcano Panic. Only four returns had a write first. | Primary. Clear the counter before returning. |
| Z=1 | Tennis branched on Z immediately at `$891D` in 229 returns per BIOS. | Primary. Set Z before returning. |
| A=`$00`, C=1, N=0 | The first A read was a BIOS stack save on 32 returns. The first C read was an IRQ-wrapper status save on four returns. N was overwritten before a read on every return. | Secondary, based on the separate A/C/N replay below. |
| V preserved | The first V read was an IRQ-wrapper status save on 5,230 returns. | Secondary, based on the V replay below. |
| X/Y, D/I, and S preserved | X/Y were subsequently used in both BIOS and cartridge code. Later arithmetic used D, IRQ delivery used I, and the paired returns restored S in every call. | Preserve X/Y and D/I and balance the stack. The catalog exercised D clear. |

The first Tennis read occurred on the frame-722 ready return. Clearing only Z on that return
changed the next PC from `$8932` to `$891F` under both BIOSes. In Dino Ball, changing only `$00B`
from zero to eight on the frame-347 return changed execution in that frame under both BIOSes.

All 74 BIOS/cartridge pairs that reached `$F003` were replayed through frame 2,000. Inverting A/C/N
together after every return matched all 74 baselines. Inverting V alone also matched all 74.
Adding Z to the A/C/N mutation changed only the two Tennis runs. The comparisons covered the
executed PC sequence, frame clocks, video, VRAM, non-stack RAM, AY registers, and audio. The
stack page was excluded from the digests because interrupt and service saves can leave copies
of the changed values there. The classifications apply to the exercised post-return paths.
The wait still has to allow IRQ and callback progress and preserve the timing of the ready path.

### IRQ-gated counter wait: `$F006`

The validated report contains 6,454 `$F006` calls; 192 uninterrupted calls are evenly split between
the two BIOS revisions and span 15 titles. Every uninterrupted call takes 42 master clocks and has
the same register, RAM-write, status, and hardware-effect shape.

| Observable | Contract |
| --- | --- |
| Entry A | Ignored; A returns zero. |
| Entry RAM `$00B` | Values `$00-$04` wait (`5 - n` IRQs); values `$05-$FF` return immediately. |
| RAM `$00B` on return | Written as zero. |
| Registers | X, Y, and S are preserved. |
| Status | C and Z set; N clear; I, D, and V preserved. |
| Ready-path timing | 42 master clocks when the wait condition is already satisfied. |
| Other hardware | No VRAM, LCD, AY, mapper, or UART effects in uninterrupted calls. |

An exhaustive entry-byte matrix tested all 256 `$00B` values in the first authentic call context of
each of the 26 titles observed using `$F006`, under both BIOS revisions (13,312 probes). Values
`$00-$04` took exactly `5 - n` periodic IRQs, where `n` is the entry value; every value `$05-$FF`
returned on the 42-master-clock ready path without an IRQ. All probes returned with `$00B=0`, A=`$00`,
X/Y/S preserved, and status `(P_in & $7C) | $03`. Ready-path probes wrote only `$00B` and had no
peripheral effects. The counter was changed only in the probe's private in-memory machine state.

This establishes the complete byte-domain contract across every observed caller's first call
context; later call contexts were not individually perturbed. With IRQs masked and `$00B=0`, earlier
probes in Dinosaur Park and Witty Apee did not observe a clean return within a 10-million-instruction
bound. The IRQ path therefore depends on IRQ progress, but the callback's intermediate counter
updates were not traced. Wait-path timing varies with IRQ phase and callback work; RAM and peripheral
changes during IRQ-spanning calls must not be attributed to `$F006` without separating callback
effects.

#### Catalog audit of `$F006` outputs

Both local authentic BIOS revisions ran all 62 cartridge images for 2,000 post-entry frames per
pair, with the `controller_cycle` input schedule repeated in the second 1,000 frames. All 124
runs completed with pressed controller reads. Under each BIOS, 38 images reached this slot.
The two BIOSes returned from 14,770 calls combined, including 1,338 uninterrupted calls. Calls
still in progress at the frame limit are excluded from return observations. No link traffic was
supplied.

The temporary tracer followed registers, flags and `$00B` from each return until first read or
overwrite, including later BIOS and interrupt execution. It treated stack saves separately from
other reads and retained derived counts and comparison digests only. Both BIOSes were run as
black boxes.

| Output | First-use observations | Replacement contract |
| --- | --- | --- |
| `$00B=0` | Read before overwrite after 14,766 returns. Later waits, IRQ counter updates, and cartridge code consume the value. | Primary. Clear the counter. |
| X/Y, D/I, S | Subsequent execution consumes X/Y and D/I. The observed returns balance S. | Preserve Y and D/I and balance S. Honor the IRQ callback ABI for X, which can change during a wait. |
| A, C/Z/N and V | There were no non-save first reads before overwrite. A was first saved on 212 returns, C on 2, Z on 2, N on 2, and V on 6,832. | Secondary, subject to the replay evidence below. |

All 76 BIOS/cartridge pairs that reached the slot were replayed through frame 2,000. Inverting
A/C/N together, A/C/Z/N together, or V alone after each return matched their corresponding
baselines in executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio.
The stack page was excluded because saved copies of altered values can remain there. This
classification covers the exercised post-return paths. IRQ and callback work during waits and the
42-clock ready path remain part of the service behavior.


### IRQ-gated counter wait: `$F009`

The available completed-call report contains 4,070 balanced `$F009` calls across 41 titles, 2,035
per BIOS revision. Of these, 4,054 span an IRQ or NMI; the 16 uninterrupted calls, from six titles,
are evenly split between BIOS revisions. All 16 take 42 master clocks and have the same register,
RAM, status, and hardware-effect signature. Across all 4,070 completed calls, A returns zero, X/Y/S are
preserved, and C/Z are set, N is clear, and B/D/I/V are preserved. X preservation is an observed
corpus result, not a guarantee when a callback changes X (see the synthetic probe below).

| Observable | Contract |
| --- | --- |
| Entry A | Ignored; A returns zero. |
| Entry RAM `$00B` | Values `$00-$17` wait `24 - n` IRQs (`n` is the numeric entry value); `$18-$FF` take the ready path. |
| RAM `$00B` on return | Written as zero. |
| Registers | X, Y, and S are preserved on the ready path and in observed corpus calls. A waiting call can expose a callback-modified X. |
| Status | C and Z set; N clear; B, D, I, and V preserved. |
| Ready-path timing | 42 master clocks when the wait condition is already satisfied. |
| Other hardware | No peripheral effects in uninterrupted calls. IRQ-spanning calls include callback effects. |

An exhaustive entry-byte matrix tested all 256 `$00B` values in the first authentic call context
of every title observed using `$F009`: 41 titles under both BIOS revisions (20,992 probes). Values
`$00-$17` took exactly `24 - n` periodic IRQs, where `n` is the entry value; every value `$18-$FF`
returned on the 42-master-clock ready path without an IRQ, wrote only `$00B`, and produced no VRAM,
LCD, scroll, AY, mapper, or UART effects. Every probe returned with `$00B=0`, A=`$00`, X/Y/S
preserved, C/Z set, N clear, and B/D/I/V preserved; none raised an NMI. The counter was changed only
in the probe's private in-memory machine state.

This establishes the complete byte-domain contract across every observed caller's first call
context. Later call contexts in each title were not individually perturbed. The callback's
intermediate counter updates were not traced directly. Wait-path elapsed clocks vary with
title-specific IRQ callback work; RAM and peripheral changes in IRQ-spanning calls must not be
attributed to `$F009`.

A purpose-written synthetic cartridge supplied an IRQ callback that changed A, X, and Y during a
one-IRQ `$F009` wait. With both BIOS revisions, X returned as the callback's new value while Y was
restored, A returned zero, and S was restored. The previous unconditional X-preservation statement
therefore applies only to the uninterrupted/observed caller contexts, not arbitrary callbacks.
The synthetic cartridge used the documented header identifier, but no commercial program or asset
bytes.

#### Catalog audit of `$F009` outputs

Both local authentic BIOS revisions ran all 62 cartridge images for 2,000 post-entry frames per
pair, with the `controller_cycle` input schedule repeated in the second 1,000 frames. All 124
runs completed with pressed controller reads. Under each BIOS, 44 images reached this slot.
The two BIOSes returned from 5,844 calls combined, including 66 uninterrupted calls. Calls
still in progress at the frame limit are excluded from return observations. No link traffic was
supplied.

The temporary tracer followed registers, flags and `$00B` from each return until first read or
overwrite, including later BIOS and interrupt execution. It treated stack saves separately from
other reads and retained derived counts and comparison digests only. Both BIOSes were run as
black boxes.

| Output | First-use observations | Replacement contract |
| --- | --- | --- |
| `$00B=0` | Read before overwrite after 5,840 returns. Later waits, IRQ counter updates, and cartridge code consume the value. | Primary. Clear the counter. |
| X/Y, D/I, S | Subsequent execution consumes X/Y and D/I. The observed returns balance S. | Preserve Y and D/I and balance S. Honor the IRQ callback ABI for X, which can change during a wait. |
| A, C/Z/N and V | There were no non-save first reads before overwrite. A was first saved on 20 returns, C on 8, Z on 0, N on 0, and V on 3,092. | Secondary, subject to the replay evidence below. |

All 88 BIOS/cartridge pairs that reached the slot were replayed through frame 2,000. Inverting
A/C/N together, A/C/Z/N together, or V alone after each return matched their corresponding
baselines in executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers and audio.
The stack page was excluded because saved copies of altered values can remain there. This
classification covers the exercised post-return paths. IRQ and callback work during waits and the
42-clock ready path remain part of the service behavior.


### Two-plane VRAM zero-writer and LCD-control service: `$F00C`

The paired completed-call corpus contains 248 `$F00C` calls: 124 per BIOS revision across 57 titles.
Every call writes 12,800 VRAM bytes and 13,602 LCD registers. The corpus includes calls spanning
seven or eight IRQs, so those totals are not by themselves a clean measure of service-only timing or
peripheral effects.

The first call in each of the 57 titles was probed under both BIOS revisions, with the input status
preserved except for setting I and with VRAM prefilled to `$FF`. All 114 probes had the same main
effect profile: A returns `$40`, the output LCD flags are `$03`, the VRAM pointer ends at `$1900`,
12,800 distinct VRAM locations are written in 247,326 master clocks, and the cartridge ROM read
count is one. Detailed traces in Baseball, Dino Ball, and Volcano Panic identify that single read as
the stacked return-address dummy fetch, not a cartridge data input. Per-plane write coverage is
`$0000-$18FF` in both planes. A streaming value-count check in Baseball found zero-valued output
bytes for `$015` inputs `$00`, `$40`, and `$FF` under both BIOSes, without retaining the VRAM payload.

The first-call RAM access map in those detailed probes reads `$015` and stack bytes; it writes
`$01E` and stack bytes. Separate A, X, and Y perturbations in Baseball did not change the measured
operation. Across the tested `$015` patterns, A returns `$40` OR the `$015` input, X returns `$00`,
Y returns `$C8`, and S is preserved. With I set, C is set, Z is clear, and N follows returned A;
I, D, and V were preserved under the tested input flags. Timing remained 247,326 clocks across the
tested register and `$015` values.

Controlled one-bit `$015` perturbations in Baseball, paired across both BIOS revisions, show that
bits 0, 4, 5, and 7 respectively add `$20`, `$08`, `$04`, and `$10` to the outgoing LCD flags.
Bits 1-3 did not change LCD flags or VRAM coverage in those probes. Bit 6 changes the clear's
address pattern: instead of every address through `$18FF`, each plane receives a write at every
`$20`-byte interval through `$1CC0` (231 distinct addresses per plane), while the total remains
12,800 writes and the final pointer is `$1CE0`. This sparse path also matched in Dino Ball and
Volcano Panic under both BIOSes.

Combined `$015` values `$00`, `$3F`, `$40`, `$41`, `$50`, `$60`, `$C0`, `$7F`, and `$FF` were
tested in Baseball. The flag contributions compose independently:
`out_lcd = $03 | (bit 0 ? $20 : 0) | (bit 4 ? $08 : 0) | (bit 5 ? $04 : 0) | (bit 7 ? $10 : 0)`.
Bit 6 does not add an LCD flag; it selects the `$20`-stride address pattern. For every tested value
with bit 6 set (`$40`, `$41`, `$50`, `$60`, `$C0`, `$7F`, and `$FF`), the same flags and address
coverage were reproduced under both BIOS revisions. In sparse mode, the 462 unique locations are
231 addresses per plane, with identical coverage in both planes.

A full `$015` byte sweep (`$00-$FF`) was then run at Baseball's first `$F00C` occurrence under
both BIOS revisions, for 512 isolated probes. Every value matched the observed contract: A is
`$40 | RAM[$015]`; the LCD-flag formula above holds; bit 6 alone selects the sparse address set;
and X, Y, S, status, timing, write counts, VRAM coverage, and final pointer all matched their
expected invariants. Each probe took 247,326 master clocks and issued 12,800 VRAM writes and 13,602
LCD writes. The two BIOS revisions had no non-hash field or coverage differences, and their
whole-RAM hashes matched for every input value. This closes the `$015` byte-value map for this
authentic call context, but does not establish the hardware meaning of the stride or behavior in
every caller context.

The only alternate A result in the completed-call corpus is `$60`, in both BIOSes for Time Warrior's
second `$F00C` call. Probing that authentic occurrence shows outgoing LCD flags `$07`; changing
`$015` to zero changes A to `$40` and the flags to `$03`, while setting `$015` to `$20` reproduces
the authentic result. This confirms that `$015` is an active LCD-control input, not merely scratch.

Four title pairs have different whole-RAM hashes between BIOS revisions, although their reported
registers, counts, extents, and the checked read/write address sets match. The paired-snapshot
follow-up below localizes the differences to pre-existing, unchanged stack bytes. The ordered-port
analysis explains the bit-6 stride in the emulator; physical-hardware validation remains open.
Controlled calls mask IRQs to isolate the service; this does not imply that a replacement should
suppress the IRQs that occur during authentic calls.

#### Catalog audit of `$F00C` outputs

The local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each,
with the controller-cycle schedule repeated in the second 1,000 frames. All 124 runs passed.
Temporary diagnostic replays inverted returned fields after each completed call and compared
executed PCs, frame clocks, video, VRAM, non-stack RAM, AY registers, and audio to the
corresponding baseline through frame 2,000. The stack page was excluded, and mutated scratch
was normalized until overwritten. Authentic firmware was executed as a black box. No link
traffic was supplied.

The 2,000-frame catalog audit observed 604 completed calls across 122 BIOS/cartridge pairs.
The CPU read cleared bytes after 176 calls, and the LCD sampled cleared bytes after 591 calls.
Across all 122 pairs, changing A and C/Z/N/V together after each return matched the baseline.
Changing X/Y together changed Famous 7 and One Million Whys under both BIOSes. Individual Bit
replays showed that Famous 7 depends on Y and One Million Whys depends on both X and Y.
No post-return read of the tracked `$01E` residue was observed. Changing the final LCD increment
mode alone changed Bao Qing Tian and Boom in Bit replays. The combined scratch and LCD-address
mutation changed four BIOS/cartridge pairs. Separately inverting the final address, plane or
`$01E` matched all four baselines, while changing increment mode changed all four.

#### `$F00C` executable contract

The diagnostic-only `gamatebiosf00c` checker models the complete ordered LCD write sequence,
register/status results, scratch effects, and service-only timing:

1. Read the cached LCD-control input from RAM `$015` and write that value OR `$80` to LCD register 1.
2. Write `$00` to scratch `$01E`. For each row `r = 0..199` in ascending order, read `$01E`,
   write that byte to register 4, write `r` to register 5, then write 32 zero bytes to register 7.
3. Write `$80` to `$01E`. Repeat the same 200 rows.
4. Read `$015` again, write that value OR `$40` to LCD register 1, and return.

Without interference, each plane receives 6,400 zero writes; the service issues 13,602 LCD writes.
The byte `$01E` is read once per row to obtain the value written to register 4 and, absent
interference, ends at `$80`. No other non-stack RAM writes were observed; `$015` is the only
non-stack byte read before any service write. The largest observed masked stack depth was two
bytes below entry S. A cartridge read at the pulled return address is the CPU's RTS dummy read,
not a graphics input.

The service does not change bit 6 in the first register-1 write. In this emulator, that bit controls
the LCD data-port increment, explaining the earlier sparse coverage without a separate BIOS
clear algorithm: when bit 6 is clear, the writes cover `$0000-$18FF` in each plane. When it is
set, each row's 32 data writes advance by `$20`; their union is the 231 addresses
`$0000,$0020,...,$1CC0` in each plane, with repeated overwrites. Other VRAM bytes are preserved.
The final pointer is `$1900` or `$1CE0`, respectively. The physical LCD behavior is not established
by this emulator-based result.

Returns and preserved state:

- A is the second `$015` value OR `$40`, X=`$00`, Y=`$C8`; S is restored. Entry A, X, Y, C and the
  existing VRAM and LCD addresses do not change the port sequence.
- In the emulator's stored status-byte representation,
  `P_out = (P_in & $5C) | $21 | (A & $80)`: I, D, V and the nonphysical B bit are preserved;
  N follows A, Z clears, and C sets.
- The final register-1 value is the second `$015` value OR `$40`; without interference, register 4
  has selected plane 1. Scroll registers, bank selection, and UART transmit state are preserved.
  No AY writes, UART clocks, or CPU VRAM reads were observed.

Without interrupts the call takes exactly 247,326 master clocks in the emulator, independent of
the tested control and status values. At the emulator's instruction-start diagnostic granularity,
its LCD-write timeline from service entry is:

```text
initial register 1: 16
plane p, row r: base = 56 + 123636*p + 618*r
    read $01E:  base - 6
    register 4: base
    register 5: base + 8
    register 7, byte j: base + 24 + 18*j       (j = 0..31)
final register 1: 247306
return: 247326
```

`p` is 0 or 1 and `r` is 0 through 199. The `$015` reads occur at clocks 10 and 247,300;
the `$01E` writes occur at clocks 28 and 123,664.
These event timestamps are instruction-boundary observations, not measured physical bus-cycle
edges. The service does not mask interrupts; interrupt handlers can extend the call or interfere
with `$015`, scratch state and LCD writes. Controlled mutations in both directions across bit 6
confirmed that the initial write and clear use the first `$015` value, while the final write and
returned A use the second. A separate mutation of `$01E` during the second plane affected
subsequent row-select writes; the service does not restore the modified value after that plane begins.

#### `$F00C` validation and limits

- Four standard 1,000-frame campaigns covered all 62 cartridges under both BIOSes. Across 61
  titles, all 1,596 calls (798 per BIOS) matched the masked port sequence, scratch effects,
  return state, checked peripherals, and total time. All original-interrupt-state replays matched
  the port and return-state checks; 1,572 spanned IRQ or NMI. No authentic entry had D set.
  Two already completed no-input jobs were included without rerunning them.
- An additional no-input pass checked every modeled LCD event time and final VRAM byte for 258
  calls, 129 per BIOS, across 61 titles. Synthetic cases in Baseball covered all 256 `$015`
  values and all 256 entry-status bytes at both possible A signs, with IRQ delivery suppressed
  during those synthetic runs. Both BIOSes passed 768 cases each; register values, stack positions,
  VRAM fills, and scroll positions were varied as well.
- Paired first-call snapshots across those 61 titles found four with differing whole-RAM hashes:
  Famous 7, Galaxy Invaders, One Million Whys, and QuizFighter. Each pair differed by one stack
  byte already present at entry; those bytes stayed unchanged and no new RAM differences arose.
  This localizes the earlier four paired hash discrepancies without publishing stack contents.
- Controlled mid-call `$015` and `$01E` mutations confirmed the two separate control reads and
  the per-row scratch dependency under both BIOSes. These are emulator observations, not physical
  measurements; arbitrary interfering handlers and exact physical bus-cycle timing remain untested.

### Plane-1 rectangle fill: `$F02D`

The combined 1,000-frame completed-call corpus contains 209,088 balanced `$F02D` calls split evenly
between BIOS revisions. Of those, 207,504 do not span an IRQ or NMI. Every non-interrupted call fits
the same register, write-count, and timing contract; the remaining 1,584 are excluded from direct
timing classification because their summaries include interrupt callback work.

Controlled authentic and synthetic-caller probes resolve these inputs:

| Input | Meaning |
| --- | --- |
| A | Byte value written to every destination. |
| X | Starting horizontal pixel coordinate; the starting VRAM byte column is `X >> 3`. |
| Y | Starting VRAM row. |
| RAM `$015` | Cached raw LCD-control value. The service retains its blank/window/plane-swap/stop bits and forces row increment. |
| RAM `$01C` | Horizontal pixel extent. The byte-column count is `$01C >> 3`. |
| RAM `$01D` | Vertical row count. |

The routine is column-major. It writes the cached LCD control once, forcing row increment. For each
byte column it programs plane 1, that column, and starting row Y, then writes A for `$01D` successive
rows. It advances its raw low-address byte to the next column and repeats. Ordinary callers use
nonzero dimensions, but both loops are 8-bit decrement loops: a derived column count of zero or row
count of zero executes 256 iterations. This also preserves raw register overflow behavior for invalid
or unusually large dimensions rather than clipping to the 160×150 viewport.

For `columns = $01C >> 3` and `rows = $01D`, interpreted with zero as 256 for their respective loops:

| Observable | Contract |
| --- | --- |
| VRAM writes | `columns * rows`, normally all to plane 1. |
| LCD writes | `1 + columns * (2 + rows)`: one control write, two address writes per column, then the data writes. |
| Master clocks | `120 + 58 * columns + 18 * columns * rows`. |
| Registers | A and S preserved; X and Y return zero. |
| Status | C and N clear, Z set; I, D, and V preserved. |
| Scratch | `$018` is the raw plane/column byte and finishes one column past the last start; `$019` caches Y, `$01A` caches A, and `$0A8` receives the plane-1 selector. |
| Other hardware | Scroll, AY, mapper, and UART state are preserved. |

In the current replacement, the synthetic 256×1 and 1×256 plane-1 shapes take 19,576 and 4,786
clocks respectively; the corresponding plane-0 values are 19,582 and 4,792. Earlier SWK builds
were two master clocks short on plane 1.

The most common observed shape is 1×1 byte (205,796 clean calls), but the corpus includes widths up
to 21 byte columns and heights up to 200 rows. Mighty Boxer's first authentic call demonstrates a
20×48-byte fill. Both BIOS revisions produce identical controlled timing, VRAM coverage, output,
registers, scratch, and LCD state.

The diagnostic ROM coverage reports one cartridge read per call. Its address is the stacked return
address and it occurs during the BIOS `RTS`; this is the NMOS RTS dummy bus read already modeled by
the CPU, not a semantic cartridge parameter. `$F02D` therefore has no observed cartridge-data input.

`tools/gamate-bios-f02d-summary.py` validates this contract against one or more local completed-call
reports. It derives dimensions independently from LCD/VRAM write counts, checks the timing equation,
register/status behavior, and unrelated hardware effects, and emits no memory or firmware contents.
It reports zero mismatches across all 207,504 currently available non-interrupted calls.

#### Catalog audit of `$F02D` outputs

Both local Bit and UMC BIOSes ran all 62 cartridge images for 2,000 post-entry frames each, with the
controller-cycle input schedule repeated during frames 1,001–2,000. All 124 corrected baseline runs
completed without unsupported opcodes and registered pressed controller reads. The trace observed
155,082 completed calls across 66 BIOS/cartridge pairs, with none open at frame 2,000. The earlier
pass without access-diagnostics hooks is discarded.

The tracer records the first caller read or overwrite after return. It recorded first reads of X in
627 calls and Y in 2,905 calls. Pairwise X/Y perturbation changed six full-window caller-pair replays:
Baseball, Fortress of Fierceness, and Kiki Inland under both BIOSes. Individual perturbations show
that X changes all six; Y changes only Fortress of Fierceness under both BIOSes. X=Y=0 remain primary
outputs because each is required by at least one exercised caller.

The `$0A8` plane selector was read before rewrite once per BIOS, in Fantasy Travel. Inverting `$0A8`
alone changed that replay under both BIOSes; inverting `$018-$01A` alone did not. Keep `$0A8`
primary. `$018-$01A` had no first read before rewrite and are secondary. Inverting the final LCD
address, plane and increment together changed 14 of 66 caller-pair replays; retain those LCD outputs
as primary.

Inverting A together with C/Z/N/V after each return matched all 66 caller-pair baselines. These
returned values are secondary for the exercised paths. D/I preservation and stack balance remain
primary service requirements. The rectangle's VRAM writes are the central primary effect; the trace
recorded 3,022,868 writes, with 341,214 first CPU reads and 1,097,007 first LCD scan reads before the
corresponding bytes were overwritten.

The paired replays covered 2,000 frames and compared executed PCs, frame clocks, video, VRAM, non-stack
RAM, AY registers and audio. No link traffic was supplied. This output classification describes the
catalog and input schedule above; it does not claim every caller shape or callback boundary.

### Remaining analysis

### Extend reachable paths

Apply repeatable Start, A, B, and directional schedules, including Tornado's known long Start press,
and compare coverage with the unattended baseline. Retain a targeted trace only when it reaches a new
slot, signature, return form, or hardware effect. Separately inject controlled UART input into World
Cup Soccer to exercise the NMI wrapper and `$6023` callback.

The deterministic controller campaign is now implemented by
`tools/gamate-bios-input-campaign.sh`. It runs four 1,000-frame schedules:

1. no input;
2. three long Start presses, including durations suitable for sparse polling;
3. Select/Start menu transitions followed by separate A and B actions;
4. every individual control plus legal direction-and-button combinations.

`tools/gamate-bios-call-coverage.py` compares each candidate with the accumulated coverage union. It
separates boundary events, direct service slots, cartridge/bank call sites, detailed call-site
signatures, and normalized ABI signatures. Frame numbers, elapsed time, and exact counter totals are
excluded from signature identity so that timing drift alone does not count as new coverage. Reports
for schedules that add neither a call site nor an ABI signature are discarded by the campaign tool.

The initial controller-cycle run passed all 116 cartridge/BIOS cases and added 979 service call sites,
5,817 detailed call-site signatures, and 4,027 normalized ABI signatures relative to unattended
execution. All 58 titles added boundary coverage and 57 added completed-call signatures. Repeated
long Start added another 250 call sites, 5,748 detailed signatures, and 3,042 normalized signatures
relative to the unattended/controller-cycle union. The menu/action schedule then added 37 call sites,
4,303 detailed signatures, and 2,350 normalized signatures relative to that expanded union.

No controller schedule exposed a nineteenth service slot, an NMI callback, or a callback target other
than periodic IRQ `$6026`. This supports—but cannot prove—that controller-driven software uses the
same 18-slot BIOS ABI. The large incremental signature counts show that unattended execution was not
sufficient for calling-convention analysis and that schedule timing materially changes reached code.

Basketball initially exceeded the tracer's 1,024-entry boundary-event aggregate after input reached
gameplay. The run had no pairing error; it produced 1,070 distinct boundary rows, largely because IRQ
returns reached many new cartridge locations. The diagnostic capacity is now 16,384 entries, and the
affected case and complete controller-cycle matrix pass without overflow.

### Probe narrow hypotheses

Use purpose-written cartridges and controlled entry-state perturbations only after call clusters
suggest a narrow contract. Vary one register or state field at a time and test named outcomes rather
than copying authentic working memory. This stage should establish which boot fields and helper
effects are functionally required by a clean-room resident replacement.

The first implementation of this stage is `gamatebiosprobe`, described in the `$F000` contract above.
Its option syntax permits controlled CPU-register, RAM, VRAM-fill, LCD, scroll, AY-selection, and
mapper-state perturbations. Its diagnostic output reports VRAM write coverage as logical plane/address
runs rather than interleaved storage offsets and BIOS-initiated cartridge reads as physical ROM-offset
runs. `occurrence=N` selects authentic caller context before applying perturbations. Public
documentation should retain only behavioral summaries needed to specify an ABI; local full-state
hashes are comparison aids rather than distributable firmware data.

### Rejected Witty Apee large-redraw cursor rewrite

To address Witty Apee's third `$F027` call, an experimental rewrite kept the redraw selector traversal
column-major but used a running row cursor and precomputed each column address. It reduced the
selector-row interval from 84 to 60 master clocks and moved the first redraw-data write from clock
1,328 to 1,194. However, the first selector high-address write moved later, from clock 260 to 286
(UMC: 226), and the masked same-entry replay still produced a captured-frame mismatch. A compensating
delay preserved the total call duration, but `gamatebiosprototypetest` failed the large-redraw
IRQ-phase check: the accepted IRQ was at clock 844 instead of the expected 842.

The candidate was compared against the established `$F00F`-corrected build using the same full
controller-cycle corpus sweep: 62 cartridges, 1,000 post-entry frames each, both UMC and SWK BIOS
variants (62,000 post-entry frames per build). Aggregate raw LCD-equal frames fell by 5 (5 titles
gained, 6 lost); raw VRAM-equal frames rose by 6 (9 gained, 3 lost). With `$F000`-controlled frames
included, LCD equality fell by 6 and VRAM equality rose by 8. Maximum pixel difference rose by 16 in
Devil Castle and 11 in Witty Apee; it fell by 3 in Galaxy Invaders and 1 in Incantational Couple.
Maximum VRAM-byte difference improved by 15 in aggregate and did not worsen for any title, but
Legend of Dragon Knight lost 5 matching bytes. Witty's earliest LCD and VRAM divergences remained
frames 11 and 23. Its raw LCD-equal count stayed 789, VRAM-equal count rose 822 to 825,
`$F000`-controlled LCD count fell 937 to 936, controlled VRAM count rose 971 to 974, and maximum
pixel difference worsened 123 to 134.

Although VRAM agreement improved across more titles, the aggregate LCD loss, title-specific pixel
regressions, unchanged Witty divergence boundary, and focused IRQ failure make this candidate an
unfavorable tradeoff. It was reverted. The results support investigating selector setup and event
phase as separate constraints before trying another traversal rewrite. The experiment changes no
accepted BIOS behavior and is not part of the replacement implementation.

### Insect War's late initial match and input-triggered frame split

In a 520-frame UMC/SWK controller-cycle replay, Insect War first reaches equal VRAM at frame 88 and
equal LCD pixels at frame 89. Its remaining startup pixel differences shrink from 39 at frame 84 to
10 at frames 87-88, then zero at frame 89. The first `$F00C` call enters at frame 89 and writes LCD
data through frame 92. The authentic entry framebuffer retains 1,225 nonblank boot pixels where the
SWK entry framebuffer is blank, so this late first match is consistent with progressive replacement
of startup imagery rather than a new game-state convergence at frame 89.

The controller-cycle run next differs in VRAM at frame 502 (one byte) and in LCD pixels at frame 504
(eight pixels). The schedule begins a Right+A press at frame 500. A separate 520-frame no-input run
has equal LCD pixels at every frame from 89 through 520, so the later split requires the scripted
input in this tested window. Both BIOSes make the same `$F006` calls around frames 500-507, with
equal call entry/return clocks and durations. Those completed calls report no direct LCD writes.

A targeted observational LCD-write trace resolves the first transient VRAM difference: the UMC BIOS
writes the same `$FF` value to logical VRAM byte 220 at master clock 66,776,380; SWK writes it at
66,776,412, 32 clocks later. The frame-502 boundary is at 66,776,402, between these events. The
same 32-clock offset recurs for the `$E7` write to byte 3,844 around frame 503. These writes execute
at BIOS PCs `$F464` (UMC) and `$F65C` (SWK). The byte differences clear by frame 504; progressive
LCD rendering then exposes eight differing pixels at that boundary before the pixels match again at
frame 505.

A follow-up instruction-boundary trace localized the phase error. The preceding IRQ is accepted at
clock 66,746,634 in both runs, and both enter the cartridge's `$6026` callback at 66,746,742.
`$F006` completes on the same clock schedule. Both then enter `$F01E` from cartridge PC `$A047` at
66,768,612. Relative to that common service entry, UMC/SWK write LCD control at clocks 40/16,
the first low address at 254/286, the first high address at 280/312, and the first data byte at
308/340. The first twelve data writes have equal values and 32-clock spacing within each BIOS,
with SWK consistently 32 clocks later; the offset is already present at the first data write.
This localizes the phase mismatch to setup inside `$F01E`. The trace alone left open whether
differences in caller state contributed to the offset.

The follow-up compared synthetic one-row and multi-row streams with the Insect War call under
matched entry state. It used the full corpus to weigh any frame gains against regressions.

#### `$F01E` address and data write timing

Moving 22 master clocks of work from the start of each stream row to its end and 10 clocks of
work past each opaque tile's data writes closes the 32-clock gap. The opaque path clears `$01B`
with X after the eight writes, when the row loop has left X at zero. The changed load and store
timings balance each other. The service keeps its complete duration and uses the same firmware
footprint. A smaller trial moved 26 clocks. It delayed Insect War's first LCD split to frame 705,
but lost 18 LCD matches and increased the worst difference from 8 to 42 pixels in the 1,000-frame
controller run.

In a replay of the frame-502 Insect War call from the same UMC entry state, all 7,680 address and
data writes now match UMC in value and time with IRQs either enabled or masked. Both BIOSes
complete in 454,864 clocks with IRQs enabled and 450,548 clocks with IRQs masked. The LCD control
write remains 24 clocks early, and all eight captured frames match in both replays. In Time
Warrior, all 18 controller-cycle call replays match the complete duration and captured frames.
Address and data timestamps match throughout the masked replays. A few live address or data
writes still differ in time.

The synthetic prototype now checks all 20 address and data timestamps for one opaque tile per
plane, using UMC observations from a purpose-written stream. It fails on the previous SWK image.
The 838 boundary, 1,280 entry-status and 1,024 flag cases retain exact masked durations and pass
their output checks. Across one-row and two-row streams at 425 IRQ deadlines each, acceptance
clock matches increased from 216 to 485, and complete data-write timestamp matches from zero to
584. The checked return registers matched UMC in all 850 live cases before and after the change.
Moving the scratch clear changes when an interrupting callback can observe it.

In the 1,000-frame controller-cycle boot diagnostics, previous and candidate SWK end at the same
PC, RAM and VRAM hashes, with equal IRQ, AY and LCD activity counts in both Insect War and Time
Warrior. Time Warrior's samples shift in some frames. Using 48 kHz sample counts and stereo
sample hashes per video frame, its UMC matches fell from 680 to 676. This check covers one title
and one input schedule for audio, and all five project CTest targets passed.

The full 62-cartridge baseline and candidate comparisons used 1,000 controller-cycle frames
per title. Raw LCD matches rose from 55,069 to 55,119, with 15 titles gaining and one losing.
Raw VRAM matches rose from 55,136 to 55,186, with 18 gaining and one losing. The
`$F000`-controlled counts also gained 50 frames each. The largest LCD gains were Hot Hero
(13) and Volcano Panic (10). QuizFighter lost two LCD matches and its first split moved from
frame 563 to 560. Legend of Dragon Knight lost two VRAM matches. No title's maximum pixel or
VRAM-byte difference increased. Insect War stays matched after its initial sync through
frame 1,000, gaining three LCD and two VRAM matches. The candidate is retained based on the
frame and service timing gains across that corpus.

### Devil Castle's LCD and VRAM split frames

The 1,000-frame controller-cycle comparison after the `$F01E` phase correction has 930 LCD
matches and 956 VRAM matches. The correction gained two of each and moved the first VRAM split
after sync from frame 8 to 10. The first LCD split stays at frame 7.

Replays from the same UMC call entry state reproduce four boundaries in the continuous run.
The compared calls have equal return durations, ordered LCD values and final VRAM.

| Frame | UMC-entry replay with IRQs enabled | Replay with IRQs masked |
| --- | --- | --- |
| 7 | First `$F018` call starts in frame 5 and produces the same eight differing pixels as the continuous run. SWK's first data write is at clock 540 versus UMC's 476 | 16 differing pixels. The first data write times retain the same 64-clock gap |
| 10 | First `$F021` call reproduces the one-byte VRAM difference. It clears by frame 11 | Equal VRAM at the boundary |
| 418 | Eighth `$F027` call reproduces the 22-pixel difference | 20 differing pixels |
| 892 | A `$F027` call starting in frame 891 reproduces the eight-byte VRAM difference. It clears by frame 893 | Equal VRAM at the boundary |

In the frame-418 `$F027` call, the first two selector high-address writes are at 226/276 clocks
for UMC and 260/344 for SWK, the same 50 versus 84 clock row cadence observed in Witty Apee.
Across 64 live `$F027` replays, 36 differ in at least one captured LCD frame, with equal final
VRAM in all 64. In the first `$F018` call, control is 24 clocks early on SWK and the first address
and data writes are 64 clocks late. The first `$F01B` call matches every LCD timestamp, and the
first `$F01E` call matches the three sampled LCD and VRAM boundaries. The `$F021` and frame-892
results depend on the IRQ condition in these replays. They do not isolate the specific IRQ
acceptance or handler timing involved.

#### `$F018` row and tile write timing

The first Devil Castle and Brick Blaster pair streams have the same 64-clock SWK lag at the
first address and data writes. In a purpose-written four-row stream, each additional row widens
the lag by four clocks on plane 0 and narrows it by four clocks on plane 1. Moving two CPU
cycles per row from plane 0 to plane 1 corrects that drift. The candidate also moves timing work
from the row and tile setup to the ends of rows, tiles, and the first pass. It computes the plane
column from X with fewer shifts and moves the corresponding cycle cost after the row output.
Saving the caller state before setting LCD control brings that write from 24 clocks early to
two clocks early. The firmware footprint and tested complete call durations stay the same.

For the first Devil Castle call, the largest absolute masked LCD timestamp error falls from
104 to eight master clocks. For the first Brick Blaster call it falls from 132 to eight. The
first plane's data starts four clocks late and the second plane's data aligns for the sampled
synthetic streams. The address writes still lag by eight and four clocks respectively. The
first Devil Castle call's captured LCD frames and accumulation now match UMC in both live
and masked replays. Brick Blaster retains its five exact live IRQ acceptance clocks and
152,264-clock call duration. Devil Castle's six live IRQ acceptance clocks differ by two to
four clocks. Previously one matched exactly and one was ten clocks late. Across six synthetic
shapes and 5,250 IRQ deadlines, exact IRQ acceptance matches fell from 1,957 to 1,705. The
candidate matches all complete durations in that grid.

The prototype adds a synthetic test for the control and data write times. All 1,373 boundary,
1,280 live-status and 131,072 decimal/flag cases pass the existing checks. Opaque result and
count bookkeeping occur later, so arbitrary live mutations and aliases remain open. In the
1,000-frame controller-cycle audio checks, UMC frame matches rise from 670 to 698 in Devil Castle
and from 670 to 672 in Brick Blaster. The before and after frame-1,000 video hashes, RAM and
VRAM hashes, and IRQ, AY, LCD, and VRAM activity counts agree in both titles. Brick Blaster's
ending PC changes from `$74BE` to `$74BA` and its ending audio hash also changes.

Four candidates advanced to the full comparison with the same baseline. Each ran 1,000
controller-cycle frames per title across all 62 cartridges. The simpler six-clock trial
advanced opaque writes. The next trial also balanced row costs between planes. The 44-clock trial
moved other setup work past the writes and removed the frame-7 split, but missed a prototype
IRQ acceptance check. The retained version also reschedules first-pass entry and column work.

| Candidate | Raw LCD match gain | Raw VRAM match gain | Devil Castle LCD/VRAM matches | First Devil Castle LCD split |
| --- | ---: | ---: | --- | ---: |
| Opaque setup moved by six clocks | +14 | +9 | 928 / 957 | 7 |
| Six-clock move with row costs balanced | +16 | +12 | 931 / 958 | 7 |
| Row and tile setup moved by 44 clocks | +21 | +11 | 932 / 957 | 396 |
| Retained version | +28 | +22 | 932 / 960 | 396 |

In the retained comparison, 14 titles gain LCD matches and two lose one each (Nightmare of
Santa Claus and Tennis). Thirteen titles gain VRAM matches and two lose two each (Mighty Tank
and Nightmare of Santa Claus). The `$F000`-controlled totals gain the same number of frames.
Maximum pixel error decreases in eight titles and increases in none. Maximum VRAM error
increases by one byte in Kung-Fu Fighter and decreases in five titles. Mighty Tank's first
VRAM split moves from frame 44 to 31. The frame results and focused replay gains support keeping
the candidate despite the lower synthetic IRQ match count. All five project CTest targets pass.

### Mighty Tank frame and VRAM timing

Ran Mighty Tank for 1,000 post-entry frames under UMC and SWK using the standard controller-cycle
schedule. SWK uses the firmware recorded in the current 62-cartridge comparison. The call reports,
LCD write traces, and same-entry replays use read-only local inputs. The raw run matches 986 LCD
and 977 VRAM frames. The `$F000` control raises those counts to 990 and 982.

- **Frame 31 VRAM.** The third `$F027` call takes 115,654 master clocks with three IRQs and 720
  VRAM data writes in both runs. For the one differing byte, plane 0 at logical address `$1036`,
  SWK writes at clock 32,440,490 and UMC at 32,440,522. The frame ends between those writes at
  32,440,500. The write has the same call-relative time in both runs. The 32-clock lead at call
  entry first appears at the return from the wait at `$F009` in frame 12. The interrupt trace below
  shows how the wait inherits the drift from the opening graphics calls.
- **Frame 260 LCD.** The 19th `$F027` call starts 64 clocks early in SWK and has the same 115,654
  clocks, three IRQs, and 720 data writes as UMC. Nine pixels differ at rows 126 and 129 while
  frame-boundary VRAM agrees. Two plane-1 writes in SWK's large background redraw cross the final
  LCD pass for their row. A replay from the same UMC service entry still produces a captured-frame
  mismatch with IRQs enabled and with them masked. Final VRAM and all 1,413 ordered LCD register
  writes agree in those replays. That isolates a write-phase difference within the service in
  addition to the early entry in the continuous run.
- **Frames 343–349.** All 123 differing pixels on frames 343–346 lie inside the `$F000` mark.
  The frame-347 VRAM peak includes 64 differing bytes even with both timing paths substituted.
  The subsequent `$F00C` clear from the same UMC entry state matches all 13,602 LCD timestamps,
  the captured frames and the 253,140-clock live return. The clear itself is a low priority.

| LCD row | Logical plane-1 address | SWK write clock | Final LCD pass | UMC write clock |
| ---: | --- | ---: | ---: | ---: |
| 126 | `$0FD2` | 49,123,312 | 49,123,422 | 49,123,440 |
| 129 | `$1033` | 49,124,854 | 49,124,880 | 49,125,146 |

For a causal control, booted SWK normally, substituted the UMC BIOS in memory at each selected
service entry, and restored SWK on return. This includes any resident IRQ wrapper executed during
the substituted call. The comparison keeps each BIOS's own startup and `$F000` artwork.

| UMC services used in the SWK run | LCD matches | VRAM matches | First LCD / VRAM split after initial match |
| --- | ---: | ---: | ---: |
| None | 986 | 977 | 260 / 31 |
| `$F018` | 985 | 978 | 260 / 44 |
| `$F027` | 991 | 981 | 260 / 31 |
| `$F018` and `$F027` | 995 | 989 | 343 / 343 |

Substituting `$F00F`, the `$F003`/`$F009` waits, or `$F00C` produced the same match counts as
unmodified SWK. At frame 260, `$F027` alone reduces the pixel difference from nine to five. The
combined control clears both early splits and reaches the intentional mark difference before the
next split. These counts measure the diagnostic substitutions. A replacement firmware change
needs its own validation across callers and the corpus.

#### Mighty Tank frame 31 IRQ trace

Traced the first 32 post-entry frames with the same BIOS images and input schedule. IRQ numbers
below count from `$6020`. The trace records acceptance at the emulator's instruction boundary.
Each acceptance resets the period timer, so delays between a timer deadline and acceptance
carry forward to the next deadline. Both BIOSes enter the opening `$F018` at master clock
30,505,422 and return at 30,700,014. All six IRQ handlers during the stream take 308 clocks each.
At return, the timer age is 2,068 clocks in UMC and 2,094 in SWK.

| Post-entry IRQ | Service | Deadline to acceptance, UMC / SWK (clocks) | SWK acceptance relative to UMC (clocks) |
| ---: | --- | ---: | ---: |
| 8 | `$F00F` | 2 / 0 | −2 |
| 9 | `$F018` | 2 / 2 | −2 |
| 10 | `$F018` | 4 / 2 | −4 |
| 11 | `$F018` | 8 / 0 | −12 |
| 12 | `$F018` | 6 / 0 | −18 |
| 13 | `$F018` | 2 / 0 | −20 |
| 14 | `$F018` | 6 / 0 | −26 |
| 15 | `$F01B` | 0 / 2 | −24 |
| 16 | First `$F027` | 4 / 2 | −26 |
| 17 | First `$F027` | 8 / 0 | −34 |
| 18 | First `$F009` | 0 / 2 | −32 |
| 19–24 | First `$F009` | 4 / 4 | −32 |

Replacing only the frame-5 `$F00F` call with UMC aligns IRQ 8 and the timer age at `$F018` entry.
With that common deadline, SWK still accepts IRQ 9 at 30,534,078 after a `NOP` in the opaque column
writer. UMC accepts it two clocks later. Subsequent `$F018` boundaries match the unmodified SWK
trace, including acceptance points in the tile pointer setup and column writer. This locates the
main drift in `$F018`'s instruction scheduling. Its equal wall-clock return and LCD write order
hide the difference in timer age.

The first `$F009` starts at the same clock in both runs. The 34-clock timer lead at entry becomes
a 32-clock acceptance lead on its first IRQ. The remaining six IRQs preserve the lead. Both
wrappers take 308 clocks on the final IRQ and both waits return 46 clocks after `RTI` resumes
the poll loop, so their absolute return clocks differ by 32. The frame-30 `$F027` then enters 32 clocks
early, with the same timer age of 822 clocks in both runs.

Two controls cleared the entire frame-31 VRAM difference. Substituting UMC only for the opening
`$F018`, or setting only the SWK timer age to 2,068 on that call's return, both move the later
`$F027` entry 16 clocks toward UMC. The write to plane 0 `$1036` moves to 32,440,506, six clocks
after the frame boundary. The timer adjustment was an in-memory diagnostic. A firmware remedy
should change IRQ acceptance within `$F018` while preserving its total duration and LCD write
phase, then check the frame-31 boundary and other callers.

#### F018 column-tail IRQ correction

The replacement's opaque column writer now executes its comparison before the padding `NOP`
between the seventh and eighth data writes. The two instructions retain their combined cost,
source-fetch phase, and LCD-write phase. The change follows black-box UMC deadline measurements
with purpose-written streams and the Mighty Tank timer trace above.

For Mighty Tank's opening `$F018`, the timer age at return is 2,078 clocks, versus 2,094 before
the correction and 2,068 in UMC. The following `$F01B` accepts its IRQ at the same clock as UMC.
The frame-30 `$F027` enters at 32,337,328, versus 32,337,312 before and 32,337,344 in UMC.
The disputed write moves from 32,440,490 to 32,440,506, after the frame boundary at 32,440,500.
The frame-31 VRAM difference is cleared. General IRQ phase remains partial.

A synthetic grid uses selectors 1 and 32, plane-0 source low bytes `$00` and `$F9`, plane-1 base
`$6A00`, one opaque column, and disabled callbacks. It covers 501 deadlines from 300 through 1,300
master clocks at two-clock intervals in each shape. Exact UMC acceptance matches rise from 807
to 819 of 2,004, gaining 12 and losing zero. Six deadline cases are retained in the prototype
regression for the two selectors with aligned sources. UMC and revised SWK pass those checks.
The previous SWK fails the acceptance assertion. Existing 1,373 boundary, 1,280 live-status,
and 131,072 flag cases pass, as do all five CTest targets.

The controller-cycle campaign also replays all `$F018` calls from Mighty Tank, Brick Blaster,
and Devil Castle using UMC entry states. All 16 masked/live replays match ordered LCD values,
complete duration, final VRAM, and captured frames before and after the correction. Broader
live timing remains partial. Before/after SWK boot diagnostics for the same three titles cover
1,000 frames each. Brick Blaster and Devil Castle have identical sampled output and activity
reports. Mighty Tank retains its sampled video hashes, final RAM and VRAM hashes, and all
reported activity counts. Its frame-60 audio hash and final polling-loop PC change, while its
frame-1,000 audio hash agrees. Continuous sample-aligned audio has not been compared here.

The complete paired UMC/SWK sweep covers 62 cartridges, including 16–512 KiB images and the
4-in-1 mapper, for 1,000 controller-cycle frames each. All complete. Mighty Tank gains three
VRAM matches (977 to 980 raw, 982 to 985 with `$F000` controlled), and its first later VRAM
split moves from frame 31 to 44. Its maximum VRAM difference falls from 66 to 65 bytes. Its
986 raw LCD matches and frame-260 first later LCD split are unchanged. Every other title's
comparison row is unchanged. Aggregate raw LCD/VRAM matches are 55,284/55,264, and controlled
matches are 59,343/59,367. No title loses matching frames in either measure. The firmware SHA-256
is `4faf9391f580e058ae53998a97f743b9ba879d36ddb48a2ca2671873ace4569a`.

#### Follow-up on Mighty Tank's pair stream

A fresh trace of the current firmware reproduces the opening `$F018` call entering
at clock 30,505,422 and returning at 30,700,014 under both BIOSes. UMC's IRQ age
at return is 2,068 master clocks and SWK's is 2,078. The call accepts six IRQs.
The prior `$F00F` already leaves SWK two clocks ahead at entry.

A diagnostic adjustment subtracting ten clocks from SWK's IRQ age at the `$F018`
return matches UMC's timer. In the 1,000-frame controller-cycle run, it leaves
Mighty Tank's 994 controlled LCD matches, 995 controlled VRAM matches, first later
differences at frames 333 and 231, and continuous audio result unchanged. Audio
first differs at sample 35,461 in frame 46, with 519,135 of 788,716 stereo samples
matching. This tests one return boundary, not the effect of correcting the sequence
of IRQs within the call.

Three distinct temporary schedules reordered existing NOP and comparison instructions
in the opaque column writer. One moved the first IRQ in the call two clocks closer to
UMC, but subsequent acceptance clocks and the ten-clock return-age difference stayed
the same. Mighty Tank's comparison row did not change. Screened over 1,000 frames,
Brick Blaster, Devil Castle, and Magic Jigsaw also retained the same reported rows.
These schedules do not resolve the measured discrepancy and were not retained.
Further work should distinguish the earlier `$F00F` phase from the acceptance
boundaries in the tile-pointer and column-writer paths. UMC was used as a black-box
reference and all traces were temporary.

#### Mighty Tank's preceding fixed clear

In the current firmware, the IRQ inside Mighty Tank's frame-5 `$F00F` is accepted at
30,501,308, two master clocks before UMC. The following `$F018` calls start at the
same clock, with SWK's IRQ age two clocks ahead. A temporary `$F00F` schedule delays
the clear writes by two clocks and rebalances the tail to retain the same total call
duration. It moves that IRQ to UMC's acceptance clock and aligns the timer at `$F018`
entry. The `$F018` return still has SWK's timer ten clocks ahead, and Mighty Tank's
complete 1,000-frame comparison row is unchanged. Magic Jigsaw and Box Forum also
have unchanged rows in the same screening window.

The temporary schedule uses the fixed-clear scratch value as a zero source. It shifts
all clear writes and relies on that scratch remaining zero through the call, including
callback activity. A synthetic grid of 80 disabled-callback deadlines spanning the
fixed clear matches UMC's first IRQ acceptance in 27 cases, versus 28 for the retained
firmware. All call durations match. The grid did not match the complete timed LCD
signature for either schedule. These results do not establish a generally more accurate
clear path, so the schedule remains temporary. The entry correction isolates the
remaining ten-clock `$F018` return-age discrepancy for further investigation. UMC was
observed as a black box. The synthetic and game traces remain temporary.

A subsequent temporary fixed-clear schedule avoids reading scratch RAM to obtain the
final zero. It delays the setup by one CPU cycle and repays that cycle after the clear,
using the known zero X register. This adds a final write of zero to `$1A`, a difference
in the bus sequence that needs separate justification. Mighty Tank's frame-5 IRQ
aligns with UMC, and the reported 1,000-frame rows for Mighty Tank, Magic Jigsaw,
Box Forum, Brick Blaster, and Devil Castle are unchanged. The prototype test passes.
On the same 80-deadline grid, exact IRQ acceptance matches fall from 28 to 27. The
candidate gains 26 individual deadlines and loses 27, so its change affects more than
one caller phase. UMC's first clear data write is at call-relative clock 200, current
SWK's at 116, and the temporary schedule's at 118. The next writes are spaced 18 clocks
apart in all three cases. These first-write measurements use a synthetic call with IRQs
masked. The proposed adjustment moves the first write toward UMC but leaves an 82-clock
residual and introduces an extra scratch write. It was not retained; a schedule matching
the observed port timing and the live IRQ boundary across callers remains open.

A further temporary `$F00F` schedule moves two existing delay calls ahead of the
clear and removes the same number of cycles from the tail. In a masked synthetic call,
the first data write now matches UMC at clock 200 and all 25 data writes in that first
column match. The first two address-port writes are six and four clocks late. The next
column's first data write is 14 clocks early, and that offset grows by 14 clocks per
column, reaching 420 clocks early in the final column. All 837 tested address/data
writes have matching ordered registers and values, and both calls take 15,930 clocks.

The 80-deadline synthetic grid matches UMC's first IRQ acceptance at 19 deadlines,
compared with 28 for retained SWK. It gains 12 and loses 21. In 1,000-frame comparisons
of Mighty Tank, Magic Jigsaw, Box Forum, Brick Blaster, Devil Castle, and Galaxy
Invaders, only Mighty Tank's reported row changes: one fewer controlled VRAM match
and ten fewer audio-buffer matches, with the first differences unchanged. The trial
moves code in other services to make room for delay calls, so it is not isolated to
`$F00F`. The prototype firmware test passes. This schedule remains temporary. The
next target is the 14-clock deficit at each column transition, together with the
address-port offsets and the time available after the final write.

A further temporary experiment adds seven CPU cycles to each clear-column transition
and moves fixed delay ahead of the clear while preserving the 15,930-clock call duration.
In a masked synthetic call, all 775 data writes now occur at a constant 38-clock lead
relative to UMC. The address-high and address-low writes lead by 32 and 34 clocks,
respectively. The previous first-write-only trial's lead grew to 420 clocks by the
last data write. Both runs have the same ordered 837 address/data writes and values.
These offsets describe one synthetic shape with IRQs masked.

This experiment needed temporary changes to glyph-run code to fit the binary layout,
and the glyph duration regression fails. It is not retained and has not been screened
against games. The result isolates the missing 14-clock column-transition cost; fitting
that cadence while preserving glyph timing, callback-visible state, complete duration,
and the remaining fixed offset is still required.

#### Fitted fixed-clear column schedule

The retained fixed-clear schedule moves fixed work before output and adds seven CPU
cycles at each column transition, paying for both from the final delay. Removing a
redundant X initialization makes room for the transition work. The first glyph-run
code moves within its reserved area, and calibrated later entry addresses stay fixed.
The replacement and comparator were rebuilt, and the firmware image used for the
complete 62-cartridge sweep is byte-identical to the retained source build.

In a synthetic UMC/SWK comparison with IRQs masked, all 837 address/data writes have
the same order and values. The 775 data writes now occur consistently 40 clocks
before UMC. Previously their lead grew by 14 clocks at each column transition. The
31 address-high writes lead by 34 clocks and the 31 address-low writes by 36 clocks.
Both calls take 15,930 clocks. The prototype test checks the timing of every address
and data event over 16 input/control combinations. Callback-visible stack timing and
the remaining fixed offset need further investigation. On an 80-deadline synthetic
grid with callbacks disabled, IRQ acceptance matches UMC at 19 deadlines versus 28
before the change. Eight deadlines improve and 17 regress.

The complete 1,000-frame controller-cycle sweep records 61,293 controlled LCD matches
and 61,433 controlled VRAM matches, gains of six and seven. Raw LCD/VRAM matches are
55,424/55,349. Tornado gains six matches in both controlled video measures. Volcano
Panic's first later VRAM difference moves from frame 229 to 320. Mighty Tank loses one
controlled VRAM match. Audio buffers matching UMC fall by 120 to 41,490. Robin Hood's
first differing buffer moves from frame 871 to 397, while its first differing continuous
stereo sample and all 723,790 matching samples are unchanged. GP Race loses 16,500
continuous matching samples, and Volcano Panic loses 57,772, with their first differing
samples remaining in the same frames. Mighty Tank's continuous audio is unchanged.
The matching sample counts include silence and do not measure perceived differences.
The firmware SHA-256 is
`a42a4d6e344757ea6554a80b7b5e4d0ebe439b9ce2b0765cc8ba090846934ca8`.

#### Volcano Panic after the fixed-clear change

The first IRQ acceptance difference between the previous and revised SWK runs occurs
inside the same frame-94 `$F00F` call. Both BIOSes enter at clock 6,741,552 and return
at 6,757,710. UMC accepts its IRQ at 6,750,376, revised SWK at 6,750,374, and previous
SWK at 6,750,372. The revised return IRQ age is two clocks ahead of UMC. Despite this
closer boundary, by the frame-127 sound update all ten corresponding AY writes are
30 clocks early in revised SWK and 20 clocks early in previous SWK. Register numbers
and values match. These are local controller-cycle traces against UMC as a black box.

The next `$F01E` call starts at 6,782,934 and returns at 6,930,322 under both BIOSes,
after five IRQs. Its return IRQ age is 16,092 in UMC and 16,100 in revised SWK.
A diagnostic subtraction of eight clocks from SWK's IRQ age at that return restores
the previous first differing continuous stereo sample, 120,785 in frame 154, and
raises matching samples from 134,693 to 191,900 of 788,716. Previous SWK matches
192,465 samples. Adjustments of minus four, plus four, and plus eight clocks leave the
revised continuous comparison unchanged. Correcting the two-clock `$F00F` return
age alone also leaves the continuous result unchanged. These are in-memory diagnostic
interventions; they do not establish a firmware implementation or perceptual impact.

Six temporary `$F01E` page-loop schedules left Volcano Panic's 1,000-frame report row
unchanged. Four introduced Hot Hero audio differences at frame 15, and four introduced
earlier Riddle of the Ancient Tomb departures. Forty temporary opaque-tile tail
instruction schedules split into two outcomes: 20 retained Volcano's current row,
and 20 raised its matching audio buffers from 164 to 178 while moving the first
mismatching buffer from frame 139 to 92. Two alternate `$F00F` column-boundary
instruction orders left Volcano's report row unchanged. These are focused experiments,
not a full-corpus evaluation. No additional firmware change was retained. The evidence
connects the loss to the interaction between incoming IRQ phase and `$F01E`; the exact
caller-independent instruction schedule remains unresolved.

Six further temporary `$F00F` schedules move nine CPU cycles from the final delay
to the setup and vary the order of the added stack pair and NOP. They preserve the
measured clear duration and column cadence, with the first data write 22 clocks early
rather than 40. All six leave Volcano Panic's 1,000-frame report row unchanged and
move Magic Jigsaw's first later VRAM difference from frame 19 to 13. The variants are
temporary and were not run through the full corpus. Together with the `$F01E` trials,
this leaves the audio recovery demonstrated by the IRQ-age intervention without a
caller-independent firmware implementation.

#### Fixed-clear row instruction order

A temporary `$F00F` schedule moves the row decrement before its data write. It preserves
the 18-clock data cadence and 15,930-clock complete duration, while making each data
write four clocks later and 36 clocks early relative to UMC in the masked synthetic
case. The adjusted prototype test passes. On the 80-deadline IRQ grid, UMC acceptance
matches increase from 19 to 45, gaining 26 and losing none. The callback-enabled grid
with an immediate-return synthetic callback has the same acceptance counts. At cases
where both SWK schedules accept at the same clock, its recorded callback-entry X, Y,
stack pointer, carry, and overflow agree. This does not establish arbitrary callback
or nested interrupt equivalence.

The complete 62-cartridge, 1,000-frame sweep gains 14 controlled LCD and 12 controlled
VRAM matches but loses 846 audio-buffer matches. Mighty Boxer gains 11 in each video
measure, and Mighty Tank regains one VRAM match. GP Race gains a one-byte transient
VRAM difference at frame 242; its `$F00C` call begins 16 clocks before UMC, compared
with matching entry clocks before this trial. Mars Voyage gains its first later LCD and
VRAM differences at frames 317 and 514. Its matching continuous stereo samples fall
from 601,732 to 330,171. GP Race falls from 673,971 to 337,894. Both first differing
continuous samples stay in the same frames. The row reorder is retained provisionally despite
these cross-service losses, to trace the downstream phase chain. The current comparison tables
include the trial.

#### GP Race phase following the fixed-clear row reorder

In GP Race, both SWK schedules and UMC enter the opening `$F00F` at clock 256,048.
The previous SWK schedule accepts the IRQ at 261,948, four clocks after UMC. The
reordered schedule accepts at 261,944, the same clock as UMC. The following `$F018`
starts at the same clock in both runs; its next IRQ accepts at 294,714 in revised SWK,
compared with 294,720 in UMC and 294,724 in previous SWK. This is the first IRQ
acceptance difference between the two SWK schedules. The frame-9 AY update is then
22 clocks early in revised SWK versus ten clocks early previously.

At frame 242, the revised run enters `$F00C` 16 clocks before UMC and has one
differing VRAM byte at the frame boundary. Previous SWK enters at the UMC clock and
matches VRAM there. Pixels match throughout the boundary in both runs, and VRAM
matches again at frame 243. These observations locate a downstream call-phase
change; they do not prove that the entire audio loss has one cause.

The provisional firmware has SHA-256
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`.
Both comparison tables were refreshed from the complete 62-cartridge, 1,000-frame
sweep. Controlled LCD/VRAM matches increase by 14/12, while audio-buffer matches
fall by 846. The earliest audio differences for GP Race and Mars Voyage remain in the
same frames, but their continuous matching stereo samples fall from 673,971 to 337,894
and from 601,732 to 330,171 respectively. Mars Voyage also gains first later LCD and
VRAM differences at frames 317 and 514. These regressions remain open work.

#### Mighty Tank pair-stream follow-up after fixed-clear alignment

With the retained fixed-clear row schedule, Mighty Tank's opening `$F00F` accepts its
IRQ at the UMC clock. Both BIOSes enter `$F018` at clock 30,505,422 with IRQ age
4,112. The six SWK interrupt acceptances during that call are 2, 4, 10, 8, 8 and
10 master clocks early relative to UMC. Both calls return at 30,700,014, but the SWK
timer age is 2,078 rather than 2,068. Thus the ten-clock residual is generated inside
the pair stream in this run, without an incoming fixed-clear phase difference.

Three temporary schedules rearranged existing instructions within the opaque column
writer. All passed the experimental firmware's synthetic tests. One moves the first
IRQ two clocks later, to UMC's clock; the following five acceptances and the return
age remain unchanged. In 250-frame controlled Mighty Tank runs, none changes the
frame-46 first audio difference or the frame-231 two-byte VRAM difference. These are
bounded tests, and no schedule was retained.

As a stronger diagnostic, a 1,000-frame controller-cycle run replaced SWK with UMC
only from entry to return of the opening `$F018`, including its resident IRQ wrapper.
This aligns the measured return timer age. The first VRAM and LCD differences still
occur at frames 231 and 333, and the first differing continuous audio sample remains
35,461 in frame 46. Compared with the normal SWK run, the control gains LCD matches
at frames 821 and 948, loses one at 951, and gains a VRAM match at 926. Continuous
matching stereo samples change from 519,135 to 518,501 out of 788,716. The traced
audio-buffer counts use this diagnostic runner and are not the comparison-table audio
metric. The substitution also changes return status residue, so it does not isolate
IRQ timing alone or establish a firmware fix. It shows that the present first frame
departures are not cleared simply by replacing this complete call; their immediate
causes still need tracing independently.

The frame-231 boundary occurs at post-entry clock 16,781,128. The `$F027` call
starts 16 clocks earlier in SWK, but its writes to plane-0 addresses `$0F92` and
`$0FB2` occur 46 clocks later than UMC. UMC clears those bytes at 16,781,088 and
16,781,120, just before the boundary; SWK clears them at 16,781,134 and 16,781,166,
just after it. Both bytes match again at frame 232, and no pixels differ at frame 231.
This locates the immediate VRAM split in `$F027` write scheduling and call phase,
without establishing which earlier phase discrepancy is responsible for the entry.

#### Mighty Tank IRQ phase chain into the frame-333 pixel difference

A fresh trace used the current SWK image (SHA-256
`6a5fcbe110c63450127e01380e79621662e0560f7d92d67b409ba3fe11624d69`), UMC, and the
same local read-only Mighty Tank cartridge under the 1,000-frame `controller_cycle`
comparison. It reproduced the first VRAM difference at frame 231 and first LCD
difference at frame 333. A diagnostic instruction/LCD-write trace ran both machines
through frame 336 with the same controller schedule. The trace retained only derived
call, IRQ, address, clock, byte-difference, and pixel-difference data; no ROM or BIOS
bytes or machine-state snapshots were retained.

Both BIOSes entered at master clock 30,239,372, frame phase 58,772, and IRQ clock
218. At frame 231, the `$F027` call from `$63CC` began at post-entry clocks 16,779,594
(UMC) and 16,779,578 (SWK), with IRQ clock 822 in both. The calls each lasted 98,790
clocks and took three IRQs. For plane-0 addresses `$0F92` and `$0FB2`, UMC's zero
writes occurred at call offsets 1,494 and 1,526; SWK's occurred at 1,556 and 1,588.
The SWK writes were therefore 46 clocks later in absolute time. They straddled the
frame-231 boundary, producing two different VRAM bytes but no different LCD pixels;
both bytes matched again at frame 232. This is a transient VRAM split, not a displayed
frame regression.

The frame-333 LCD difference has a separate, traceable phase chain. In the frame-318
`$F027` call, both machines entered with IRQ clock 812 and ran for 115,654 clocks,
but SWK's three IRQ acceptances occurred 2, 6, and 8 clocks later relative to call
entry. Its IRQ clock at return was 18,148 versus UMC's 18,156, an eight-clock phase
residual. In the following frame-319 `$F009` wait, SWK began with IRQ clock 18,338
versus UMC's 18,346, took the same 21 IRQs, and ran 16 clocks longer; this brought
both machines back to the same master clock while leaving SWK's IRQ clock 354 versus
UMC's 344. At frame 329, `$F003` began at the same master clock in both machines,
with IRQ clocks 366 (SWK) and 356 (UMC). Both took eight IRQs, but SWK returned
16 clocks earlier, with IRQ clocks 344 (SWK) and 354 (UMC). The next `$F027`
therefore began 16 clocks earlier in SWK.

In that frame-332 `$F027` call, both BIOSes wrote `$40` to plane 1, VRAM address
`$1032`, at the same call offset, 96,528 clocks. UMC wrote at post-entry clock
24,216,928, exactly at its frame-333 boundary; SWK wrote at 24,216,912, 16 clocks
before its boundary. At frame 333, this left one different VRAM byte (`$00` UMC,
`$40` SWK) and one different pixel at `(137, 131)` (shade 2 UMC, shade 3 SWK). Both
outputs matched again by frame 334. The immediate displayed difference comes from
the earlier `$F003` return-phase chain moving the otherwise equal-offset `$F027`
write across the LCD sample boundary. No firmware change was made; a caller-shaped
phase correction and regression check remain open.

#### Mighty Tank wait-entry phase intervention

In a temporary diagnostic replay of the same 1,000-frame controller-cycle run, SWK's
IRQ clock was reduced by ten master clocks at entry to the frame-329 `$F003` call,
from 366 to UMC's 356. This changes emulated machine timing in memory and is a causal
probe, not a firmware implementation. The following `$F027` then entered at the same
post-entry clock and IRQ clock as UMC (24,120,400 and 828). The frame-333 pixel and
VRAM difference disappeared; frame 334 also matched. Across the raw 1,000-frame run,
matching LCD frames rose from 989 to 990 and matching VRAM frames from 984 to 985.
This single-cartridge intervention does not establish behavior across other callers,
audio, or other games. A firmware schedule that reproduces the phase relationship
without altering the ready-path contract and other callers remains to be found.

#### Mighty Tank compositor-return phase intervention

In the same 1,000-frame controller-cycle replay, a separate in-memory intervention
increased SWK's IRQ clock by eight at the frame-318 `$F027` return, from 18,148 to
UMC's 18,156. This matched that one observed return value while leaving the prior
execution and master clock unchanged. The later frame-332 `$F027` still started 16
clocks earlier in SWK, although both entry IRQ clocks were 828. Frame 333 retained
one differing LCD pixel and one differing VRAM byte. Raw LCD matches remained 989;
VRAM matches fell from 984 to 983. Audio was not compared. The intervention is not
a firmware change and does not establish what a complete caller-shaped correction
would do. It shows that matching the frame-318 return IRQ clock alone is insufficient
to reproduce the successful frame-329 wait-entry intervention.

#### Mighty Tank wait-phase origin and cross-frame control

Fresh UMC/SWK call and IRQ traces under the same controller-cycle schedule locate
an earlier persistent master-clock lead. The frame-16 `$F027` starts and returns at
the same master clocks in both runs, but returns with IRQ clock 26,592 in UMC and
26,604 in SWK. The frame-17 `$F009` begins at post-entry clock 1,173,556 in both,
with IRQ clocks 26,782 and 26,794 respectively. It returns at 1,835,326 in UMC and
1,835,310 in SWK, with IRQ clock 344 in both. The resulting 16-clock SWK lead
persists through the following `$F003` and most later calls into frame 318.

At the frame-319 `$F009`, the last three IRQ acceptances in the ordinary run are
ten clocks early in SWK. At frame 329, the last three `$F003` acceptances are six
clocks early. The ten-clock wait-entry intervention aligns all eight observed
frame-329 IRQ acceptances with UMC. By contrast, aligning the frame-318 `$F027`
return IRQ clock makes the frame-319 wait duration and return IRQ clock match UMC
but retains the 16-clock master-clock lead; the frame-329 wait then also retains
that lead. These observations distinguish IRQ-clock phase from the absolute clock
offset that determines the later LCD sampling relationship.

A separate in-memory diagnostic reduced SWK's IRQ clock by 12 at frame-17 `$F009`
entry, from 26,794 to 26,782. At frame 332 the subsequent `$F027` begins at UMC's
master clock, though its IRQ clock is ten behind UMC; frame 333 then matches in LCD
and VRAM. Over 1,000 raw frames, LCD matches fall from 989 to 986: frame 333 improves
while frames 160, 304, 876 and 963 regress. VRAM matches remain 984, with frames
303 and 333 improving and frames 893 and 990 regressing. Audio was not compared.
These in-memory changes probe causality rather than implement a firmware policy; no
claim is made that a schedule matching the entry IRQ clock would produce exactly
the same result. The control demonstrates that removing this single lead can move
visible differences elsewhere, so the frame-333 gain alone does not justify it.

#### Mighty Tank frame-16 compositor IRQ trace

In the same controlled-input run, both frame-16 `$F027` calls enter at post-entry
clock 1,049,280, with IRQ clocks 818 (UMC) and 828 (SWK). Their three IRQ
acceptances are 12, 10 and 12 master clocks earlier in SWK. Both return at
1,173,366 after 124,086 clocks, with IRQ clocks 26,592 and 26,604 respectively.
Thus ten clocks of the final twelve-clock timer discrepancy were present at entry;
the call changes the residual by a net two clocks. These are instruction-boundary
measurements in the emulator, not physical timing measurements.

An in-memory diagnostic subtracting ten clocks from SWK's IRQ clock at this
`$F027` entry yields the same 1,000-frame raw LCD/VRAM match totals and the same
improved and regressed frames as the frame-17 `$F009` entry adjustment above. It
clears frame 333 but loses LCD matches at frames 160, 304, 876 and 963. Audio was
not measured. This intervention changes the machine's IRQ timer; it is not an
implementable firmware change or proof that a different instruction schedule would
have those effects.

The incoming ten-clock discrepancy follows the frame-12 `$F003` wait: SWK enters
16 master clocks earlier with IRQ clock 356 versus UMC's 366, and both return at
the same master clock with IRQ clocks 354 and 344. A separate diagnostic adds ten
to SWK's IRQ clock at that wait entry. Its 1,000-frame raw LCD and VRAM difference
sets are identical to the unmodified run, including frame 333. Aligning the timer
at that point therefore does not by itself supply a useful correction. These
controls favor investigating the actual wait and callback instruction boundaries
across callers before changing the resident firmware.

#### Mighty Tank matched-entry wait replay

The frame-12 `$F003` and frame-17 `$F009` calls were traced with the same local
read-only cartridge and standard controller-cycle schedule. The eight frame-12
callbacks and 21 frame-17 callbacks each entered 108 master clocks after IRQ
acceptance in both BIOSes. Individual callback durations ranged from 156 to 392
clocks for frame 12 and from 156 to 3,128 clocks for frame 17; corresponding
durations matched. The final frame-12 callback returned at post-entry clocks
1,048,726 (UMC) and 1,048,716 (SWK); the final frame-17 callback returned at
1,835,246 and 1,835,230 respectively. These are cartridge callback effects in
this run, not a general callback-duration contract.

To isolate the wait from its incoming phase, copied the UMC machine state in memory
immediately after the frame-17 `$F009` call entry and replayed it twice: once with
UMC resident and once with SWK resident, including each BIOS's IRQ wrapper. Both
replays took 661,770 master clocks, accepted 21 IRQs, and entered the cartridge
callback 21 times. All 21 IRQ acceptance offsets and all 21 callback-entry offsets
matched. Both returned with IRQ clock 344, wait counter zero, and matching A/X/Y/P
values. The first and last IRQ acceptances occurred 5,990 and 661,426 clocks after
entry. This is a single caller context with its held input and in-memory snapshot;
it does not cover other phases, arbitrary callbacks, or prove full state equality.
No authentic BIOS bytes or captured state were retained. The result supports an
incoming-phase explanation for this observed wait difference, while leaving open
the upstream source and whether correcting it improves output across games.

#### Mighty Tank frame-8 compositor matched-entry replay

Replayed the frame-8 `$F027` call from a single in-memory UMC entry state using
UMC and SWK as resident firmware, including their IRQ wrappers. The local
read-only Mighty Tank cartridge and the controller-cycle run supplied the call
context; input remained held at its entry value during the replay. Both calls
returned after 68,048 master clocks with two IRQs and two cartridge callbacks.
UMC accepted the IRQs at offsets 21,586 and 54,362, and SWK at 21,582 and
54,352: SWK leads by four and ten clocks. Callback-entry offsets have the same
differences. The final IRQ clocks are 13,686 and 13,696 respectively. Checked
non-stack RAM, VRAM, framebuffer pixels, AY registers, A/X/Y/P and the wait
counter agree at return; those checks do not cover every peripheral phase or
intermediate display event.

In SWK, the interrupted instruction boundaries are `$FD6E` in the large-object
row writer and `$FDB6` in small-object source preparation. These locations refer only
to the independently authored SWK firmware. This replay establishes that the
ten-clock IRQ-clock difference at this return can arise within `$F027` even at
the same entry state; matching total duration and final output is insufficient
to align its IRQ phase. The single live caller does not establish a general
replacement schedule or show that fixing either individual IRQ improves audio
or displayed gameplay. No firmware change or authentic BIOS bytes were retained.

#### Large-object row padding IRQ trial

A temporary independently authored SWK candidate replaced the large-object
row writer's four-cycle absolute `BIT` padding with two two-cycle `NOP`s. An
unexecuted byte after the writer preserved later code placement. The generated
4 KiB image had SHA-256
`73915831fdc96d0a7babf7cf926edc367479702493b079eb2f0fe776f9783469`.
The frame-8 Mighty Tank matched-entry replay retained the 68,048-clock duration,
the checked final state and both early IRQ offsets. The first targeted IRQ occurs
before the padding instruction, so splitting that instruction does not move its
acceptance. This candidate also changes status flags visible to an interrupt
callback, because `BIT` updates flags and `NOP` does not.

The required complete 62-cartridge, 1,000-frame controller-cycle comparison
against UMC reduced controlled LCD matches from 61,307 to 61,295 and controlled
VRAM matches from 61,445 to 61,436. Matching audio buffers fell from 40,644 to
40,629. Devil Castle lost 12 controlled LCD and eight controlled VRAM matches;
its audio matches fell by 12. Brick Blaster gained 12 audio matches, while
Galaxy Invaders lost 12 and Money Maze lost four. These are frame-buffer metrics,
not measurements of perceived audio or complete gameplay. The candidate was
rejected: it does not align the targeted IRQ and changes callback-visible flags.
The current firmware and its comparison tables remain those of the prior image.

#### Large-object row increment reorder

A second temporary 4 KiB SWK candidate moved the large-object writer's `INX`
before its LCD data store. This preserves each row's total instruction time and
final X, but moves the data write four master clocks later and changes when an IRQ
callback observes X and its flags. The candidate SHA-256 is
`1144a57265ee2c44272ecc073f666b9371b5af279c14164a62cc603c9ece7120`.
In the Mighty Tank frame-8 matched-entry replay, both IRQ acceptances remained
four and ten clocks early; duration and checked final state remained unchanged.
The first IRQ is accepted at the deadline immediately after the row-loop branch,
so moving an earlier increment without changing that boundary does not move it.

The complete 62-cartridge, 1,000-frame controller-cycle sweep against UMC raised
controlled LCD matches from 61,307 to 61,322, controlled VRAM from 61,445 to
61,448, and matching audio buffers from 40,644 to 40,867. Box Forum gained 246
audio-buffer matches and Devil Castle gained 12 controlled LCD matches. Against
those gains, Mighty Tank's first later LCD difference moved from frame 333 to 304,
Galaxy Invaders' from 32 to 22, Incantational Couple's from 254 to 230, and
Vindicators' first later VRAM difference from frame 231 to 203. Devil Castle's
first differing audio buffer moved from frame 464 to 361 and it lost 14 audio
matches; Galaxy Invaders also lost 14. Frame-buffer equality is not a direct
measure of audibility or perceived quality. The candidate was rejected because
it does not align the targeted IRQ and introduces earlier displayed differences;
the callback-visible change also needs its own contract evidence. Current
firmware and comparison tables remain unchanged.

#### Large-object row branch inversion trial

A temporary SWK candidate inverted the large-object writer's row-ending branch,
used a jump on the column-ending path, and changed the continuing path's
absolute `BIT` to a zero-page `BIT`. The continuing path retains its total
duration and reads the same low-RAM byte, but the column-ending path takes two
additional CPU cycles. The two-byte expansion was accommodated by removing two
unused bytes from the end of the adjacent small-redraw segment; this relocates
that segment's code and can itself change instruction-boundary timing. The
candidate SHA-256 is
`b5409154c7e35ce099807a57f58ff45fac4944af05bb6c4f714a38dace93b085`.

In the frame-8 Mighty Tank matched-entry replay, both IRQ acceptances remained
four and ten master clocks early. The call duration rose from 68,048 to 68,072
clocks, while the checked final non-stack RAM, VRAM, framebuffer pixels, AY
registers and A/X/Y/P matched. The first IRQ still arrived at the exact timer
deadline but interrupted an earlier writer instruction, because accumulated
column-transition time moved the row schedule. This replay does not establish
callback-state equivalence or intermediate LCD equality.

The complete 62-cartridge, 1,000-frame controller-cycle sweep against UMC
reduced controlled LCD matches from 61,307 to 60,445, controlled VRAM matches
from 61,445 to 60,575, and matching audio buffers from 40,644 to 39,755.
Galaxy Invaders lost 597 controlled LCD and 610 controlled VRAM matches;
Mighty Tank's first later LCD difference moved from frame 333 to 260. Devil
Castle gained seven controlled LCD and two controlled VRAM matches, and
Enchanted Bricks gained ten and two respectively. These frame-buffer counts
do not establish perceived differences. The candidate was rejected because it
does not align the targeted IRQ and introduces substantial timing regressions.
Current firmware and its comparison tables remain unchanged.

#### Mighty Tank first compositor IRQ deadline intervention

In the frame-8 matched-entry `$F027` replay, the first SWK IRQ deadline lands
exactly after the large-object row-loop branch, at call offset 21,582. A temporary
in-memory intervention subtracted two master clocks from the SWK IRQ clock just
before that branch. The branch then finished before the deadline and the following
four-CPU-cycle padding instruction spanned it. SWK accepted the first IRQ at
21,590, four clocks later than UMC's 21,586; its second IRQ aligned at 54,362.
Both replays still returned after 68,048 clocks with matching checked non-stack
RAM, VRAM, framebuffer pixels, AY registers and A/X/Y/P; IRQ clock was 13,686 in
both. This intervention changes the emulated timer and is not firmware code.

Applied at the same point in a complete Mighty Tank 1,000-frame controller-cycle
run, this control cleared the frame-333 LCD and VRAM difference. Relative to the
unmodified raw run, LCD matching frames fell from 989 to 986: frame 333 improved,
while frames 160, 304, 876 and 963 regressed. VRAM remained at 984 matching frames:
303 and 333 improved, while 893 and 990 regressed. Audio was not compared. This
matches the observed difference sets of the frame-17 wait-entry control, but does
not prove that an instruction schedule would have the same effects. In this caller,
merely delaying the first IRQ past the current eight-master-clock padding moves it
from four clocks early to four clocks late. A useful schedule must expose the
intermediate instruction boundary while preserving row and column timing and
callback-visible behavior, then demonstrate a net output benefit across callers.

The matched-entry replay's IRQ stack also exposes callback-visible status. At the
first UMC acceptance, the pushed status byte is `$21`; SWK pushes `$20`. At the
second acceptance they are `$20` and `$A0`, respectively. These are the 6502
status bytes recorded by interrupt entry. A temporary replacement of the four-
cycle `BIT` padding with `SEC; NOP` kept call duration and final checked outputs,
but did not change either acceptance: the first SWK IRQ is already pending when
the CPU next reaches `$FD6E`, before either replacement instruction can execute.
The early edge therefore cannot be fixed by changing only the padding after the
current branch. A candidate must move an instruction boundary across the timer
deadline and account for the interrupt-pushed status as part of callback-visible
equivalence.

To check whether this byte difference is consumed by current callers, a temporary
diagnostic watchpoint tracked reads of each hardware-pushed IRQ status and return-
address byte while execution was inside the cartridge IRQ callback. It observed
zero such reads in the first 336 post-entry frames of Mighty Tank, Devil Castle,
and Galaxy Invaders, under both UMC and SWK. This narrows the practical concern for
these runs but does not specify arbitrary callbacks, all call sites, or later
gameplay. The current contract has no verified behavior for callbacks that inspect
or alter the saved IRQ frame; prioritize demonstrated IRQ timing and output effects
meanwhile.

The complete 62-cartridge, 1,000-frame controller-cycle sweep against UMC used
firmware SHA-256
`d9ad5fee640b335b3af1c904032fbf61964379f6065754c0862b3c3780150657`. The
controlled LCD and VRAM totals fell from 61,307 to 61,295 and from 61,445 to
61,436; matching audio buffers fell from 40,644 to 40,629. Devil Castle lost 12
controlled LCD and eight controlled VRAM matches, and Galaxy Invaders lost 12
audio matches. Incantational Couple gained one controlled LCD match; other small
changes do not offset the aggregate losses. The candidate was rejected: it does
not move the Mighty Tank IRQ edges and regresses aggregate comparison results.
Current firmware and its comparison tables remain unchanged.

#### Large-object branch inversion with entry-cycle removal

A follow-up trial combined the prior branch inversion with removal of the two-CPU-
cycle `NOP` between `CLV` and the first writer-column setup. The intended change
was to offset the accumulated column-transition delay before the first IRQ. The
candidate SHA-256 is
`89b28ed05fb329f9dd6ac2fb8c94479f66d97d95cff073f95636f561f21557fd`.

The frame-8 Mighty Tank matched-entry replay still accepted SWK's IRQs at offsets
21,582 and 54,352, four and ten clocks before UMC. Its duration increased from
68,048 to 68,068 clocks, and its ending IRQ clock shifted from 13,686 to 13,716.
The first IRQ interrupted the branch at `$FD6B`; the NOP removal changed the
surrounding address and schedule but did not move the acceptance edge.

The complete 62-cartridge, 1,000-frame controller-cycle sweep against UMC reduced
controlled LCD matches from 61,307 to 60,538, controlled VRAM matches from 61,445
to 60,630, and matching audio buffers from 40,644 to 39,919. Galaxy Invaders lost
592 controlled LCD and 600 controlled VRAM matches; Witty Apee lost 77 and 61,
and Mars Voyage lost 25 and 14. Mighty Tank gained one raw VRAM match and 50 audio
matches, while its controlled LCD count was unchanged. This schedule was rejected:
it did not move IRQ acceptance and caused broad output regressions. Current
firmware and comparison tables remain unchanged.

#### Move the row mask test before its conditional branch

A separate temporary candidate moved the row loop's four-cycle absolute `BIT`
before the branch and pointed it at the `$0F` immediate operand of the preceding
`AND`. Because A already held the low nibble, the `BIT` retained the branch's
zero-test while placing an instruction across the pending IRQ deadline. It also
removed the preceding `CLV` and `NOP` setup to offset the added cycles at the prior
column transition. Candidate SHA-256:
`cd5a870018b95bc731ee87a1f7efd8ca314f6666b39c12b21dd0fbad945706a9`.

In the frame-8 Mighty Tank replay, the first IRQ still arrived at 21,582, four
clocks early, and the second moved from 54,352 to 54,350, twelve clocks early.
The first event interrupted at `$FD68`, before the moved `BIT`. The call duration
increased from 68,048 to 68,088 clocks. Its first large-object write was eight
clocks later than baseline. The intended deadline crossing did not occur.

The full 62-cartridge, 1,000-frame controller-cycle sweep against UMC reduced
controlled LCD matches from 61,307 to 60,431, controlled VRAM matches from 61,445
to 60,556, and matching audio buffers from 40,644 to 39,845. Galaxy Invaders lost
607 controlled LCD and 623 controlled VRAM matches; Witty Apee lost 89 and 77;
Incantational Couple lost 144 matching audio buffers. Mighty Tank gained two
controlled LCD matches and 40 audio matches, but lost two controlled VRAM matches.
The candidate was rejected because it did not align IRQ acceptance and caused
large cross-title regressions. Current firmware and comparison tables remain
unchanged.

#### Page-crossing row continuation trial

A temporary layout redirected the continuing row branch to a NOP/JMP trampoline
in the previous code page. The taken branch crosses the page boundary, adding the
two CPU cycles needed for an instruction boundary at the IRQ deadline. The
small-background path was arranged to share the trampoline bytes while retaining
its measured duration. Removing the setup NOP compensated the first column
transition. Candidate SHA-256:
`12e4df0cfadd62f4ac5e6b3572ce1d279eea21542d423ca34fad9f4daf32e7e7`.

In the frame-8 Mighty Tank matched-entry replay, the first SWK IRQ now aligns
exactly with UMC at 21,586; it interrupts at trampoline address `$FCF6`. The second
acceptance moved from 54,352 to 54,358, four clocks early instead of ten. The call
returned 16 clocks later than UMC, while checked non-stack RAM, VRAM, framebuffer
pixels, AY registers and final A/X/Y/P still matched. The continuing-row cadence
was preserved, but the column-end path now spends two extra CPU cycles on its
branch and jump.

The full 62-cartridge, 1,000-frame controller-cycle sweep against UMC reduced
controlled LCD matches from 61,307 to 60,488, controlled VRAM matches from 61,445
to 60,627, and matching audio buffers from 40,644 to 39,649. Galaxy Invaders lost
588 controlled LCD and 590 controlled VRAM matches; Witty Apee lost 71 and 54;
Incantational Couple lost 159 matching audio buffers. Mighty Tank lost two
controlled LCD and five controlled VRAM matches but gained 32 audio matches. The
candidate aligned the first IRQ edge but was rejected because the uncorrected
column-transition cost caused broad output regressions. Current firmware and
comparison tables remain unchanged.

#### Two-branch row continuation follow-up

A follow-up layout retained the original zero-test branch for the column transition, then used a
page-crossing `BNE` to reach a bare `JMP` back to the row writer. Its intended cycle count matched
the original continuing-row and column-transition paths while preserving the trampoline layout.
The temporary build SHA-256 was
`a29638381444f62b1fae1f3de7ef19e355c4aea90ce907e4f9aec50fa7c97ae7`.

The 62-cartridge, 1,000-frame controller-cycle sweep against UMC reported 54,548 controlled LCD
matches, 54,531 controlled VRAM matches, and 39,037 exact audio buffers. Relative to the current
comparison totals (61,307, 61,445, and 40,644), this is a loss of 6,759 LCD matches, 6,914 VRAM
matches, and 1,607 audio buffers. The candidate is rejected; the current firmware and comparison
tables remain unchanged.

The temporary artifacts from the first run of this branch arrangement disappeared before its
sweep report was collected. Rebuilding the arrangement produced the hash above, which differs from
the first run's hash, so the earlier matched-entry IRQ trace is not attributed to this image. No
matched-entry replay was completed for this reconstructed build. Its sweep gives no evidence that
the branch rearrangement improves caller-visible behavior. The next experiment should inspect the
specific instruction boundary that accepts Mighty Tank's first IRQ and find a one-time phase shift
that leaves subsequent row cadence and column transitions unchanged.

#### Live IRQ trace and one-shot phase trials

A no-input Mighty Tank replay measured the eighth post-entry frame with the current UMC and SWK
images. The first two UMC IRQs occurred at offsets 458,588 and 491,356; current SWK accepted at
458,578 (10 clocks early) and 491,356 (aligned). The third UMC IRQ occurred at 524,128 while SWK
accepted at 524,124, before executing the row-loop `BIT` at `$FD6E`. The recorded PC is the next
instruction at the IRQ check. The two-branch row candidate with the extra small-background branch
accepted this third IRQ at 524,128, at `$FCF8`, but retained the first IRQ's 10-clock lead. This
was a live post-entry trace, not the matched-entry replay, and its corpus regression is recorded
above.

A follow-up removed that small-background branch, restoring its original route. This build,
`0636ee0044c2c3538f50e422553fc070b7f1285fa2f8e95fe7dcdee40d3fbb36`, returned the selected IRQ
to 524,124. Its full 62-cartridge, 1,000-frame sweep produced 55,155 controlled LCD matches,
55,180 controlled VRAM matches, and 39,710 exact audio buffers: losses of 6,152, 6,265, and 934
against the current totals. It is rejected.

Adding one setup `NOP` before the large writer moved the selected IRQ to 524,128, matching UMC.
The following two SWK IRQs moved to 556,900 and 589,668, each four clocks early versus UMC's
556,904 and 589,672. The build SHA-256 was
`6afe3110ed185c8c99e1fc3400beade3f51c7c090e5c9118c06444d9360447aa7`. Its full sweep reported
55,212 controlled LCD matches, 55,224 VRAM matches, and 39,607 exact audio buffers, losses of
6,095, 6,221, and 1,037. A same-cycle variant that restored `CLV` instead of the `NOP` had SHA-256
`130addbf13caa060a28805e5a85707664c38add5265166905bab84b090d28e3a` and identical sweep totals.
Neither candidate is retained: aligning this one live IRQ shifts the service's output schedule and
does not improve corpus agreement.

A code-layout trial moved the row loop before the compositor and used a page-crossing branch to a
zero-page `BIT` trampoline, which then fell through to the row data loop. This retained the tested
46-master-clock within-column cadence and the `BIT` flag effects. The isolated large-object call,
however, took 30,720 clocks versus UMC's 30,676; its wrapped large-object case took 32,284 versus
32,242. The two small-object controls were each two clocks longer. Group-start write residuals
against UMC were -2, +8, +24, +44, +54, and +70 clocks for the six 16-byte groups; row writes
within each group retained their 46-clock spacing. The selected live IRQ occurred at 524,126,
two clocks early. Candidate SHA-256:
`6d853d42e02be84a0e6ac183d30a48301d883a0a1c813e16891432cc0f6bc28e`.

Its full 62-cartridge, 1,000-frame sweep produced 54,459 controlled LCD matches, 54,374 VRAM
matches, and 39,297 exact audio buffers, losses of 6,848, 7,071, and 1,347. The layout is
rejected. Taken together, these trials show that moving the acceptance edge by one CPU cycle is
possible in a live caller, but the current branch layouts disturb group transitions or later output
phase. The next candidate must preserve the per-group writer schedule as well as the IRQ boundary;
clock alignment by itself is insufficient.

The next layout kept the small-object route intact and replaced the immediate row mask with an
absolute read from the existing `$0F` operand in the compositor. A taken branch returned to a
nearby row trampoline, leaving the within-column writer cadence unchanged while moving the live
IRQ check. The candidate SHA-256 was
`d209738095e055f2c6550bef80049e1ede363adf2c7949630d368139d8db1be3`. In the no-input Mighty Tank
frame-8 trace, the selected SWK IRQ moved from four clocks early to UMC's +524,128 boundary; the
next two were eight and four clocks early. The accepted interrupt's pushed status still differed
in carry. The isolated large-object duration was 30,694 clocks versus UMC's 30,676, and the wrapped
case was 32,258 versus 32,242. Row writes remained 46 clocks apart, while group-start residuals
grew from 0 to +4, +14, +28, +32, and +42 clocks. The full 62-cartridge, 1,000-frame sweep fell to
54,624 controlled LCD matches, 54,546 VRAM matches, and 39,754 exact audio buffers: losses of
6,683, 6,899, and 890 against the current build. This candidate is rejected. It confirms that
preserving row cadence is not enough; the column and plane transition paths are the dominant
remaining target. A direct per-write comparison against current SWK shows the candidate adds two
clocks of drift by the second group, four by the third, twelve at the plane transition, fourteen
by the next group, and sixteen by the final group. This concentrates the next trace on the plane
switch and post-switch setup rather than the steady row loop.

#### Mighty Tank live plane-switch instruction trace

An instruction-stepped frame-8 Mighty Tank run captured `$F027` writes in both UMC and current SWK.
At the first plane switch, UMC's final old-plane write was at call offset 22,362 and its first
new-plane write at 22,438, a 76-clock gap. SWK wrote those bytes at 22,372 and 22,454, an 82-clock
gap. Between the writes, SWK executes the row-mask branch, the `$60` completion check, the `$30`
plane check, and then loads the plane selector before programming the LCD address. UMC's path
branches directly from its column check into the plane setup. At the later measured plane switch,
both BIOSes have a 76-clock write gap (UMC offsets 42,194–42,270; SWK offsets 42,194–42,270).
This identifies a one-time first-switch path difference rather than a repeated cost at every plane
boundary.

The rejected absolute-mask candidate's first old/new plane writes were at offsets 22,376 and
22,466, a 90-clock gap. Its later measured switch also retained the 76-clock gap. Thus the earlier
IRQ-alignment result came with a 14-clock first-switch penalty against UMC and should not be used
as a template for another row-loop rewrite. A targeted code-layout hypothesis is to make the
`$30` transition branch directly into plane setup before the `$60` completion path; the BIOS image
has no spare byte, so any such candidate must account for its code size and preserve the final
column's returned register state. No new candidate was retained or corpus sweep run for this trace.

### Separate mapper investigation

Mapper activation is a separate question from the service ABI. Its hardware evidence, lazy-activation
proposal, and required full-corpus checks are tracked in
[`MAPPER_DETECTION.md`](../MAPPER_DETECTION.md); mapper accesses should not be treated as BIOS helper
semantics.

## BIOS runtime physical RAM access audit for WhizLang

A local black-box SWK emulator trace audited both authentic Bit and UMC BIOSes across all 62
cartridges in the local user-supplied collection, for 2,000 post-entry controller-cycle frames
per cartridge and BIOS (124 runs, 124 completed). The controller schedule is the standard
`controller_cycle` schedule in `tools/gamate-bios-input-campaign.sh`, with input ending at frame
851. Both revisions reached all 18 direct service slots across the corpus. There were 332,494 IRQs
per BIOS and no link NMIs. The trace begins at cartridge entry; boot accesses are excluded.

A temporary diagnostic build used the core's access watchpoints at CPU addresses `$0000–$1FFF`,
aggregated by physical offset `address & $03FF`. It recorded reads, writes, and diagnostic dummy
accesses performed by instructions entered in the BIOS address range. Cartridge callback instructions
were excluded, while BIOS interrupt-wrapper instructions were included. Actual memory values and
firmware bytes were not retained. This is dynamic black-box evidence, not disassembly. A CPU
instruction entered in cartridge code which takes an interrupt can write the interrupt stack before
the trace enters the BIOS range; the stack page is reserved regardless. Callers, source pointers,
callback behavior, dummy bus cycles, and execution paths affect the results.

Both BIOS revisions had the same union of physical offsets in this campaign:

| Access | Observed physical offsets |
| --- | --- |
| Reads | `$000–$003`, `$006–$009`, `$00B–$00C`, `$010–$015`, `$018–$01F`, `$021–$0A8`, `$0E3–$0E5`, `$0E7–$0E8`, `$0F2–$0F4`, `$0FE–$0FF`, `$1D6–$1FF`, `$201–$204`, `$20C–$211`, `$225–$227`, `$240–$24B`, `$257–$258`, `$262–$264`, `$298–$29B`, `$300–$3C7`. |
| Writes | `$000–$003`, `$00B`, `$010–$014`, `$018–$01F`, the `$F024` strided offsets in `$023–$0A0`, `$0A1–$0A8`, `$1D5–$1FD`, and `$300–$3C7`. |
| Diagnostic dummy reads | `$000`, `$010–$011`, the `$F024` strided offsets, `$0A2–$0A6`, `$1D6–$1FD`, `$300–$3C7`. |
| Diagnostic dummy writes | None recorded. |

The audit records bus accesses, including reads that follow earlier writes; unlike the refined
primary/secondary output experiments it is not a caller-dependency classification. The absence of a
read in this campaign does not supersede documented IRQ counter inputs or invalidate prior output
refinement results.

Fifteen cartridges per BIOS read candidate allocation locations in `$0A9–$0FF` or `$200–$2FF`.
A second 2,000-frame replay of those 30 BIOS/cartridge combinations, using the same input and
tracking direct service entry/return, attributed every such read to `$F012`; the union of addresses
was exactly the candidate-range read set listed above. The `$F012` contract reads its run
descriptor through the caller's `$000–$001` pointer, so these reads are consistent with
caller-provided descriptors. The service attribution is a live execution correlation, not a proof
that every address was a descriptor payload; the trace did not retain pointer values. There were no
BIOS writes to any initial WhizLang candidate range.

Existing synthetic evidence independently shows that an NMI callback which changes Y can redirect
`$F033` reads and writes as far as `$1A1`; see the packed-digit formatter contract above. The
controller-cycle sweep did not exercise link NMIs or force the proposed preserving callback. BIOS
calls with arbitrary caller-controlled RAM pointers, decimal mode, nested or nonreturning callbacks,
other unobserved inputs and paths, and all stack depths are not exhausted. Thus this audit does not
prove that candidate addresses are untouched under every possible BIOS call. In particular, reads
from game-allocated descriptors are intentional service input, not automatically a reason to
reserve the underlying allocation.
