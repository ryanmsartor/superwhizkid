# Experimental Gamate BIOS prototype

This independently authored, 4 KiB resident firmware is an **incomplete experiment**, initially
targeting the standalone Cube Up cartridge. It is not an authentic BIOS, a drop-in replacement, or
a claim of hardware accuracy. The libretro core recognizes it as `gamate_bios_swk.bin`; UMC remains
the default BIOS priority, with SWK used as a fallback when neither authentic BIOS is available.

The source implements published protocol and behavioral observations, not the original BIOS
instructions, startup graphics, or cartridge program data. The protection identifier and cartridge
header text are exact format/protocol checks, not a copied firmware or game image. Do not copy
commercial BIOS or cartridge files into the repository or rename this prototype as an authentic
BIOS.

## Building and running

The optional build requires `ca65` and `ld65` from [cc65](https://cc65.github.io/). Default builds
do not require them and do not build or install this firmware.

```sh
cmake -S . -B build-bios -DSUPERWHIZKID_EXPERIMENTAL_BIOS=ON
cmake --build build-bios --parallel --target superwhizkid_libretro gamateboot gamatebiosprototypetest
ctest --test-dir build-bios --output-on-failure -R '^gamate-bios-prototype$'
GAMATEBOOT_EXPERIMENTAL_BIOS=1 build-bios/gamateboot \
  build-bios/gamate_bios_swk.bin path/to/cartridge.bin 1000
```

The manual release workflow also builds this image with cc65 and validates the synthetic prototype
suite before placing `gamate_bios_swk.bin` at `bios/gamate_bios_swk.bin` in the release archive.

Replace the cartridge argument with a legally obtained local image. `GAMATEBOOT_EXPERIMENTAL_BIOS=1`
enables diagnostic trap reporting in `gamateboot`; it must only be used with this experimental
image. Protection, identity and checksum failures and unsupported service/NMI traps then print an
error and return a nonzero exit status. Without this option, `gamateboot` does not recognize these
prototype-specific trap addresses. The image is also usable explicitly through the library's
`gamateLoad` BIOS argument, but unsupported calls will halt in the firmware rather than produce a
frontend notification.

For interactive testing in RetroArch, place the generated `gamate_bios_swk.bin` in the frontend's
system directory and load standalone Cube Up with the newly built core. Select **BIOS Priority:
SWK** and reload content to prefer the replacement without changing either authentic BIOS file.
UMC priority tries UMC, Bit, then SWK; Bit priority tries Bit, UMC, then SWK; SWK priority tries SWK,
UMC, then Bit. Missing or incorrectly sized files are skipped; each BIOS must be exactly 4 KiB.
Invalid option values use UMC priority. Reset retains the BIOS loaded with the content.

### Three-BIOS differential sessions

`tools/gamate-three-bios-diff.py` launches three isolated RetroArch instances: UMC, Bit, and SWK.
Each instance receives the same core, cartridge, window geometry, and keyboard input, but an isolated
system directory containing only its selected BIOS. The session and screenshots, save states, replay
files, logs, and manifest remain under `/tmp`.

```sh
tools/gamate-three-bios-diff.py \
  path/to/Cube-Up.bin \
  --core build/superwhizkid_libretro.so \
  --bios-dir path/to/local/gamate \
  --swk-bios build-bios/gamate_bios_swk.bin \
  --record-replay
```

The terminal interface broadcasts arrows, Enter/Escape, and Z/X/A/S/Q/W to all three instances.
Uppercase `P` pauses, `U` resumes, `V` frame-advances, `R` resets, `T` screenshots, `S` captures a
paused save-state/screenshot snapshot, and `Q` quits. Snapshot report hashes and pairwise divergence
flags are written to `snapshots.tsv`; state and screenshot files remain in the per-BIOS session
directories. Interactive window broadcast requires `xdotool`.

An existing Replay-Event `.bsv` file can be replayed in all three instances without key broadcasting:

```sh
tools/gamate-three-bios-diff.py \
  path/to/Cube-Up.bin \
  --core build/superwhizkid_libretro.so \
  --bios-dir path/to/local/gamate \
  --swk-bios build-bios/gamate_bios_swk.bin \
  --replay path/to/inputs.bsv
```

Both modes retain the ROM and BIOS inputs read-only. No commercial payload, BIOS bytes, or ROM bytes
are copied into the repository or included in the report. Replay and snapshot files are diagnostic
artifacts under the local temporary session only.

For unattended frame-by-frame comparison, `gamatebioscompare` runs UMC, Bit, and SWK together and
reports transitions in video/VRAM equality plus summary counts for RAM, CPU, hardware registers, and
activity. It excludes audio samples, AY oscillator/envelope phase, sample phase, and absolute master
clock from equality. The built-in `controller_cycle` is the standard schedule used by the BIOS-call
campaign tool.

```sh
build/gamatebioscompare path/to/cartridge.bin \
  path/to/gamate_bios_umc.bin path/to/gamate_bios_bit.bin \
  build/gamate_bios_swk.bin no_input 1000

build/gamatebioscompare path/to/cartridge.bin \
  path/to/gamate_bios_umc.bin path/to/gamate_bios_bit.bin \
  build/gamate_bios_swk.bin controller_cycle 1000
```

Hashes are derived diagnostics, not retained content. Strict RAM/CPU equality is intentionally
reported but is not by itself a compatibility verdict: independently authored firmware uses
different resident code and scratch, and even the authentic revisions can occupy different
instruction boundaries while presenting the same settled frame.

`gamatebioscalls` reports completed-service clocks relative to `$6020`, entry wait/timer state, and
the final two boot IRQ boundaries. Setting `GAMATEBIOSCALLS_BOOT_IRQ_REPORT` to a temporary output
path additionally writes the full boot IRQ index, master clock, and interrupted PC sequence. This
report contains derived execution metadata only and should remain under temporary storage.

The frontend displays an experimental-BIOS notice when SWK is loaded, including through fallback.
It does not detect the prototype's unsupported-service traps, which can leave the game halted.
This integration enables testing; it is not a compatibility claim.

An earlier interactive check reached only Cube Up's title and setup screens. Starting a game halted
in the `$F036` unsupported trap because seven gameplay slots were missing. Those slots are now
implemented, and automated runs reach and continue gameplay. A follow-up RetroArch session started
play successfully and continued for 12 minutes 36 seconds; user-observed gameplay, score digits and
piece behavior appeared good.

## Implemented subset

- Reset performs the documented serial protection exchange, checks the exact cartridge identity
  field and the `$7000-$7FFF` checksum, then constructs the tested RAM policy, clears VRAM,
  establishes a known silent AY state, initializes LCD state and enters at `$6020`. Controlled
  accepted-cartridge boots under both authentic BIOS revisions produced no AY-register writes and
  reached entry with every AY register zero. SWK nevertheless writes zero to all 16 registers as a
  compatibility policy rather than relying on an assumed physical or emulated power-on state. This
  is deliberately defensive initialization, not a claim that the authentic firmware performs the
  writes. The reset path includes measured timing padding; it does not reproduce the authentic
  startup graphics or exact hardware, LCD, AY, or audio-sample phase.
- The periodic IRQ handler increments the `$00B` wait counter and the big-endian `$00E-$011`
  counter, calling `$6026` when `$00C` is nonzero. Its register and callback behavior is tested
  with a synthetic cartridge; broader interrupt interference remains unverified.
- The NMI wrapper reads the completed UART receive byte from `$4800` into RAM `$00A`, then
  conditionally calls `$6023` when `$000C` is enabled. Synthetic tests cover enabled/disabled
  dispatch and two received-byte values. Callback register clobber, nested interrupts, live
  Netpacket traffic and physical timing remain unvalidated.
- The eighteen Cube Up and general service slots observed in title and gameplay runs have initial
  implementations:
  - `$F000`: fixed bitmap destination.
  - `$F003`: eight-IRQ wait.
  - `$F006`: five-IRQ-threshold counter wait.
  - `$F009`: IRQ wait.
  - `$F00C`: two-plane clear.
  - `$F00F`: fixed plane-0 rectangle clear.
  - `$F012`: glyph run.
  - `$F015`: two-plane bitmap copy.
  - `$F018`: pair-tile stream.
  - `$F01B`: row-run stream.
  - `$F01E`: two-pass tile stream.
  - `$F021`: plane-0 literal row stream.
  - `$F024`: record initialization.
  - `$F027`: object-record compositor.
  - `$F02A`: plane-0 rectangle fill.
  - `$F02D`: plane-1 rectangle fill.
  - `$F030`: random-number step.
  - `$F033`: decimal digit formatting.

  `$F000` writes a deliberately **blank, independently authored placeholder** rather than the
  authentic asset. The other services implement their documented ordinary data effects, not their
  exact instruction or event timings. Their scratch use, stack layout and arbitrary interrupt
  interactions are not claimed to be equivalent. Decimal-mode calls, side-effectful or aliased
  sources, and unvisited game paths are not generally validated. `$F027` clears decimal mode
  internally and does not model decimal-mode entry.
- All other slots enter the explicit `$F036` unsupported trap.
  Link NMI is implemented independently below. Protection, identity,
  and checksum failures enter distinct traps at `$F039`, `$F03C`, and `$F03F`, respectively.
  Link reception and BRK-specific behavior have initial implementations with the synthetic
  validation boundaries recorded below. Live link traffic, nested or reentrant callbacks, and
  physical timing remain unvalidated. Standalone Cube Up has received a successful interactive SWK
  run, but this is not a complete playthrough or a hardware-validation result.

### Remaining implementation deficiencies

This table tracks unresolved replacement-firmware work separately from the timing tracker. Status
is "Open", "In progress", "Partially complete", or "Cleared".

| # | Deficiency | Status | Current boundary |
| --- | --- | --- | --- |
| 1 | UART receive NMI and `$6023` cartridge callback dispatch | Cleared | Emulator-level implementation reads `$4800` into RAM `$00A`, dispatches direct or absolute-JMP `$6023` stubs only when `$000C` is enabled, restores A, retains callback-modified X/Y, resumes partial receive-byte state, and covers all 64 P combinations and 256 S values in synthetic tests. Live Netpacket timing, callback reentrancy, nested IRQ/NMI and physical timing remain outside the emulator-level completion claim. |
| 2 | BRK-specific cartridge and interrupt behavior | Cleared | An independently authored private-cartridge BRK callback matrix passed 65,536 cases under UMC, Bit, and SWK: 64 P combinations, 256 S values, callback enabled/disabled, and direct/absolute-JMP `$6026` forms. It confirms the IRQ vector, padding-byte PC, B/I/U stack status, RTI register restoration, callback dispatch, and no hardware-IRQ diagnostic count. Physical BRK/timer side effects and arbitrary callback reentrancy remain outside this completion boundary. |
| 3 | Interrupt interference and callback aliasing | Partially complete | Bounded callback matrices cover the 308-clock enabled IRQ wrapper, `$6023` direct/absolute-JMP dispatch across 64 status combinations and 256 stack entries, 1,280 `$F018` live-status cases, and controlled `$F027` live LCD-control, graphics-pointer and record mutations. Arbitrary RAM/LCD/stream/scratch mutation, callback reentrancy, nested IRQ/NMI and physical timing remain open. |
| 4 | Decimal-mode and aliased-source edges | Open | D-set behavior and mutable I/O/scratch/stack aliases are outside most validated ordinary contracts. |
| 5 | Save/reset/NMI and in-flight UART lifecycle | Cleared | Exact-size save/load and failed-load immutability are tested; reset clears transmit/receive UART state and pending NMI. SWK synthetic coverage saves and restores partial receive bytes and execution paused inside a direct `$6023` callback, then completes the callback without replay or lost receive state. Live Netpacket queue/timing, arbitrary nested callback delivery, and physical UART edge timing remain outside this emulator-level boundary. |
| 6 | Authentic startup presentation and boot phase | Open | Reset performs protection, identity and checksum checks and enters `$6020`, but does not reproduce the authentic startup graphics or hardware/audio/frame phase. |
| 7 | Broad cartridge and interactive hardware validation | In progress | A 62-cartridge SWK sweep now reaches and runs every title for 100 post-entry frames without an unsupported-service trap. Fifty-nine produce nonblank output. Famous 7, One Million Whys, and QuizFighter execute normally but retain SWK's blank startup VRAM; their authentic runs retain a shared nonblank BIOS presentation. Longer input-driven runs, 4-in-1 selection, network link, save-state campaigns, and complete playthroughs remain incomplete. |

The chosen low-RAM initialization is a compatibility policy, not measured physical power-on state.
The AY clear follows the same policy: it guarantees the observed silent, all-zero cartridge-entry
register state, but exact oscillator, noise, envelope, and audio-sample phase is intentionally part
of the unresolved boot-phase work. No observed BIOS service generates sound; AY changes during
interrupt-spanning service calls can come from the cartridge's `$6026` callback rather than the
service itself.
The common entry contract and its uncertainty are described in
[`BIOS_REPLACEMENT_ANALYSIS.md`](BIOS_REPLACEMENT_ANALYSIS.md); service contracts and their
limitations are in [`BIOS_RUNTIME_API_ANALYSIS.md`](BIOS_RUNTIME_API_ANALYSIS.md).

## Validation and limits

The synthetic test suite checks successful and rejected boots, reset, dirty initial VRAM, IRQ
counter carry, callback gating and register preservation, unsupported traps, IRQ waits, and the
eighteen service implementations. It exercises all 256 glyph selectors with both incoming overflow
states, all ordered selector pairs, a 256-tile run, wrapped stacks and streams, both LCD-clear modes,
and rectangle boundaries for both planes. The newer cases cover:

- Entry from deliberately nonzero AY registers, verifying that SWK writes every AY register once
  and reaches the documented all-zero silent state rather than relying on emulator reset contents.
- The short wait and the five-IRQ-threshold counter wait.
- The fixed plane-0 `$F00F` 775-byte rectangle, with exact timing and scratch/register behavior.
- `$F015` two-plane bitmap copies in 1×8, 2×8, 3×8, 4×8 and source-page-crossing shapes.
- `$F021` literal row streams, escapes, terminating `$FE`, row clearing and register/status behavior.
- The random step.
- Digit formatting.
- Opaque and transparent pair streams.
- Row runs.
- `$F027`: an all-terminator table, plus large-redraw, small-redraw-plus-object and large-object
  cases. These are compared against reference models derived from the documented contract.

Mutation checks confirmed that removing the compositor mask, or changing the row-run base, fails
the suite.
The synthetic cartridge and firmware are purpose-written and contain no commercial images.

Four 1,000-frame post-entry runs of standalone Cube Up were compared with the same runs under each
authentic BIOS: no input, long Start, menu actions, and the controller cycle defined in the runtime
analysis. The prototype reached the same per-slot call counts in every campaign, with no detected
unsupported trap or NMI. Frame numbers, execution timing, PCs, RAM and audio hashes differ. In the
three input-driven runs, the frame-1,000 video and final VRAM hashes matched both authentic BIOSes;
the unattended title-screen hashes differed. Hash equality at one endpoint does not imply matching
intermediate frames, audio, timing, complete game state, or successful interactive play. None of
these campaigns started a game, so they exercised only the title and setup flow.

A separate 100-post-entry-frame SWK sweep covered all 62 catalogued cartridges. Every case reached
`$6020`, ran without an unsupported-service trap, and retained balanced BIOS calls. Fifty-nine cases
produced nonblank output. Famous 7, One Million Whys, and QuizFighter remained blank while continuing
to execute cartridge code, periodic callbacks, `$F024`, and `$F003`. Equivalent UMC BIOS runs were
nonblank from the first post-entry frame and converged on the same video and VRAM hashes across all
three titles. Their observed cartridge paths did not call a BIOS drawing service during the window;
they retain the BIOS startup presentation instead. SWK therefore needs independently authored
startup artwork for visual compatibility with this software family. This result does not authorize
copying authentic startup pixels and does not establish behavior beyond the 100-frame no-input
window.

For the first observed `$F01E`, `$F012`, and `$F02A` calls, controlled IRQ-masked probes used
the same VRAM fill and compared output registers/status, final VRAM hash and address, and LCD/VRAM
write counts against both BIOS revisions. Those properties matched, while their respective
prototype/authentic durations were 314,334/324,556, 3,218/2,300, and 1,532/1,540 master clocks.
The probe covered one call context per service, not every possible call.

The gameplay services were then compared against the existing authentic-call checkers and
contract models. The table below distinguishes checked service and callback timing from
non-timing behavior.

### Runtime callback and timing tracker

This table tracks emulator-observation timing status. "Exact" means a synthetic or controlled
probe matched the documented/authentic value in the listed scope. "Partial" means ordinary
geometry or register behavior is established but timing still varies, spans callbacks, or lacks
broad coverage. "Unknown" means exact elapsed clocks or all interrupt/callback contexts are not
measured or modeled. These labels are not claims of physical Gamate timing.

| Area | Timing status | Remaining issue |
| --- | --- | --- |
| Reset and `$6020` entry | Exact Brick Blaster UMC clock/IRQ phase; broader phase partial | SWK uses repeated measured waits and an explicit pending-final-IRQ release. Brick Blaster SWK and UMC enter at master clock `30,239,372`, 218 clocks after their final boot IRQ; Bit enters at `30,239,430` with the same phase. Startup presentation, AY/audio phase, physical timing, and broad cartridge-specific timing remain unresolved. |
| Periodic IRQ wrapper and `$6026` callback | Exact for the observed enabled-callback cost | Counter carry and callback gating are synthetic-tested. The wrapper adds the measured 308 master clocks per enabled callback IRQ, making Brick Blaster's observed `$F009` and `$F00C` boundaries exact. Arbitrary callback work, physical timing, nested interrupts, stack bus timing, and other live phases remain open. |
| Link NMI and `$6023` callback | Exact synthetic timing; live timing unknown | Disabled, direct, and absolute-JMP synthetic forms measured 66, 110, and 116 master clocks respectively at instruction-granular emulator boundaries. The 64 P/256 S matrix and partial receive-state save/load pass. Live UART/Netpacket edges, callback reentrancy, nested IRQ/NMI and physical timing remain open. |
| `$F000` fixed bitmap placeholder | Partially complete | The independently authored blank placeholder matches the measured geometry, write counts, final LCD address, return state, and 3,278-master-clock uninterrupted duration. It does not reproduce the authentic asset or claim matching intermediate event timing and interrupt interference. |
| `$F003` eight-IRQ wait | Exact service contract | A shared 256-value matrix verifies the 42-clock ready path, `8-n` IRQ count, return state, and lack of direct LCD/VRAM effects. IRQ phase and callback elapsed time are external to the service; callback-modified X is intentionally observable. |
| `$F006` counter wait | Exact service contract | The same matrix verifies the 42-clock ready path, `5-n` IRQ count, return state, and lack of direct LCD/VRAM effects. IRQ phase and callback elapsed time remain caller/hardware context. |
| `$F009` long wait | Exact isolated contract; live polling phase partial | The shared matrix verifies the 42-clock ready path, `24-n` IRQ count, return state, and lack of direct LCD/VRAM effects. A one-IRQ callback test confirms callback-modified X. After the `$F012` correction, Brick Blaster's first wait matches UMC, but a later wait returns six clocks late. |
| `$F00C` two-plane clear | Exact uninterrupted and observed interrupt-spanning duration | The ordered 12,800 VRAM writes, 13,602 LCD writes, registers, scratch, LCD state, and 247,326-master-clock duration match the controlled contract for both ordinary and row-increment control modes. Brick Blaster's seven- and eight-IRQ call durations also match UMC; the later call now enters six clocks late. Mid-call mutation and exact individual event timestamps remain open. |
| `$F00F` fixed plane-0 clear | Exact for the controlled contract | Synthetic 775-byte VRAM, 829-LCD-write and 15,930-master-clock results agree; broader interrupt and side-effectful contexts are not claimed. NOP padding is an implementation convenience, not a timing substitute. |
| `$F012` glyph run | Exact tested uninterrupted duration; partial event timing | Selector costs, glyph and descriptor page crossings, tested widths and Brick Blaster's first live call match the authentic elapsed-clock formula. X, Y, V/I/D, A and glyph output remain compatible; N/Z/C are deliberately not reproduced under the bounded liveness policy above. Individual LCD-write times and broader interrupt/callback cases remain open. |
| `$F015` two-plane bitmap copy | Exact ordinary and encoded 256-row shapes; broader wraps partial | Geometry, LCD writes, X, Y, V/I/D and page-crossing reads match. Brick Blaster's four calls, including one interrupt-spanning call, are exact. The isolated 1x256, 2x256, 3x256 and 4x256 shapes take 19,822, 39,410, 58,998 and 78,586 clocks under UMC, Bit and SWK; the 3-column `$60FE` crossing case also matches. A dedicated path removes the old 8-clock-per-plane zero-row wrap surcharge. The earlier 7,245-call corpus has not been rerun with this path, and nonzero dimensions that reach a 256-byte wrap through repeated short rows remain unclassified. A, N/Z/C and audited scratch/pointer outputs are intentionally not reproduced. |
| `$F018` pair stream | Exact in the controlled formula and replay scope | The rewritten wrapper has zero clock delta across 1,373 boundary/layout cases, 1,280 live-status cases and 131,072 binary/decimal flag cases. The prototype checks 4,172 clocks for its combined stream and 876 for its transparent-only stream. Brick Blaster's 18-row/83-pair call has 125 opaque columns and 944 indexed tile crossings; masked and live replay match the independent model with zero duration, ordered-access or final-state mismatch. Arbitrary callback mutation, NMI and out-of-corpus aliased streams remain open. |
| `$F01B` row-run stream | Exact in tested contexts | Every LCD write in Brick Blaster's first call lands on the authentic master clock, and the duration, ports, registers, status, RAM and peripherals match. This holds across the corpus campaign (masked and live) and 1,200 randomized synthetic cases covering escapes, zero counts, page crossings and wraps in RAM and ROM, `$015` classes, D-set entry and random registers. |
| `$F01E` tile-literal stream | Partial | A sampled context was 314,334 prototype clocks versus 324,556 authentic clocks; exact timing and broad stream variation remain open. |
| `$F021` row-literal stream | Exact for the executable contract | All 406 authentic corpus calls and 450 synthetic cases matched the independent model, including exact uninterrupted timing and handler-time-only additions in 280 interrupt-spanning replays. Mutable aliases, nonterminating streams and handlers that alter service inputs remain outside the contract. |
| `$F024` record initialization | Exact for the controlled contract | Synthetic D-clear record initialization matches 824 master clocks, 32 `$FF` writes, register/status and no peripheral effects. D-set, later callback and interrupt-spanning contexts remain open. |
| `$F027` sprite/background compositor | Exact for measured masked replay matrices | Synthetic tests require exact duration for both object sizes at shifts 0-7, selector boundary groups, redraws and mixed records. Masked authentic-snapshot replays are exact for all 142 no-input and 195 controller-cycle Brick Blaster calls per BIOS and all 141 Cube Up calls per BIOS. Prior absolute residual sums of 352 and 266 clocks for the two Brick Blaster schedules are now zero. Pixels, final VRAM, IRQ counts, ordered LCD values and compared non-stack state match in those replays. Event order, stack/scratch footprint, callbacks, NMI, aliases and decimal mode remain open. |
| `$F02A` plane-0 rectangle fill | Exact uninterrupted timing | Ordinary and zero-derived synthetic shapes now follow `126 + 58*c + 18*c*r`; tested 1×1, 2×3, 256×1, and 1×256 cases take 202, 350, 19,582, and 4,792 master clocks. Interrupt-spanning timing remains open. |
| `$F02D` plane-1 rectangle fill | Partial | Ordinary synthetic timing is `120 + 58*c + 18*c*r`, and direct 256×1/1×256 checks measure 19,574/4,784 clocks. The 1×1 authentic residual remains 196 versus 194 in the replacement, and broad IRQ combinations remain open. |
| `$F030` pseudorandom step | Exact uninterrupted timing | The state transition and register/status contract match the exhaustive checker; SWK now takes 174 master clocks for every tested nonzero input and 188 for zero, matching both authentic revisions. Interrupt interleaving, reentrancy, and callback-alias timing remain open. |
| `$F033` digit formatter | Exact for the documented formula | The full 526,848-call matrix matched the authentic formula. Y=`$FF` adds 2 NOP (8 master clocks); ordinary Y adds 3 NOP (12 master clocks). Stack-slot and interrupt-spanning timing remain outside the ordinary matrix. |

The prototype has intentionally not padded most services except `$F00F`'s controlled ready path.
NOP padding is not itself proof of exact timing and can shift IRQ or NMI boundaries if applied
without a measured formula and call-context review.

| Service | Corpus or input set | Result (non-timing properties) |
| --- | --- | --- |
| `$F027` | 141 Cube Up gameplay calls | All matched: pixels, VRAM access sequence, registers, RAM, peripherals, LCD sequence and cartridge reads |
| `$F018` | Gameplay corpus; 1,373 selftest, 1,280 open-bus and 131,072 flag cases | All matched |
| `$F01B` | Gameplay corpus; 772 synthetic cases covering offsets, flags, escapes and wraps | All matched |
| `$F033` | 526,848 input combinations | All matched |
| `$F030` | 138,688 calls | All matched |

The `$F030` and `$F033` comparisons used temporary copies of the checkers with timing and
stack-slot checks removed.

The historical Brick Blaster frame matrices, rejected timing experiments, and prior 1,600-frame and 8,000-frame runs are recorded in [OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md](OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md). This document keeps only the build interface, current replacement status, and runtime callback/timing tracker.
