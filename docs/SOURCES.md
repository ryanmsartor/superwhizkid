# Gamate implementation sources

This file records the sources used while developing superwhizkid, what each source was
used for, and important disagreements between them. It should be updated whenever a new source
influences implementation or tests.

External hardware, implementation, frontend, build, audio, compatibility, and CPU references are
followed by local cartridge and BIOS analysis, emulator validation, and performance experiments.
Local hardware-behavior results are emulator observations unless identified as physical measurements.

The emulator is an original C implementation for this project. Emulator source is used to
cross-check observations and identify test cases, not as source text to translate. Primary hardware
measurements take precedence where they conflict with an emulator.

## Neo6502 frontend research

### Olimex Neo6502 hardware design

- URL: <https://github.com/OLIMEX/Neo6502/tree/94dbd1c4bbf4ad6cc79a259927c8a539d39c3cde>;
  manufacturer repository revision `94dbd1c4bbf4ad6cc79a259927c8a539d39c3cde`.
- Status: manufacturer KiCad/PDF design files for the current B1 board, with the B-to-B1 change
  documented separately. No physical board measurement.
- Used for: selecting revision B as the target and recording the W65C02/RP2040 routing, 74LVC245
  multiplexing, `PHI2` and `R/W`, switchable reset/IRQ/NMI GPIOs, exposed bus signals, flash capacity,
  HDMI pin use, and UF2 programming procedure.
- Impact and limitations: set the hardware baseline and identified that `SYNC`, `VPB`, `MLB`,
  `SOB`, `BE`, and `RDY` are not directly sampled by an RP2040 GPIO. B1's HDMI protection diode
  is not present on the target B board. The schematic does not measure electrical timing, service
  deadlines, interrupt boundaries, or CPU behavior.

### Raspberry Pi RP2040 datasheet

- URL: <https://pip-assets.raspberrypi.com/categories/814-rp2040/documents/RP-008371-DS-1-rp2040-datasheet.pdf>.
- Status: manufacturer datasheet.
- Used for: the RP2040's 264 KiB on-chip SRAM capacity used in the Neo6502 firmware feasibility
  inventory.
- Impact and limitations: constrains the resident-memory budget; it does not establish firmware
  deadlines, external-storage latency, or the amount of SRAM left after display and firmware use.

### Neo6502 firmware, Paul Robson and contributors

- URL: <https://github.com/paulscottrobson/neo6502-firmware>; reviewed fork revision
  `a0bc7c959244145f87283a7665767d4d215406a9` in `third_party/neo6502-firmware`.
- Status: independent board firmware implementation, not a physical measurement.
- Used for: identifying the PIO bus signal mapping, FIFO protocol, clock generation, CPU service
  loop, and reset/interrupt GPIO definitions for the Neo6502 frontend feasibility plan.
- Impact and limitations: informed the bus study in `docs/NEO6502_FIRMWARE_PLAN.md` and its host
  adapter validation scope. Actual board wiring, interrupt recognition, timing, and deadline
  behavior remain unverified on hardware. Source was consulted for comparison and planning;
  implementation code was not copied into superwhizkid. See `docs/NEO6502_FIRMWARE_LICENSING.md`
  for the separate licensing review.

### TinyUSB 0.21.0 USB host and mass-storage implementation

- URL: <https://github.com/hathach/tinyusb/tree/dae3f9a366bfcddbf9dcf1b48d7500286a849539/src>;
  Ha Thach and TinyUSB contributors, pinned by the Neo6502 firmware fork.
- Status: USB stack implementation, not a physical board measurement.
- Used for: checking host initialization, event polling, and mass-storage detection while
  investigating the revision-B probe's five-beep trace-save failure.
- Impact and limitations: the probe reports host initialization and whether an MSC device is
  mounted when FAT mounting times out. Its device scan is bounded by `CFG_TUH_DEVICE_MAX`, matching
  the MSC driver's per-device array; hub-only addresses are excluded. Inspection confirms that
  event-ready polling includes expired enumeration delays, so no polling change was justified.
  This does not establish physical drive compatibility or identify the user's underlying failure.
  Source was consulted for API behavior and comparison; implementation code was not copied.

### Local revision-B Neo6502 probe capture (2027-01-01)

- Origin: the user-supplied `SWK-NEO6502-TRACE.TXT` from the physical board's USB flash drive,
  compared with the cached `neo6502-cpu-reference` executable and the purpose-written probe program.
- Status: physical-board bus observations through the RP2040 PIO capture path, plus an independent
  software CPU reference; no external timing instrument.
- Used for: validating successful USB trace output, entry/count/completion integrity, and selected
  physical-versus-software instruction bus differences.
- Impact: records 57 accesses with no overflow and the completion write, two reads rather than an
  old-value write during zero-page INC, differing page-crossing dummy addresses, and non-wrapping
  indirect JMP pointer fetches. Details are in `docs/NEO6502_FIRMWARE_PLAN.md`.
- Limitations: one successful run does not explain the preceding save failure or establish drive
  compatibility, clock rate, register/flag results, interrupts, or sustained service margin.
  Reference cases have separate initial conditions; no whole-trace equivalence is claimed.
  The external trace was not copied into the repository; only derived observations are retained.

### Local extended Neo6502 probe validation (2027-01-01)

- Origin: the purpose-written shared `system/swk_probe.h` payload and production software CPU,
  executed by `neo6502-cpu-reference --firmware` and its `neo6502-probe` CTest.
- Status: synthetic software validation, not physical hardware measurement.
- Used for: defining reproducible arithmetic snapshots, BRK/IRQ/NMI handlers, explicit interrupt
  trigger/acknowledgement writes, and bounded capture when an interrupt is not delivered.
- Impact: the shared software workload reaches completion in 505 bus accesses, records five
  completed result blocks, preserves handler return state, and passes disconnected IRQ/NMI tests.
  The firmware uses GPIO 25/27 from the existing manufacturer routing baseline, held low between
  trigger and handler acknowledgement; no host-time pulse or vector-read inference is used.
- Limitations: software sampling does not establish the physical interrupt-entry phase, CPU clock
  rate, repeated USB reliability, or W65C02 result/flag equivalence. A subsequent physical capture
  is recorded below. No external implementation code or commercial firmware was copied.

### Local extended revision-B physical capture (2027-01-01)

- Origin: the user-supplied version-2 `SWK-NEO6502-TRACE.TXT` and the existing shared-workload
  software reference; the original file remains external.
- Status: physical-board observations through RP2040 PIO, not independent pin-edge measurements.
- Used for: checking extended capture integrity, arithmetic snapshots, interrupt stack frames,
  trigger/acknowledgement ordering, and handler returns.
- Impact: all five result blocks finish in 541 accesses on boot 1 and 540 on boots 2 and 3, with
  no overflow and identical result records. Boots 2 and 3 have one fewer leading startup read;
  their normalized 521-access workload traces also have identical SHA-256 digests. Decimal ADC differs
  from the NMOS-like software reference in N/Z; the tested SBC agrees. Physical BRK/IRQ/NMI clear
  D on entry. IRQ/NMI enter after one intervening LDA, explaining their changed A/status and
  return PCs; both return successfully, and NMI is delivered with I set.
- Limitations: the planned three-boot check passes for this board, drive, and workload, not general
  USB reliability, wider arithmetic compatibility, clock rate, or exact interrupt timing.
  FIFO observation precedes line assertion,
  so the entry delay is not attributed solely to the CPU. No emulator compatibility policy or
  hardware compensation was changed. Details are in `docs/NEO6502_FIRMWARE_PLAN.md`.

### RP2040 linked-memory and sustained-probe preparation (2027-01-01)

- Origin: the built USB/SD probe ELFs, normal core headers compiled for Cortex-M0+, the local
  `neo6502-memory-report.sh` tool, and the shared synthetic stress payload.
- Status: compiler/linker measurements and software validation, not physical sustained timing.
- Used for: checking the resident-memory budget before linking Gamate hardware and defining a
  repeated read/write test with data verification and timer-derived throughput.
- Impact: the current USB image has an 180,324-byte static main-SRAM span and an 81,820-byte
  unallocated span. Normal ARM machine state is 110,384 bytes; replacing the existing flat CPU
  buffer/trace and adding a 32 KiB ROM leaves only 8,300 nominal bytes before runtime allocations.
  This rules out a naive additive port and requires a deliberate storage/layout design.
  The software stress workload completes 4,096 verified writes without errors.
- Limitations: link-time headroom is not measured free heap, and the prospective replacement
  layout has not been implemented. A subsequent physical stress result is recorded below;
  it excludes Gamate hardware work and active USB polling/writing. No commercial bytes were used.

### Neo6502 PIO and Pico SDK timing/linker APIs

- Origins: the fork's `core/firmware/sources/system/sm0_memory_emulation_with_clock.pio`;
  Pico SDK revision `079c6f39023649b154152db30f1d781e884879bc`,
  <https://github.com/raspberrypi/pico-sdk/tree/079c6f39023649b154152db30f1d781e884879bc/src>.
- Status: independent firmware implementation and SDK source, not measured electrical timing.
- Used for: counting the existing PIO read/write paths, reading the actual divider and FIFO-stall
  flags, and interpreting RP2040 main-SRAM/scratch-stack linker bounds.
- Impact: nominal timing uses 24 PIO clocks per read and 25 per write. Runtime stall snapshots
  report affected 4,096-transaction blocks, not individual stall counts or durations. Main-SRAM
  headroom excludes the scratch-stack region and is not treated as available runtime heap.
- Limitations: timer-derived throughput includes service/instrumentation stalls; it does not
  measure PHI2 duty cycle or exact pin-edge latency. Source was consulted for API behavior and
  timing comparison; implementation code was not copied.

### First physical sustained Neo6502 bus/DVI test (2027-01-01)

- Origin: the user-supplied version-3 `SWK-NEO6502-TRACE.TXT`; only derived results are retained.
- Status: physical-board serviced-access counters and RP2040 timer/FIFO diagnostics, not external
  PHI2 or pin-edge measurement.
- Used for: checking sustained data integrity and the exact 2,216,500-access/s target with DVI
  active, separating the modeled PIO sequence time from observed elapsed time.
- Impact: 47,976,448 accesses over 30,001,106 us, with 4,679,736 checked writes, no errors/timeouts,
  and 1,800 DVI frames. The 1,599,155 Hz reported rate is 27.852% below target. Weighted nominal
  PIO timing predicts about 2,207,024 Hz, so the 25-clock write path is not the main explanation.
  TX starvation is observed in all 11,713 sampled blocks; RX-full stalls are not observed.
  The current service loop has not passed the target-rate feasibility gate.
- Limitations: the 8,263,029 us beyond nominal is not directly measured stall time. Checked
  instrumentation, handshake, DVI contention, and interrupt costs are not yet isolated.
  DVI counter progress does not establish correct pixels or worst-case latency, and Gamate hardware
  work/USB polling are excluded. No emulation timing or compatibility policy was changed.

### Firmware residency/layout clarification

- Origin: the cartridge-storage proposal, existing `src/core/gamate.h` allocations and
  `src/core/gamate.c` mapper/load/LCD behavior, and
  `third_party/neo6502-firmware/core/firmware/sources/hardware/dvi_320x240x256.cpp`.
- Status: repository inspection and proposed design, not a measured optimized firmware layout.
- Used for: separating address space from backing allocation, full-ROM loading from bank
  residency, and hardware VRAM from output-frame/display storage.
- Impact: the plan specifies single-copy plain cartridges, pinned active 16 KiB bank windows,
  optional bounded recent-bank caching, and potential scanline/packed-shade rendering. Actual
  RAM/VRAM/BIOS storage is 21 KiB; two active banks plus two extra banks add at most 64 KiB.
- Limitations: the current full-ROM loader cannot consume a sparse cache without a storage
  backend. USB cache misses require an explicit measured latency policy, and packed rendering
  must preserve progressive LCD behavior. These savings are proposals; no core, save-state,
  cache implementation, or measured timing result was changed. Source was inspected for
  allocation/scanline contracts; renderer implementation code was not copied.

### Neo6502 four-phase timing-isolation probe (2027-01-01)

- Origins: the purpose-written shared stress workload and version-4 firmware overlay; PicoDVI
  revision `dccd738bfa9af75badcb32acde3e41bd6a3fa30a`, especially `dvi.c`, `dvi.h`, and
  `dvi_serialiser.c`, at
  <https://github.com/Wren6991/PicoDVI/tree/dccd738bfa9af75badcb32acde3e41bd6a3fa30a/software/libdvi>;
  Pico SDK revision `079c6f39023649b154152db30f1d781e884879bc`, `hardware/dma.h`, at
  <https://github.com/raspberrypi/pico-sdk/tree/079c6f39023649b154152db30f1d781e884879bc/src/rp2_common/hardware_dma>.
- Status: API/control-flow inspection, compiled firmware, and software workload validation;
  the first physical version-4 measurement is recorded below.
- Used for: comparing checked/lean servicing with DVI on/off without changing the PIO sequence,
  divider, system clock, or synthetic CPU workload.
- Impact: the probe wraps the core-1 encoder entry point to install an orderly stop callback.
  Inspection places the callback after queue operations have released their locks. The callback
  disables interrupts, stops DVI control/data DMA and serialisation, confirms inactivity, and parks
  core 1; HDMI stays off until reboot. Per-phase reset/warmup and final-memory checks keep the
  workload repeatable and distinguish lean snapshot checks from full per-write verification.
  Probe status/save diagnostics also go to UART so they remain observable with HDMI off.
  Final USB link-time static/unallocated main-SRAM spans are 181,800/80,344 bytes.
- Limitations: allocations remain resident; this is not an optimized memory-layout measurement.
  Stop failures skip off phases rather than mislabeling a DVI-on run. Software tests cannot prove
  physical reset/DVI-stop behavior or response deadlines; final-memory checking can miss transient
  faults. External source was consulted for API/control-flow contracts; implementation code was
  not copied.

### First physical Neo6502 four-phase timing result (2027-01-01)

- Origin: the supplied version-4 `SWK-NEO6502-TRACE.TXT`, read directly from the external USB drive.
- Status: physical-board access counters, timer/FIFO diagnostics, DVI frame progress, and software
  arithmetic/integrity validation; no independent PHI2 or pin-edge measurement.
- Used for: separating per-write checking and ongoing DVI activity from the remaining bus-service
  deficit under the same synthetic workload, system clock, and divider.
- Impact: all four 30-second phases complete without warmup failure or I/O timeout. Reported rates
  are 1,658,752/1,858,528 Hz with DVI on and 1,691,721/1,849,034 Hz with DVI off (checked/lean).
  Checked phases verify every write without errors; all four final-memory checks pass, while lean
  phases correctly report `verified=0`. DVI-stop acknowledgement is present and off-phase frame
  progress is zero. The 521-access normalized initial workload matches the earlier physical hash.
  Lean servicing gains 9.299-12.044%, but DVI-off changes are only +1.988% checked and -0.511% lean.
  The fastest phase remains 16.150% below target, so the next investigation targets bus servicing,
  the PIO response window, and possible interrupt overhead rather than treating DVI as the main cost.
- Limitations: one sequential four-phase run does not establish repeatability or a negative DVI
  cost. TX starvation occurs in every sampled block but does not quantify stall duration. Snapshot
  checks can miss transient errors, and Gamate hardware/storage work remains excluded. Only derived
  results are retained; the raw trace remains external.

### Neo6502 dedicated SRAM bus-loop experiment (2027-01-01)

- Origins: the locally built version-4 ARM ELF/disassembly and version-5 firmware overlay;
  Pico SDK revision `079c6f39023649b154152db30f1d781e884879bc`, `hardware/pio.h`, at
  <https://github.com/raspberrypi/pico-sdk/blob/079c6f39023649b154152db30f1d781e884879bc/src/rp2_common/hardware_pio/include/hardware/pio.h>.
- Status: generated-code/API inspection, compiled firmware, and shared synthetic CPU validation;
  the first physical version-5 throughput measurement is recorded below.
- Used for: identifying inlined-loop register context, per-read counter stores, and redundant
  TX-fullness polling, while checking the SDK's direct FIFO-write and `TXOVER` semantics.
- Impact: version 5 uses separate non-inlined SRAM functions and compares baseline servicing
  against direct replies with block-level counters. DVI stays on and interrupts remain enabled.
  The one-outstanding-read protocol provides FIFO room; overflow blocks explicitly reject success.
  Checked phases share the same per-write checker, and partial batches preserve exact totals.
  Linked fast-read code has no TX-fullness poll or per-read phase-counter store.
- Limitations: compiler layout changes also affect the new baseline, and remaining spills,
  polling, or interrupt work may still cost time. Build/software validation does not establish
  physical performance or FIFO correctness. No PIO waveform or nominal-clock policy was changed.
  Source was consulted for API/protocol behavior; external implementation code was not copied.

### First physical Neo6502 dedicated-loop result (2027-01-01)

- Origin: the supplied version-5 `SWK-NEO6502-TRACE.TXT`, read directly from the external drive.
- Status: physical-board serviced-access counters, timer/FIFO diagnostics, and software
  consistency validation; no independent PHI2 or pin-edge measurement.
- Used for: comparing baseline and fast bus servicing, with and without full write checking,
  while keeping DVI, system clock, divider, and the synthetic workload unchanged.
- Impact: baseline checked/lean rates are 1,731,896/1,886,428 Hz; fast lean/checked rates are
  1,997,755/1,961,958 Hz. Fast servicing gains 13.284% checked and 5.901% lean within this image.
  Both checked phases verify all 10,809,382 writes without errors; all four final-memory checks
  pass, with no observed TX overflow, RX-full stalls, warmup failures, or I/O timeouts.
  Initial CPU results and the normalized 521-access workload match earlier physical captures.
  The fast checked path is retained as a correctness reference for further work.
- Limitations: the fastest phase remains 9.869% below target, and TX starvation is observed in
  every sampled block without measuring its duration. One sequential run does not establish
  repeatability, separate the two fast-path changes, or isolate remaining interrupt/PIO costs.
  Lean checks can miss transient errors, and Gamate hardware/cache work remains unmeasured.
  Only derived results are retained; the raw trace remains external.

### Neo6502 bounded feasibility plan and interrupt-isolation probe (2027-01-01)

- Origins: the local version-6 overlay and linked USB/SD ARM images; the fork's
  `common/sources/interface/dispatch.cpp`, `sources/hardware/sound.cpp`,
  `sources/hardware/tick.cpp`, `sources/hardware/dvi_320x240x256.cpp`, and
  `sources/system/sm0_memory_emulation_with_clock.pio`; Pico SDK revision
  `079c6f39023649b154152db30f1d781e884879bc`, `hardware/sync.h` and `hardware/timer.h`,
  <https://github.com/raspberrypi/pico-sdk/tree/079c6f39023649b154152db30f1d781e884879bc/src/rp2_common>.
- Status: source/API and generated-code inspection, compiled firmware, and software validation;
  not physical performance or electrical measurement.
- Used for: broadening the feasibility plan beyond flat-memory optimization, identifying the
  ordinary PWM audio and 50 Hz timer interrupts enabled by startup, and controlling core-0
  interrupt delivery without stopping core-1 DVI or changing the bus waveform.
- Impact: version 6 compares the same fast checked and lean SRAM functions with interrupts
  enabled/masked. The saved prior state is checked, setup failure explicitly rejects success,
  and interrupts are restored after completion or receive timeout before status/file output.
  Elapsed time uses the interrupt-independent hardware timer. Masked phases hold the PWM sample;
  neither Gamate events nor production audio are claimed. Tests cover mode output, setup-failure
  rejection, and retained integrity checks. USB/SD builds and UF2 checks pass; linked inspection
  confirms shared loop instances and interrupt controls. USB static/unallocated main-SRAM spans
  are 181,256/80,888 bytes. A PIO control-flow diagram and a subsequent minimal synthetic Gamate
  peripheral-workload gate are recorded in `NEO6502_FIRMWARE_PLAN.md`.
- Limitations: global masking does not attribute individual ISR costs or remove core-1/DMA
  contention. Recompiled layout differs from version 5, so comparisons must be within the new
  image. The diagram does not establish pin-edge margins; external timing measurements and
  verified CPU/transceiver constraints remain necessary. No physical result, target-rate pass,
  peripheral/cache feasibility, or acceptable production interrupt policy is established.
  External source was consulted for API/control-flow behavior; implementation code was not copied.

### First physical Neo6502 interrupt-isolation result (2027-01-02)

- Origin: the user-supplied version-6 `SWK-NEO6502-TRACE.TXT`, read directly from the external
  USB drive.
- Status: physical-board access counters, timer/FIFO diagnostics, DVI frame progress, and
  software arithmetic/integrity validation; no independent PHI2, pin-edge, or ISR timing
  measurement.
- Used for: comparing the same fast checked/lean SRAM loops with ordinary core-0 interrupts
  enabled or masked while retaining DVI and the existing PIO/divider/workload.
- Impact: all four phases complete without warmup, setup, I/O, or FIFO-overflow failures.
  Enabled checked/lean rates are 1,961,309/1,996,157 Hz; masked checked/lean rates are
  1,986,066/2,020,807 Hz. Masking improves checked throughput by 1.262% and lean throughput
  by 1.235%. The 11,551,715 checked writes have no errors, all final-memory checks pass, and
  every phase advances 1,800 DVI frames. The initial 521-access normalized workload retains
  its previous hash and all CPU results match. The enabled fast results are within 0.080% of
  the corresponding version-5 rates, providing a useful but non-repeatability cross-build check.
- Limitations: this single ordered run does not distinguish PWM audio from timer interrupts,
  remove core-1/DMA contention, or quantify individual stall durations. Global masking is not
  an acceptable production policy. The fastest result remains 8.829% below target with TX
  starvation in every sampled block, so Gamate peripheral and cache work remains unmeasured.
  Only derived results are retained; the raw trace remains external.

### Neo6502 controlled DVI/contention probe (2027-01-02)

- Origins: the local version-7 probe overlay and linked USB/SD images; PicoDVI revision
  `dccd738bfa9af75badcb32acde3e41bd6a3fa30a`, especially `dvi.c`, `dvi.h`, and
  `dvi_serialiser.c`; Pico SDK revision
  `079c6f39023649b154152db30f1d781e884879bc`, `hardware/dma.h`, and the fork's
  DVI `core1_main`/scanline implementation.
- Status: API/control-flow inspection, compiled firmware, and software validation; no physical
  version-7 performance result.
- Used for: comparing the same fast checked/lean bus loop with core-1 DVI active versus
  orderly-stopped while leaving core-0 interrupts and the PIO waveform/divider unchanged.
- Impact: a probe-only linker wrapper hooks PicoDVI's scan-buffer entry, installs a scanline
  callback, then requests an off transition after phase 1. The callback aborts/disables control
  and data DMA, disables the TMDS serialiser, checks PIO/PWM/DMA inactivity, acknowledges
  completion, and parks core 1. Phase 0/1 and phase 3/2 pairs use the same compiled checked
  and lean SRAM loop instances. Stop failure skips the off phases. USB/SD builds, focused
  tests, UF2 validation, and linked-code inspection pass. USB static/unallocated main-SRAM spans
  are 181,880/80,264 bytes.
- Limitations: zero frame progress is insufficient by itself; the header's stop acknowledgement
  and inactivity checks are part of the control. A single physical sequential run still cannot
  establish repeatability or worst-case service margin. The stop operation is destructive until
  reboot and not a production policy. It excludes the electrical read-response deadline and
  does not measure Gamate peripheral/cache workloads. External source was consulted for
  DMA/serialiser/control-flow contracts; implementation code was not copied.

### First physical Neo6502 controlled DVI result (2027-01-02)

- Origin: the user-supplied version-7 `SWK-NEO6502-TRACE.TXT`, read directly from the external
  USB drive.
- Status: physical-board access counters, timer/FIFO diagnostics, DVI frame progress, and an
  explicit DVI inactivity acknowledgement; no independent PHI2, pin-edge, or stall-duration
  measurement.
- Used for: comparing the same fast checked/lean SRAM service loops with DVI active versus
  orderly stopped while core-0 interrupts and the PIO waveform/divider remain unchanged.
- Impact: active checked/lean rates are 1,959,704/1,996,204 Hz; stopped checked/lean rates are
  1,962,177/2,001,135 Hz. Stopping DVI therefore improves checked throughput by 0.126% and
  lean throughput by 0.247%. The two active-DVI rates reproduce their version-6 counterparts
  within 0.082%. Both checked phases verify 11,477,002 writes without error; all final-memory
  checks pass, off phases advance zero frames, and `dvi_stopped=1` confirms DMA/PIO/PWM
  inactivity. The normalized initial workload and all five CPU results match prior captures.
- Limitations: this single run does not establish repeatability or quantify individual TX
  stall durations. The fastest phase remains 9.716% below target with TX starvation in every
  sampled block despite stopped DVI, so core-1 display activity is not the dominant deficit.
  The next useful measurement is the physical read request-to-reply window or a more direct
  ARM service-latency trace; broad interrupt/display masking is not a route to feasibility.
  Gamate peripheral and cartridge-cache work remains unmeasured. Only derived results are
  retained; the raw trace remains external.

## Primary hardware research

### Kevtris, “Gamate Inside”, version 1.00 (2016-06-29)

- Archived URL: <https://web.archive.org/web/20160630141941id_/http://blog.kevtris.org/blogfiles/Gamate%20Inside.txt>
- Original URL (currently unavailable): <http://blog.kevtris.org/blogfiles/Gamate%20Inside.txt>
- Status: reverse-engineering notes based on measurements of physical Gamate hardware.
- Used for:
  - 4.433 MHz crystal, 2.2165 MHz CPU, and the NCR 65CX02 being NMOS-6502-like rather than a 65C02.
  - Physical address map, open-bus behavior, active-low controller layout, and BIOS mirroring.
  - Cartridge unlock protocol (`BIT CORPORATION`, nine writes per byte, `$47` reply), ROM validation
    sequence, common banking, and the distinct 4-in-1 banking scheme.
  - LCD register bit definitions, VRAM addressing, 256×256 backing bitmap, 160×150 viewport,
    200-line Y wrapping, both window modes, and the measured 72,900-crystal-clock frame.
  - AY-compatible register behavior, channel routing, and measured divider behavior.
  - The IRQ interval of 32,768 crystal clocks and UART loading, shifting, receiver-byte/NMI, and
    idle-line behavior.
- Implementation impact: this is the principal behavioral specification for `gamate.c` and its
  tests. It caused corrections to the initial PSG read and IRQ-period implementations.

## Independent implementations used for comparison

### xrip/gamate

- URL: <https://github.com/xrip/gamate>
- Relevant files: `src/main.cpp`, `src/gamate/vdp.cpp`.
- License: repository source identifies its license in-file; `vdp.cpp` is BSD-3-Clause and its
  README says its video renderer was derived from MAME.
- Used for: checking ROM bank write addresses, input bit order, AY clock/routing choices, and how a
  small standalone emulator schedules the periodic IRQ.
- Not used as an independent authority for LCD behavior because its README and source explicitly
  say that portion came from MAME/Kevtris.
- Known limitation: its protection handling is abbreviated and it does not model all bus behavior.

### emulators.org Gamate machine

- Documentation: <https://emulators.org/emulator/gamate/>
- Machine source: <https://emulators.org/emulator/gamate/src/gamate-machine.js>
- Status: independently authored JavaScript machine around the public-domain Fake6502 core, though
  its header says its hardware values were verified against MAME.
- Used for: comparing the clean machine/CPU boundary, side-effect-free debugger reads, basic LCD
  address-port behavior, active-low input, and instruction-driven IRQ accumulation.
- Not treated as authoritative for protection, banking, special Y-window behavior, or exact timing;
  those pieces are absent or simplified.

## Libretro integration references

### SundownerSport, pull request #1

- PR: <https://github.com/ryanmsartor/superwhizkid/pull/1>
- Contributor: SundownerSport.
- Original contributed commits and scope:
  - `fb2fef2`, optional tap latch.
  - `d3ce03d`, optional LCD ghosting filter.
  - `3519f6f`, UMC/Bit BIOS preference.
  - `000eb1c`, optional authentic-BIOS intro skip.
- Authorship: SundownerSport authored the initial implementations of those four options. Ry authored
  the later palette/option integration, moved the tap latch out of machine state, added and expanded
  the synthetic integration tests, made state-load and intro-timeout behavior failure-safe, selected
  the documented option lifecycle/UI wording, and performed the follow-up source documentation.
- Contributor-reported tap observation: the PR description reports that some games defer `$4400`
  polling around the BIOS `$F009` wait (24 IRQs is approximately 0.177 seconds at the measured Gamate
  clock). On Brick Blaster's title screen, SundownerSport reports 76/76 six-frame Start taps accepted
  with the latch enabled versus 17/76 without it. The PR does not include the automation script or a
  fuller trial protocol, so these counts are recorded as contributor-reported rather than independently
  reproduced measurements. Our purpose-written integration firmware independently verifies the latch
  mechanism, missed-between-read case, consumption, option-off behavior, and save/load boundaries.
- Contributor-reported display observation: the PR identifies Brick Blaster clearing and redrawing
  its paddle and ball as the motivation for its persistence filter. Our later 1,338-frame trace
  independently confirmed the paddle's one-frame erase/restore cadence and exact VRAM changes, as
  documented below. Neither the PR nor our trace measures physical-panel response time, so the
  coefficients remain explicitly estimated.
- BIOS options: the PR introduced filename priority and accelerated execution of the real BIOS until
  protected cartridge entry, rather than fabricating post-BIOS state. Follow-up tests independently
  validate both BIOS choices, fallback, `$6020` success, reset/reload lifecycle, and timeout recovery.
- External-source use: PR #1 cites behavioral observations and the existing superwhizkid interfaces;
  it does not cite MAME or another emulator as source for these option implementations. The project
  does not treat the PR's visual coefficients or tap counts as hardware specifications.

### Real-hardware LCD appearance references

- Nintendo Life, “Meet The Gamate, The Handheld Which Tried To Take On The Game Boy And Failed”:
  <https://www.nintendolife.com/news/2014/02/feature_meet_the_gamate_the_handheld_which_tried_to_take_on_the_game_boy_and_failed>
- Neo Fuji Gamate game archive: <https://fuji.12bit.club/gamate/games/>
- Ashens, “Gamate Review”: <https://www.youtube.com/watch?v=aIsKG-pewM0>
- Museum of Obsolete Media, “Bit Corporation Gamate (1990–1995)”:
  <https://obsoletemedia.org/gamate/>
- Used for: choosing a representative olive-green profile for the optional `Gamate LCD` palette.
- Method and limitations: the Nintendo Life/Neo Fuji game images show software on physical Gamate
  screens, but several were made by scanning a paused LCD and have severe green-channel clipping.
  The Ashens video thumbnail provides a less saturated view of an unlit physical screen under room
  lighting. The representative profile therefore follows that screen's olive hue while using the
  gameplay images only to check shade ordering and contrast. It is a visual estimate, not calibrated
  colorimetry: camera white balance, exposure, ambient light, contrast-wheel position, aging, and the
  two reported Gamate panel types all prevent a single photograph-derived palette from being exact.
- Local visual feedback: the user requested a murkier transparent/background shade because the
  existing Gamate LCD palette appeared too yellow. This is a subjective presentation preference, not
  a new hardware measurement.
- Implementation impact: the optional `Gamate LCD` palette uses RGB565 `8C6A/6348/3208/1906`; its
  background is a darker, more yellow-olive panel tone, while progressively driven shades shift
  toward a slightly lighter navy ink. The background's blue channel was raised by one RGB565 step in
  response to the visual feedback above. Additional palettes beyond `Gamate LCD` are presentation
  options included for fun, not representations of the handheld's display. Palette selection only
  maps completed two-bit pixels to output colors and does not change emulated LCD state or timing.

### Contrast presentation control

- Physical context: the real-hardware appearance references above show that screen contrast varies
  with the handheld's contrast wheel, viewing conditions, panel type, and age, but they do not provide
  calibrated shade measurements across wheel positions.
- Implementation impact: the frontend exposes 16 contrast levels from 1 through 16, defaulting to
  8. Level 1 retains one eighth of each ink's distance from the background, and level 8 reproduces
  each selected palette exactly. Levels above 8 move the ink channels toward the selected dark
  endpoint with channel clipping at the format limits. The remaining ink weights for levels 9-16
  are 14/16, 12/16, 10/16, 8/16, 6/16, 4/16, 3/16, and 0, leaving level 15 more visible before
  level 16 reaches the endpoint. The background entry itself is copied byte-for-byte at every level.
  L3 and R3 adjust one level per press and request that the frontend update the visible core-option
  value.
- Limitations: these steps are a useful presentation model, not measurements of the physical wheel's
  electrical or optical response. Contrast affects only frontend color mapping and is excluded from
  machine save states. The D-pad remains available, while the left analog stick maps through a dead
  zone to the same four controller direction bits as an accessibility/default-control convenience.

### Estimated LCD persistence filter

- Physical basis: the Nintendo Life hardware account above reports severe motion blur and at least
  two panel types, while the Museum of Obsolete Media describes the original screen as a green,
  non-backlit monochrome LCD. Neither source provides measured rise/fall response times.
- Local observation: an interactive 1,338-frame Brick Blaster trace captured raw completed pixels,
  VRAM, LCD phase, and cumulative VRAM writes. During gameplay the 120-pixel paddle region at
  `x=64–87, y=132–141` was deliberately absent for one full frame on a repeating nine-frame cadence.
  The same 36 VRAM bytes were explicitly zeroed and restored on the adjacent frames. This establishes
  the redraw artifact being masked; it does not measure the physical panel response. The trace is a
  gitignored local diagnostic trace and contains no ROM or BIOS bytes.
- Model: once per 60.8093 Hz output frame, an internal level moves toward the completed two-bit pixel
  target using `next = level + (target - level) * rate / 256`; a sub-unit final step snaps exactly to
  the target. Darkening rates for levels 1–5 are `256, 248, 240, 224, 208`, leaving respectively
  `0%, 3.125%, 6.25%, 12.5%, 18.75%` of the prior difference per frame. Fading rates are
  `224, 192, 160, 128, 96`, leaving `12.5%, 25%, 37.5%, 50%, 62.5%`.
- Limitations: these coefficients were selected by SundownerSport as useful visual strengths, not
  obtained from a photodiode, high-speed camera, service specification, or calibrated recording.
  The option is therefore presented as `LCD Ghosting`, with its description explicitly identifying
  the response as estimated; its levels describe strength, not milliseconds. It affects only
  frontend RGB output, is excluded from machine save state, snaps
  after a successful state load, and can be disabled for exact raw LCD-controller output.
- Validation: synthetic integration tests check raw-output identity, both response directions,
  convergence to both endpoints, increasing one-frame retention, all five levels, and interpolation
  through every selectable palette.

### Redraw flicker-reduction filter

- Motivation: increasing estimated LCD persistence can reduce Brick Blaster's one-frame erase, but
  eliminating it that way would require retaining nearly all lightening changes and would create long
  trails during ordinary movement. This separate compatibility filter targets the redraw pattern
  rather than claiming to model panel physics.
- Trace replay: the retained 1,338-frame Brick Blaster trace contains 76,673 raw pixel transitions.
  Replaying it through this filter produced 63,636 transitions and held 32,567 candidate lightening
  transitions across 236 frames. It caught every inspected full-paddle erase, including the 120-pixel
  events at frames 1123, 1132, 1141, and 1150. These counts describe this captured play session, not
  the entire software library.
- Additional tuning: the core's own gitignored trace of a user-played Brick Blaster session showed
  that 41 non-background pixels in the title-selection cursor region (raw LCD coordinates x=44-51,
  y=104-111) were repeatedly absent for one or two frames between longer drawn runs. This evidence
  was used only to choose the filter's one- and two-frame lightening-confirmation limits. It did
  not change Gamate machine timing or LCD-controller output. No external emulator implementation
  was consulted for this filter.
- Model: a darker or equal two-bit shade is accepted immediately. A lighter shade becomes pending
  and is accepted only after the same value persists longer than the selected one-, two-, or
  three-frame suppression window. If the prior darker value returns first, the pending lightening is
  discarded. Filtering occurs before optional LCD ghosting, adds no full-frame/audio delay, and
  remains off by default.
- Tradeoff: genuine lightening changes are delayed by the selected number of frames, and moving dark
  objects may leave a corresponding trail. The option is therefore named `Redraw Flicker Reduction` and described as a
  compatibility filter, not hardware emulation. Its presentation-only history is excluded from
  machine save state and reinitialized after reset, content load, successful state load, or an
  on/off option change.
- Validation: purpose-written firmware verifies all three suppression windows, cancellation when the
  dark shade returns, acceptance of sustained lightening immediately after the selected window,
  immediate darkening, and raw behavior after disabling the option.

### BIOS selection option lifecycle

- The preferred UMC/Bit filename is consulted only when content is loaded. If it is absent, the other
  recognized BIOS is tried. Core reset resets the already loaded machine and deliberately retains its
  current BIOS; changing the option takes effect after content reload.
- The option description states this lifecycle explicitly. Purpose-written identifiable BIOS files
  test both preferences, missing-file fallback, preference changes across reset/reload, and invalid
  values without including commercial firmware bytes.

### BIOS intro-skip deadline and fallback

- Local measurements with both 32 KiB Brick Blaster and the 512 KiB Golden Pyramid reached `$6020`
  after 30,239,372 master clocks using the validated UMC/NCR BIOS and 30,239,430 clocks using the BIT
  BIOS: approximately 6.82 emulated seconds at the measured 4.433 MHz oscillator. The matching
  smallest/large-cartridge results are consistent with the earlier representative-size boot matrix.
  The skip deadline is therefore expressed in hardware time as 53,196,000 master clocks (12 seconds),
  about 1.76 times these observed boot paths, rather than as a host-dependent or CPU-instruction
  iteration count.
- Intro skipping succeeds only after cartridge protection has passed and the CPU is exactly at the
  documented `$6020` entry. If the deadline expires, the machine is reset to a clean ordinary BIOS
  boot and the frontend receives a timeout message; execution never continues from the arbitrary
  point at which accelerated boot stopped.
- The purpose-written protection-handshake BIOS tests successful skip on load and reset. A separate
  synthetic BIOS that never reaches `$6020` tests the deadline, message, and clean-reset fallback on
  both paths. These tests contain no commercial firmware or cartridge bytes.

### Official libretro core-info example and RetroArch core installation guide

- Core-info template: <https://github.com/libretro/libretro-core-info/blob/master/00_example_libretro.info>
- Installation guide: <https://docs.libretro.com/guides/download-cores/>
- Used for: declaring save-state support and its `serialized` feature level in
  `superwhizkid_libretro.info`, and confirming that an out-of-tree core may load without its info file
  while RetroArch leaves metadata-gated features such as save states disabled.
- Implementation impact: the shipped info file now advertises the serialization backend already
  implemented by the core. This metadata affects frontend feature discovery only; it does not
  supply or replace serialization behavior.

### Libretro Netpacket interface and RetroArch validation

- Upstream interface: <https://github.com/libretro/libretro-common/blob/master/include/libretro.h>
- Vendored interface used by the build: `src/libretro/libretro.h`,
  `RETRO_ENVIRONMENT_SET_NETPACKET_INTERFACE` and `retro_netpacket_callback`.
- Used for: the two-player session lifecycle, one-peer admission callback, reliable ordered packet
  sending, protocol-version negotiation, legal send-call contexts, and the frontend-managed
  disabling of time manipulation while a packet-based multiplayer session is active.
- Implementation impact: each local `$4C00-$4FFF` UART clock samples the current transmit-data line
  through an original machine callback. The libretro adapter batches those bits with their sender
  master-clock offsets, sends them reliably to the sole peer, and replays received edges against the
  receiver's emulated clock. This preserves separate byte-complete NMI edges instead of injecting a
  whole network packet instantaneously. Connection, queues, clock alignment, and callback pointers
  are transport state outside Gamate save states; reset, unload, and successful state load discard
  queued remote edges. No other emulator implementation supplied this transport code.
- Synthetic validation: the machine test wires one Gamate directly to another and checks the sampled
  bit stream, receiver shift state, byte NMI, and diagnostic counts. The libretro test registers a
  mock Netpacket frontend, rejects a third player, transmits `$A5` through eight real emulated UART
  accesses, receives `$3C`, and replays a timed two-byte `$A5/$5A` packet while verifying that both
  byte NMIs execute independently.
- Cartridge/library validation: the current 1,000-frame, two-BIOS sweep passes 124/124. World Cup
  Soccer and Mighty Boxer exercise the UART unattended, producing 1,136 and 768 transmit clocks
  respectively under either BIOS. World Cup Soccer remains the real-content transport test. Two
  headless RetroArch 1.20.0 instances connected on
  localhost with the current protocol and ran World Cup Soccer for several accelerated emulated
  minutes without connection, protocol-size, or core errors.
- Limitation: the transport is validated locally and preserves sender-relative edge spacing, but a
  complete two-player match across separate physical devices has not yet been played. Internet
  latency is necessarily added before a received frame of edges can be replayed, so game-level
  timeout behavior still needs interactive cross-device validation.

## Frontend presentation assets

### Terminus Font 4.49.1

- Project: Dimitar Toshkov Zhekov, Terminus Font.
- Upstream: <https://terminus-font.sourceforge.net/>.
- Source archive: <https://sourceforge.net/projects/terminus-font/files/terminus-font-4.49/terminus-font-4.49.1.tar.gz/download>.
- Source archive SHA-256: `d961c1b781627bf417f9b340693d64fc219e0113ad3a3af1a3424c7aa373ef79`.
- Status: upstream BDF font assets, licensed under SIL Open Font License 1.1; the license and
  reserved font name are retained in `assets/fonts/terminus/OFL.TXT` and the font files.
- Used for: the standalone debugger's 6×12, 8×14, 8×16, 10×18, and 10×20 bitmap text. The
  8×14, 8×16, 10×18, and 10×20 sizes include upstream regular and bold files. The standalone
  renders the 6×12 size unbolded.
- Implementation impact: the BDF files are embedded into the standalone executable at build time
  and parsed into glyph bitmaps. The DEBUG menu selects the size; debug panel geometry follows the
  selected glyph width and height. The renderer only displays printable ASCII (32–126), so the
  remaining upstream character set is not currently exposed.
- Limitations: the font assets are distributed under the OFL and remain separate from the project's
  GPL-2.0-or-later code. No Terminus implementation code was copied.

## Build and release infrastructure references

### spruceUI Cores-spruce

- Repository: <https://github.com/spruceUI/Cores-spruce>
- Primary reference workflow: <https://github.com/spruceUI/Cores-spruce/blob/main/.github/workflows/build-superwhizkid.yml>
- Aggregate packaging reference: <https://github.com/spruceUI/Cores-spruce/blob/main/.github/workflows/build-all.yml>
- Toolchain definitions: <https://github.com/spruceUI/Cores-spruce/blob/main/Dockerfile.arm64>,
  <https://github.com/spruceUI/Cores-spruce/blob/main/Dockerfile.armhf>,
  <https://github.com/spruceUI/Cores-spruce/blob/main/toolchain-arm64.cmake>, and
  <https://github.com/spruceUI/Cores-spruce/blob/main/toolchain-armhf.cmake>.
- Used for: the supported ARM64/ARMHF hardware classes, public `toolchains` release assets,
  Cortex-A53 and Cortex-A7 compiler targets, A30/Miyoo ARMHF glibc 2.23 ceiling, Ubuntu Focal ARM64
  glibc 2.31 ceiling, the current spruce package layout (`cores/`, `cores64/`, and `info/`), and
  GitHub Actions error annotations for architecture or missing-output failures. The aggregate workflow
  was used to confirm that its merger accepts those three directories at archive root.
- Implementation impact: the manual release workflow consumes the same public Docker images, checks
  both output architectures and glibc symbol ceilings, packages both cores and metadata in the same
  directory structure, and reports validation failures with explicit `::error::` messages. The GPL
  license remains an additional top-level archive file. Tag replacement and the draft-release lifecycle
  are independently written for this repository's explicit release-tag input.
  A separate Ubuntu-host step installs cc65, builds the 4 KiB independently authored
  `gamate_bios_swk.bin` from `gamate_bios.s`, runs the synthetic prototype target, and verifies the
  exact 4,096-byte output size before copying it into `output/bios/`. The spruce archive includes
  `bios/gamate_bios_swk.bin` alongside `cores/`, `cores64/`, and `info/`. This packages a documented
  synthetic/incomplete replacement experiment, not an authentic, commercial, or substitute firmware
  image. Both CMake libretro targets also assemble that same source and compile its bytes into the
  core as a BIOS fallback. UMC/Bit external fallback order remains unchanged before the embedded
  image; selecting SWK always uses the embedded copy. The libretro adapter does not inspect external
  SWK BIOS files, preventing older development builds from overriding the embedded firmware.

- Three-instance interactive differential method: [tools/gamate-three-bios-diff.py](../tools/gamate-three-bios-diff.py)
  isolates UMC, Bit, and SWK in separate RetroArch system/config/state/screenshot directories.
  The selected authentic or experimental BIOS is linked from its local read-only source rather than
  copied or embedded. The launcher records ROM/core/BIOS SHA-256 values and per-instance priorities
  in a temporary manifest, broadcasts keyboard inputs and control commands, optionally records or
  replays RetroArch `.bsv` input, and writes save-state/screenshot snapshots derived from the three
  processes. It does not retain ROM or BIOS bytes in reports, and replay/snapshot artifacts stay under
  `/tmp`. `xdotool` is required for interactive window broadcast; replay-only use does not broadcast
  input. This tool is an interactive diagnosis aid, not proof of physical timing or identical frame
  alignment.

### GitHub Actions and GitHub CLI documentation

- Manual-workflow documentation: <https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow>
- Workflow syntax: <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>
- Release creation: <https://cli.github.com/manual/gh_release_create>
- Release deletion: <https://cli.github.com/manual/gh_release_delete>
- Used for: `workflow_dispatch` inputs, the `contents: write` token permission, verified existing
  tags, draft release creation, and non-interactive replacement of an existing release. The action
  deliberately has no automatic event trigger.

## Audio specification and comparison

### General Instrument AY-3-8910/8912/8913 data manual

- Scan: <https://map.grauw.nl/resources/sound/generalinstrument_ay-3-8910.pdf>
- Status: original chip-manufacturer data manual.
- Used for: register layout and masks, tone/noise/mixer signal paths, amplitude/envelope controls,
  period widths, envelope shape bits, reset state, and the relationship between the input clock and
  the tone, noise, and envelope dividers.
- Envelope timing remains uncertain: the manual describes a further 16-step division after its
  envelope frequency, while common AY references describe a 16-step ramp at `clock / (256 × E)`.
  The core and the [AY envelope frequency reference](AY_ENVELOPE_FREQUENCIES.md) use the latter
  formula, supported by the implementation comparisons below. This corrects an earlier core ramp
  rate that was 16 times slower. Physical Gamate measurements remain outstanding.

### Ayumi

- URL: <https://github.com/true-grue/ayumi>
- License: MIT.
- Status: independent high-accuracy AY-3-8910/YM2149 implementation.
- Used for: comparison of counter organization, mixer gating, envelope restart/hold/alternate
  semantics, sample-rate conversion, and DC-removal strategy. No Ayumi source was copied.
- Envelope timing survey: [implementation](https://github.com/true-grue/ayumi/blob/master/ayumi.c)
  advances a 32-position envelope every `8 × E` input clocks; its AY output table repeats each
  amplitude twice. Thus 16 audible levels take `256 × E` input clocks per ramp. Source consulted
  for comparison only; it was not copied. This is emulator behavior, not a physical measurement.

### emu2149

- Example source: <https://github.com/emestee/bk-emulator/blob/master/emu2149.c>
- Status: Mitsutaka Okazaki's established AY/YM implementation; its source lists the AY data sheet,
  MSX documentation, and earlier emulators as references.
- Used for: cross-checking the AY rather than YM logarithmic 16-level amplitude curve and zero-period
  handling. The compact level table in `gamate.c` is an independently scaled integer expression of
  the documented AY curve, not imported code.
- Envelope timing survey: [emu2149 v1.42](https://github.com/digital-sound-antiques/emu2149/blob/master/emu2149.c),
  MIT license, advances its 32-position envelope at the input clock divided by `8 × E` and repeats
  each AY amplitude twice, giving `256 × E` clocks per ramp. Its source credits earlier MAME code
  among other references, so it is not fully independent of that lineage. Source consulted for
  comparison only and not copied; this is not a physical measurement.

### openMSX AY implementation

- URL: <https://github.com/openMSX/openMSX/blob/master/src/sound/AY8910.cc>
- Status: MSX emulator, GPL-2; its source identifies an xmame origin. Distribution metadata
  differs on whether later GPL versions are permitted, so no reuse license conclusion is implied.
- Used for: envelope timing comparison. The AY path repeats each of 16 levels over two of its 32
  internal positions; the internal position advances every `8 × E` chip clocks, so a ramp takes
  `256 × E` clocks. The source cites a YM2149 measurement for related counter behavior and assumes
  it applies to the AY; this is not a Gamate or AY hardware timing measurement. The implementation
  was consulted for comparison only, not copied.

### arqMOS Gamate AY implementation

- Source: Magnominus, [arqMOS Gamate AY](https://github.com/Arqulation/arqMOS/blob/51528a40ea377584d9f504f8cbf7a595f797ec95/src/gamate/ay8910.c),
  GPL-2.0-or-later; [caller and output](https://github.com/Arqulation/arqMOS/blob/51528a40ea377584d9f504f8cbf7a595f797ec95/src/gamate/gamate.c)
  and [clock definition](https://github.com/Arqulation/arqMOS/blob/51528a40ea377584d9f504f8cbf7a595f797ec95/src/gamate/gamate.h).
- Status: independent emulator comparison, not a hardware measurement. Its README attributes the
  Gamate sound implementation to its earlier arqNES Sunsoft 5B implementation and cites Kevtris's
  Gamate notes for envelope research; independence from other AY implementations is unverified.
- Used for: investigating the envelope timing discrepancy. Its AY routine receives the CPU clock
  (master / 2), divides by 16, advances one of 32 internal envelope positions per `E` ticks, and
  maps each pair of positions to one AY level. A complete ramp therefore lasts `1024 × E` master
  clocks, the same as `256 × E` at the Gamate AY clock (master / 4). This agrees with the other
  surveyed implementations and informed correction of the core's previously 16-times-slower ramp.
  Source was read for comparison only and not copied.

Gamate-specific clocking and channel routing continue to come from Kevtris's physical measurements:
the PSG runs at 4.433 MHz / 4; channel A goes left, B right, and C to both sides.

The AY-3-8910 manual defines registers 14 and 15 as general-purpose I/O ports, with direction
controlled by register 7. Their physical connections and use on the Gamate have not been established
by the project; do not infer that they are disconnected. The core currently stores writes to registers
14 and 15 but models no external port connections, masks register 7 to its six sound-mixer bits,
and returns the address high byte for reads from the mapped AY range. Kevtris's physical-hardware
notes explicitly describe `$4000-$43FF` audio reads as open bus and say open-bus reads usually
return the address high byte (with `$4100` returning `$41` as an example). His notes do not give a
per-register readback test procedure or establish the physical connections of the two I/O ports.
MAME instead routes reads to its AY device. The project's address-high-byte behavior follows the
hardware notes; it should not be interpreted as a measurement of port wiring or as proof that every
open-bus read always behaves identically. Cartridge execution alone cannot settle the disagreement.

### AY I/O-port access audit in the cartridge catalog

- Source and status: local read-only cartridge collection and user-supplied UMC/NCR BIOS, executed
  as black boxes in Superwhizkid. This is an emulator-based execution experiment, not a physical
  measurement of AY port connections. Cartridge instruction classes were classified locally; no
  commercial ROM/BIOS bytes or register-write values were retained.
- Scope: all 62 cartridge images, including 4-in-1, each ran for 2,000 post-entry frames twice: once
  with all controls released and once with the standard controller-cycle schedule. Its 15 events
  start at frames `80, 120, 160, 200, 240, 280, 320, 400, 460, 500, 540, 580, 700, 800, 840`,
  using masks `$01, $02, $04, $08, $10, $20, $40, $80, $11, $18, $21, $28, $40, $10, $20`
  and durations `12, 12, 12, 12, 12, 12, 60, 20, 12, 12, 12, 12, 60, 12, 20`; the same schedule
  repeats 1,000 frames later. Masks are active-high in the diagnostic schedule. All 124 runs reached
  frame 2,000 without unsupported opcodes; every input run recorded pressed controller reads. No
  external link traffic was supplied. Startup activity before cartridge entry is excluded.
- Method: a temporary diagnostic runner watched reads and writes to every address in `$4000-$43FF`
  whose low nibble is `$E` or `$F`. It counted register, access direction, CPU dummy-read status,
  owner, and first post-entry frame/address/PC; it did not record data values. Synthetic direct and
  mirrored read/write checks validated the watcher, and a 100-frame Bomb Blaster comparison matched
  the normal runner's reported execution output. All write counts independently matched the core's
  per-register write counters after subtracting boot counts. A 12-run follow-up of the six affected
  titles under the same two schedules recorded derived cartridge instruction classes for every hit.

| Campaign | R14 writes | R15 writes | R14 ordinary / dummy reads | R15 ordinary / dummy reads |
| --- | ---: | ---: | ---: | ---: |
| No input | 3 | 10 | 0 / 1 | 0 / 8 |
| Controller cycle | 22 | 27 | 0 / 13 | 0 / 18 |

All accesses were attributed to cartridge instruction PCs; no BIOS-owned accesses were observed
within these post-entry windows. Writes by title are shown as R14/R15 counts:

| Cartridge | No input | Controller cycle | Observed cartridge write sites |
| --- | ---: | ---: | --- |
| Kung-Fu Fighter | 1 / 1 | 3 / 3 | Direct writes at `$9C4B` / `$9C4E` to `$400E` / `$400F`. |
| Marauder | 1 / 0 | 1 / 0 | Indexed store at `$C11A` writes `$400E`. |
| Mighty Tank | 0 / 0 | 10 / 10 | Indexed store at `$AF4F` writes `$400E` / `$400F`. |
| Pharaoh Revenger | 0 / 8 | 0 / 6 | Indexed store at `$DA4C` writes `$403F`, a register-15 mirror in the core. |
| Tough Guy | 1 / 1 | 6 / 6 | Direct writes at `$80F9` / `$80FC` to `$400E` / `$400F`. |
| Vindicators | 0 / 0 | 2 / 2 | Indexed store at `$AF84` writes `$400E` / `$400F`. |

All observed reads were the modeled NMOS CPU's discarded reads associated with those indexed
stores; they are not evidence of a program consuming port input. The direct stores are genuine CPU
writes, but their purpose and the physical effect of the port pins were not established. No writes
were observed in the other 56 images during these schedules. These bounded results do not prove that
other game paths never access the registers, or whether the physical Gamate connects the AY ports.
The current implementation remains unchanged pending physical or other independent evidence.

### AY sound-register read audit in the cartridge catalog

- Source and status: local read-only cartridge collection and UMC/NCR BIOS, executed as black
  boxes in Superwhizkid. The 62 images were each run for 2,000 post-entry frames both without
  input and with the controller-cycle schedule documented in the preceding I/O-port audit. All 124
  runs reached frame 2,000; no external link traffic was supplied. This is an emulator experiment,
  not a hardware measurement, and does not cover unexecuted paths or pre-entry activity.
- Method: a temporary watchpoint runner recorded reads from registers 0–13 at all their modeled
  mirrors in `$4000-$43FF`, separating CPU dummy reads from ordinary reads and counting sites by
  instruction PC, address, and first frame. A synthetic test exercised all 896 watched addresses
  and the dummy-read marker. Instruction classes for the ordinary-read sites were identified in
  follow-up GP Race runs; cartridge data and read values were not retained.

| Schedule | Ordinary reads | Dummy reads | Titles with ordinary reads |
| --- | ---: | ---: | --- |
| No input | 225 | 194,998 | GP Race |
| Controller cycle | 302 | 156,052 | GP Race |

GP Race was the only title with ordinary reads in these windows. It read `$4007` (mixer), `$4008`
(channel A volume), and `$4009` (channel B volume); no ordinary reads of the other sound registers
were observed. Counts for registers 7/8/9 were 121/52/52 without input and 156/73/73 with input.
The first ordinary reads occurred at frames 1112 and 1262 respectively. All 62 images performed
at least one dummy read; those reads do not supply an operand to the instruction.

| GP Race instruction PCs | Register | Observed instruction |
| --- | --- | --- |
| `$65EA`, `$7A7E` | 8 | LDA absolute |
| `$65F9`, `$7A8D` | 9 | LDA absolute |
| `$660B`, `$D541`, `$D54A` | 7 | ORA absolute |
| `$7A9C`, `$B111` | 7 | LDA absolute |
| `$B0F5` | 8 | CMP absolute |
| `$B104` | 9 | CMP absolute |
| `$B145` | 7 | AND absolute |

The instruction classes consume the returned values, and CMP also changes CPU flags. To test
whether the distinction matters in practice, a temporary variant returned the core's stored AY
register values instead of its normal address-derived open-bus values. With otherwise identical
2,000-frame GP Race runs, no-input execution changed the final video hash, audio hash, PC, and
AY-write count (756 to 630); the input run changed the final audio hash, PC, and AY-write count
(995 to 951), while its final video hash matched. These are emulator comparisons, not proof of
which read behavior physical Gamate hardware uses. The temporary variant was not adopted; physical
measurements or independent evidence are needed to choose the correct behavior.

### Audio Output core option

- Source basis: Kevtris's measured Gamate channel routing recorded above. No additional emulator
  implementation was used for this option.
- Implementation impact: `Stereo` remains the default and preserves the emulated PSG output exactly:
  channel A is routed left, B right, and C to both. `Mono` is a libretro presentation-layer option
  that averages the completed left and right samples with equal weights and sends that value to both
  output channels. Averaging rather than summing preserves headroom and prevents the downmix itself
  from clipping. It does not alter PSG state, filtering state, timing, or save states, and is intended
  as the basis for the built-in-speaker reproduction mode described below.
- Validation: the purpose-written libretro firmware enables channel A alone. Integration tests verify
  that the default and explicit `Stereo` output have unequal left/right samples, while changing the
  option live to `Mono` produces identical samples on both output channels.

### Recorded built-in-speaker references

- The Retro Future, “Retro Handheld Extravaganza! - Bit Corp Gamate”:
  <https://www.youtube.com/watch?v=29MwdKRClD8>, especially Cube Up at approximately 9:14–10:25.
- ReplayRetro, “Bit Corp Gamate Review”:
  <https://www.youtube.com/watch?v=WdlJGff256g>, especially Cube Up at approximately 12:27–15:00,
  Devil Castle at 15:00–17:58, and Pharaoh Revenger at 17:58–20:03.
- Used for: cross-checking the audible bandwidth and mono, mid-focused character of multiple games
  played through physical Gamate units. Spectral inspection of the marked windows supported retaining
  useful game harmonics through the upper midrange while rolling off the frequency extremes.
- Limitations: these are room recordings made through unknown camera microphones and processing.
  They contain speech, handling noise, room response, microphone coloration, lossy encoding, and
  possibly automatic gain control. The recordings consistently sound overloaded enough to support
  modeling speaker distortion as a real characteristic, but they cannot establish its calibrated
  transfer curve, absolute gain, or unit-to-unit variation. The option description therefore identifies
  the response as estimated, while the concise user-facing value is `Built-in Speaker`.
- Implementation impact: the speaker option begins with the documented equal Mono downmix, applies
  an approximately 300 Hz first-order high-pass, then two approximately 6 kHz first-order low-pass
  stages. It then applies 1.625× drive into a continuous soft knee beginning slightly below half scale,
  progressively compressing loud peaks without hard-clipping discontinuities. This conservative curve
  represents the audible overload without claiming measurement-level precision. Filter history is
  presentation state outside save states and is cleared on mode changes, reset, content load/unload,
  and successful state load.
- Validation: the libretro integration test verifies that this third value is advertised, remains
  dual-mono, differs from the unfiltered Mono samples, switches live, and retains Stereo as default.

## Compatibility reference

### Cartridge corpus inventory

- MAME software list: <https://github.com/mamedev/mame/blob/954def46685cd0276671138fbd032036b1a771fb/hash/gamate.xml>
- Neo Fuji historical catalogue: <https://fuji.12bit.club/gamate/?p=games>
- Accessed: 2026-11-19; local-match inventory refreshed 2026-11-20.
- Used for: establishing the known dumped-image baseline, preserving reported and rumored undumped
  cartridge identities separately, reconciling historical naming/serial disagreements, and matching
  the local collection by full-file SHA-1.
- Result: all 62 local cartridge images match the pinned MAME entries exactly, covering all 62
  catalogued dumps. Neo Fuji is treated as historical catalogue
  evidence rather than dump verification because its page explicitly combines owned material,
  auctions, other websites, and rumors.
- Full inventory and methodology: [`roms/ROM_CORPUS.md`](roms/ROM_CORPUS.md).

### MAME Gamate implementation

- Machine: <https://github.com/mamedev/mame/blob/master/src/mame/bitcorp/gamate.cpp>
- LCD: <https://github.com/mamedev/mame/blob/master/src/mame/bitcorp/gamate_v.cpp>
- Cartridge: <https://github.com/mamedev/mame/tree/master/src/devices/bus/gamate>
- License: GPL-2.0-or-later for the machine/LCD files; BSD-3-Clause for the cartridge-device files.
- Used for: identifying currently recognized BIOS variants, known cartridge sizes/types, and
  compatibility-oriented edge cases to investigate against primary notes or tests.
- Not used as the sole specification. In particular, its `$5800/$5A00` card-presence behavior
  differs from Kevtris's measured open-bus/`xx11` description; superwhizkid follows the primary
  hardware notes and records the disagreement here.

## CPU specification and validation

### MOS Technology, MCS6500 Microcomputer Family Programming Manual

- Archive: <https://archive.org/details/mos_microcomputers_programming_manual>
- Scanned original: <https://www.bitsavers.org/components/mosTechnology/6500-50A_MCS6500pgmManJan76.pdf>
- Status: original manufacturer programming manual.
- Used for: official NMOS 6502 instruction semantics, addressing modes, stack behavior, interrupt
  vectors, status flags, documented cycle counts, level-sensitive IRQ masking, and completion of the
  current instruction before interrupt service.

### MOS Technology, MCS6500 Microcomputer Family Hardware Manual

- Scan: <http://archive.6502.org/books/mcs6500_family_hardware_manual.pdf>
- Status: original manufacturer hardware manual; Appendix A gives the address/data-bus activity for
  each instruction cycle.
- Used for: the NMOS read-modify-write sequence, which reads the operand, writes its original value,
  then writes the modified value. This differs from later CMOS parts and is observable with
  access-triggered Gamate registers.
- Implementation impact: memory ASL/ROL/LSR/ROR/DEC/INC now perform both NMOS writes. A focused test
  targets `$4C00`, where the operand read and both writes must produce three UART clocks. The NCR
  65CX02 has not been logic-analyzer-traced for this sequence, so this is explicitly an NMOS
  baseline derived from the chip's otherwise measured NMOS-like behavior.
- Also used for: indexed-address bus sequencing. Zero-page indexed modes perform their preliminary
  base-address read; page-crossing indexed loads read once from the uncorrected page; indexed stores
  and indexed read-modify-write instructions always perform that preliminary read. Tests cross from
  `$4FFF` to `$5000` and verify that the otherwise-discarded `$4F00` read clocks the UART before the
  corrected LCD-space access. Dedicated tests also cover the separately decoded LDY/STY indexed
  forms, including the zero-page preliminary read's open-bus result. As above, this is the documented
  NMOS baseline pending an NCR trace.
- Also used for: branch bus sequencing. A taken branch reads the fall-through PC; a page-crossing
  branch then reads the target low byte with the old page before fetching from the corrected target.
  Tests verify the cycle count, target, and open-bus value for taken page-crossing and untaken cases.
- Also used for: the discarded next-opcode fetch made by two-cycle implied and accumulator
  instructions. Focused NOP and accumulator-ASL tests verify that PC is unchanged by the discarded
  fetch while its byte becomes the machine's open-bus value.
- Also used for: stack and control-flow bus order. PHP/PHA, PLP/PLA, RTI, and RTS now include their
  discarded program/stack reads; JSR fetches its target high byte after pushing the return address;
  BRK reads its padding byte; and hardware IRQ/NMI perform their two replaced opcode reads. Tests
  verify PHA's next-opcode open-bus value and RTS's final return-address read as well as stack/PC
  results. Exact interleaving with peripheral clocks still requires a per-cycle CPU architecture.
- Also used for: completing the official NMOS bus-sequence audit. Power-on reset now performs two
  discarded PC reads, three non-writing stack reads/decrements, and two vector reads; a focused test
  verifies the resulting PC, S, cycle count, untouched stack memory, and open bus. The existing NMOS
  indirect-JMP page-wrap read now has an explicit regression test. Indirect-JMP and both zero-page
  indirect modes explicitly sequence the pointer's low-byte read before its high-byte read, retaining
  NMOS page and zero-page wrapping. Previously, unspecified C operand evaluation order could reverse
  these accesses; focused tests check wrapping and observable open-bus order. This is the documented
  NMOS baseline, not a new physical NCR measurement. All documented official NMOS instruction/
  addressing classes are represented; undocumented opcodes, an externally asserted warm reset, and
  NCR-specific deviations remain outside this evidence-backed audit.

### Masswerk 6502 instruction set

- URL: <https://www.masswerk.at/6502/6502_instruction_set.html>
- Status: independently compiled opcode/addressing/cycle reference based on MOS documentation.
- Used for: cross-checking the official opcode matrix, instruction lengths, base cycles, and
  page-crossing penalties in `cpu.c`.

### Visual6502 decimal-mode research

- URL: <https://www.nesdev.org/wiki/Visual6502wiki/6502DecimalMode>
- Status: transistor-level analysis and exhaustive tests of NMOS 6502 decimal arithmetic.
- Used for: identifying the NMOS decimal datapath and its distinction from later CMOS parts. This
  motivated exhaustive testing rather than treating invalid BCD digits as ordinary binary-adjusted
  arithmetic. No Visual6502 implementation code is used.

### Bruce Clark decimal-mode test, as maintained by Klaus Dormann

- URL: <https://github.com/Klaus2m5/6502_65C02_functional_tests/blob/master/6502_decimal_test.a65>
- Status: public-domain exhaustive test whose predicted results are calculated with 6502
  instructions; its comments identify Bruce Clark as the author.
- Used for: independently specifying all accumulator/carry combinations for NMOS decimal `ADC` and
  `SBC`, including invalid BCD digits, and the NMOS points at which N, V, and Z are observed.
- Implementation impact: replaced a valid-BCD-oriented ADC shortcut that mishandled invalid digits
  and computed ADC N/V before the low-nibble carry. `gamatetest` now checks 262,144 decimal
  operations across every accumulator, operand, carry, and both arithmetic instructions.
- Sanitizer follow-up: a local undefined-behavior sanitizer run identified a pre-existing signed
  left shift in the decimal-SBC wrap calculation; it was replaced with an explicit eight-bit
  conversion and the exhaustive decimal test's independent reference calculation was updated to
  express the same defined wrap. Normal and debug suites retain the same exhaustive results.

### Visual6502 interrupt-timing research

- URL: <https://www.nesdev.org/wiki/Visual6502wiki/6502_Timing_of_Interrupt_Handling>
- Status: transistor-level simulations and observations of the NMOS 6502 interrupt pipeline; the
  page itself labels some collision/branch material as work in progress.
- Used for: the established I-flag polling distinction where CLI, SEI, and PLP use the old mask for
  the following IRQ boundary, while RTI's restored mask is effective immediately. The uncertain
  collision and branch claims were not implemented.
- Implementation impact: `GamateCpu` now saves an explicit IRQ-mask polling latch, state format
  version 2 includes it, and focused tests cover pending IRQs across CLI, SEI, PLP, and RTI.

### Klaus Dormann 6502 functional tests

- URL: <https://github.com/Klaus2m5/6502_65C02_functional_tests>
- License: tests repository license applies to the external test programs; no test ROM is bundled.
- Used for: external conformance validation of all official opcodes, addressing modes, flags,
  branches, stack operations, and valid-BCD decimal arithmetic. `gamate-6502test` links the
  production `cpu.c` to a separate flat 64 KiB bus and runs the repository's unmodified
  `6502_functional_test.bin` (SHA-1 `55c9ab5b137c8ced3c666bfdb55c8285782baad9`). The image is
  downloaded to `/tmp` for testing and is not distributed by this project.
- Result: passed at the documented `$3469` success trap after 30,646,193 instructions. The first run
  failed in decimal `SBC`; that result led to correcting the nibble borrow/adjust implementation.

## Local cartridge analysis and tools (files not distributed)

### Commercial cartridge header and boot-ABI analysis

- Local origin: all 62 user-supplied cartridge images and both recognized BIOS revisions, read in
  place without retaining ROM or firmware bytes.
- Method: `tools/gamate-rom-header-report.py` reports structural metadata and
  `tools/gamate-rom-layout-report.py` reports trailing fill, uniform banks, aligned duplication, and
  whole-image half mirroring. Focused comparisons additionally examined embedded multicart headers
  and the two Bomb Blaster variants. BIOS code was inspected to identify the cartridge callback
  dispatchers and the alternate UMC `$6002` format-marker check.
- Used for: establishing the commercial header layout, checksum range, `$6020` start stub, `$6023`
  NMI callback, `$6026` IRQ callback, multicart component layout, and corpus padding conventions.
- Result: all 62 checksums validate; all start and IRQ slots are absolute jumps; four games use an
  explicit no-op NMI callback; and the 4-in-1 contains four independently valid component headers.
  No dump is a systematic half mirror. Four 512 KiB games have terminal uniform banks, while Hot
  Hero has the corpus's only repeated nonuniform regions at 16/32 KiB granularity. Bytes
  `$6003-$6004` and `$601E-$601F` remain unexplained and are not assigned semantics.
- Header and boot-ABI findings: [`roms/ROM_HEADER_ANALYSIS.md`](roms/ROM_HEADER_ANALYSIS.md).
- Capacity, padding, and repetition findings:
  [`roms/ROM_LAYOUT_ANALYSIS.md`](roms/ROM_LAYOUT_ANALYSIS.md).

### Commercial software-library comparison

- Local origin: the fixed first 16 KiB bank from all 58 user-supplied cartridge images, read in
  place without retaining ROM bytes.
- Method: `tools/gamate-rom-shared-report.py` indexes overlapping high-information 32-byte windows,
  excludes ubiquitous matches, and merges windows unique to both images into exact spans. Header
  callback tuples from `tools/gamate-rom-header-report.py` provide an independent ABI comparison.
- Used for: identifying candidate shared engines, libraries, assets, and build lineages to prioritize
  for later disassembly.
- Result: strong distinct-title reuse candidates include Brick Blaster/Enchanted Bricks, Mighty
  Tank/Vindicators, Treasure Hunter/Witty Apee, and a dense network among later large-ROM games.
  Matches remain classified as code-or-data until disassembly and reachability analysis establish
  their role.
- Full findings and limitations:
  [`roms/SOFTWARE_LIBRARY_ANALYSIS.md`](roms/SOFTWARE_LIBRARY_ANALYSIS.md).
- Complete-corpus extension: the same independently authored fixed-bank comparison was rerun after
  four locally dumped, MAME-hash-matched cartridges completed the 62-image catalogue. No new pair
  reached the original 500-window summary threshold. Mighty Boxer shares a consistently placed
  288-byte block with members of the existing later-game library network; Kiki Inland's strongest
  match is a 257-byte same-offset post-header span with Box Forum; Fortress of Fierceness has only
  smaller fragmented candidates; and Incantational Couple has no unique exact span under this
  method. Used to add the bounded extension analysis and next classification targets to
  `docs/SOFTWARE_LIBRARY_ANALYSIS.md`.
- Extension limitations: selectively shared-window counts depend on the complete owner set and are
  similarity scores rather than byte totals. Exact spans may be code or data. Header-adjacent or
  consistently placed matches suggest a shared startup/library package but do not establish an
  engine family until disassembly and dynamic reachability confirm their role.

### ROM graphics exploration tool

- The local `rc2tools` project's `rc2t render-graphics` command was consulted as a presentation and
  command-line workflow reference for `tools/gamate_rom_render_graphics.py`. It informed the use of
  full-ROM images with bank sections, address labels, visually separated groups, range selection,
  and nearest-neighbor scaling. Its implementation and Game Boy graphics decoder were not copied or
  translated. Superwhizkid's decoder was independently authored around the Gamate plane behavior
  documented by Kevtris, and exposes both planar and row-interleaved ROM-storage hypotheses because
  no source currently establishes either one as the commercial cartridge convention.
- Kevtris's “Gamate Inside” measurements were used to assign bit 7 to the leftmost pixel and combine
  plane 0 with weight one and plane 1 with weight two. The measurements describe framebuffer access,
  not ROM graphics storage; the tool and `docs/ROM_GRAPHICS_ANALYSIS.md` preserve that limitation.

## Local BIOS analysis (files not distributed)

### Authentic BIOS revision comparison

- Local origin: the recognized UMC/NCR and Bit Corporation 4 KiB BIOS images, identified by the
  hashes in `docs/ROM_CORPUS.md`, were read in place. No firmware bytes, listings, or patches were
  retained in the repository.
- Method: byte equality, contiguous changed ranges, page density, exact matching-block relocation,
  vector/control-flow inspection, and controlled execution of the same cartridge under both images.
- Used for: `docs/bios/BIOS_DIFFERENCE_ANALYSIS.md`, including the 79.05% byte identity, localization of
  nearly all differences to `$FC2F-$FFFF`, reset/vector comparison, relocated validation and
  interrupt routines, the BIT revision's revised failure paths, and the opaque UMC-only regions.
- Validation: both images reach `$6020` with identical initialized RAM, VRAM, scrolling, LCD control,
  mapper, and IRQ phase in the controlled comparison. The BIT path takes two additional instructions
  and 29 CPU cycles, preserving the previously documented 58-master-clock entry-phase difference.
- Legal boundary: only derived addresses, sizes, hashes, behavioral descriptions, and aggregate
  statistics were committed. Raw comparison output, firmware bytes, full disassembly, embedded
  graphics, and opaque data were deliberately excluded.
- The behavioral results were restated in `docs/bios/BIOS_BOOT_BEHAVIOR.md` as normalized pseudocode.
  The document retains externally relevant stages, conditions, state effects, entry/callback
  addresses, and known revision branches, but deliberately omits instruction order, register
  allocation, private temporary layouts, delay/drawing implementations, and reconstructable data.

### BIOS behavioral-documentation boundary

- [17 U.S.C. § 102](https://www.law.cornell.edu/uscode/text/17/102), particularly § 102(b), was used
  for the distinction between functional processes/methods of operation and program expression.
- U.S. Copyright Office,
  [Circular 61: Copyright Registration of Computer Programs](https://www.copyright.gov/circs/circ61.pdf),
  was used to corroborate that algorithms, functions, logic, formatting, and system design are
  functional aspects, while copyright can protect program expression.
- [17 U.S.C. § 1201(f)](https://www.law.cornell.edu/uscode/text/17/1201) was consulted for its
  conditional treatment of reverse engineering and sharing information necessary for
  interoperability of an independently created program.
- These legal sources affected documentation scope only. They were not used to claim categorical
  legality or to broaden the project's access, copying, or distribution permissions. The resulting
  policy is to publish normalized behavioral facts and exclude firmware bytes, patches, full
  disassembly, and source-like reconstruction.

### Cartridge use of the BIOS callback flag

- Local origin: all 58 user-supplied cartridge images were executed for 1,000 post-entry frames under
  each recognized BIOS revision with no input. Inputs remained read-only and no ROM, BIOS, or trace
  bytes were retained in the repository.
- Method: a temporary instrumented Superwhizkid build outside the repository recorded executed CPU
  reads and writes whose effective RAM address maps to physical cell `$000C`. A preliminary raw ROM
  pattern scan found 2,946 apparent instruction patterns in 53 titles and was rejected as evidence
  because graphics/data and false instruction boundaries dominated it.
- Result: Bao Qing Tian, Basketball, Dinosaur Park, Riddle of the Ancient Tomb, Robin Hood, and The
  Golden Pyramid accessed the flag during the observed window. All six clear or preserve/restore it
  during cartridge startup RAM initialization. Basketball later changes `$01` to `$00`, then to
  `$07` from bank-9 code. Both BIOS revisions produced the same transition counts.
- Used for: the callback-flag section in `docs/bios/BIOS_BOOT_BEHAVIOR.md` and the conclusion that the
  interrupt wrappers interpret zero as disabled and any nonzero value as enabled. No additional
  semantics are assigned to Basketball's `$07` without further code analysis.
- Limitation: no access in 1,000 unattended frames does not establish non-use in later, gameplay, or
  input-dependent paths. The execution scan establishes observed accesses, not complete static
  reachability.

### Open-source BIOS replacement development

- See [the open-source BIOS development log](bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md).


## Local emulator validation (files not distributed)

### Boot and cartridge identification

The following user-supplied files were read in place for the original boot validation. They are not
copied into the repository, build output, tests, or releases.

- UMC/NCR BIOS, SHA-1 `ea449dc607601f9a68d855ad6ab53800d2e99297`.
- BIT BIOS, SHA-1 `4e9dfbfe916ca485530ef4221593ab68738e2217`.
- Representative cartridges at 32, 64, 128, 256, and 512 KiB, plus the 128 KiB 4-in-1 cartridge.
  These were used to exercise the BIOS protection handshake, header text and checksum validation,
  logo delay, and final jump to the documented cartridge entry at `$6020`.
- Result: both BIOS revisions accepted every representative cartridge and reached `$6020`.
  `gamateboot` provides the reproducible diagnostic without containing any copyrighted bytes.
- The known 4-in-1 image has SHA-1 `4dd20632eb31023e18241290eca7d5a5acb1fa84` and CRC32
  `10e81571`. The runtime now identifies its mapper from the observed four-component layout instead
  of either digest: an exact 128 KiB image must have four 32 KiB component headers bearing
  `COPYRIGHT BIT CORPORATION`, each with its own valid documented checksum. The full local corpus
  contained this structure only in the 4-in-1; ordinary cartridges continue to use size to distinguish
  plain from commonly banked hardware. This is software-structure evidence, not native hardware
  identification, and no emulator source code was consulted or copied.
- Current post-entry validation runs every locally available cartridge for 1,000 frames under both
  BIOS revisions. The diagnostic observes changing framebuffer hashes, nonblank output, IRQ service,
  LCD/VRAM traffic, controller reads, and expected bank changes, with no unknown opcodes or persistent
  self-loop traps. Frame hashes are computed from four-shade pixel indices and contain no ROM or BIOS
  data. See `docs/COMPATIBILITY_SWEEP_ANALYSIS.md`.

### Audio validation

- Audio validation over the same representative set observed PSG register writes and nonzero output
  without clipping. `gamatetest` separately verifies tone timing/sample count, noise-LFSR advance,
  envelope restart/advance, register masks, A-left isolation, B-right isolation, and equal C routing
  to both sides. `gamateboot` records deterministic per-frame audio hashes without storing samples.

### Progressive LCD validation

- LCD execution now follows the measured 450 row-latch events per frame: 150 visible rows, three
  162-master-clock refresh passes per row, totaling 72,900 clocks. Plane 0 is sampled once and plane
  1 twice (reversed by plane-swap), reproducing the physical four-level accumulation described by
  Kevtris. A regression test changes VRAM between passes and verifies that completed earlier passes
  are not retroactively redrawn. The partial accumulator, row event, clock phase, and completed image
  are included in save states.
- The progressive renderer was rerun for 300 post-entry Bomb Blaster frames. Early hashes changed
  from the former frame-end snapshot, as expected; the settled frame-300 hash remained `e324a485`.
  No local MAME executable or hardware capture was available for pixel-by-pixel external comparison,
  so those hashes are regression baselines rather than claims of independent visual equivalence.

### Frontend and synthetic integration validation

- An interactive RetroArch run of Bomb Blaster confirmed correct panel orientation, working audio,
  Start, and all four directions. The initial isolated frontend configuration did not produce an
  observable response from its implicit X/Z face-button bindings. Kevtris's physical controller
  readout was rechecked to distinguish frontend configuration from emulated wiring: `$4400` bits 4
  and 5 are active-low A and B, matching the core; xrip independently uses the same bit order. A
  temporary live trace then confirmed both A and B press/release transitions reached those exact
  bits, and Bomb Blaster began accepting bomb input. The trace was removed after diagnosis. The
  libretro core polls once immediately before each emulated frame (at 60.8093 Hz), bounding its own
  input-sampling delay to one frame; remaining perceived sluggishness has not yet been separated
  from Bomb Blaster's game logic or display behavior.
- Interactive GP Race testing initially reported “save states unsupported.” Temporary traces proved
  RetroArch rejected the operation before calling any serialization entry point, while a direct
  query of the built core returned its 89,568-byte fixed state size. The cause was the isolated test
  configuration not loading this out-of-tree core's metadata. The test configuration now points at
  the repository info directory and treats `build/` as its core directory, allowing RetroArch to
  index and associate the out-of-tree `.so` with `superwhizkid_libretro.info`. With that installation-
  equivalent layout, GP Race successfully saved and restored an 89,568-byte core payload (89,592
  bytes in RetroArch's state file). The shipped info file explicitly declares serialized-state
  support following the official libretro template. Temporary traces were removed. A bypass test
  was used only to isolate metadata discovery and is not required by the installed core.
- A subsequent installed-layout run cleanly unloaded GP Race and loaded Cosmic Fighter with a
  content-specific state path. Cosmic Fighter reached responsive gameplay, successfully saved and
  loaded state, reset through the libretro reset callback, and unloaded without frontend or core
  errors. This validates the observed frontend lifecycle; it is not evidence about original-hardware
  timing accuracy.
- `gamatecoretest` automates that frontend contract without external copyrighted data. It generates
  original minimal 4 KiB test firmware at runtime whose small, purpose-written 6502 program produces
  one AY tone, writes a visible LCD pixel, and mirrors `$4400` into RAM. The temporary file is named
  `gamate_bios_umc.bin` solely because that is one of the core's firmware-discovery names; its
  contents are not derived from, intended to reproduce, or usable as a replacement for the UMC
  firmware. The harness now generates identifiable UMC/Bit/SWK variants plus a second synthetic BIOS
  that sends the documented `BIT CORPORATION` protection sequence, reads the eight-bit reply, and
  jumps to `$6020`. These test option-controlled BIOS selection, missing-preference fallback, and
  intro skipping on load/reset without commercial bytes. The controllable test program also covers
  modern and legacy option registration, defaults and invalid values, live updates, all palettes,
  every ghosting level, palette/ghosting interaction, redraw-flicker filtering, tap-latch behavior
  across state loads, and a failed state load during an LCD transition. The harness additionally
  verifies all eight active-low
  input mappings, video/audio callbacks, fixed state size, serialization restoration, reset, unload,
  and a second content load. This scaffolding was authored for superwhizkid; no emulator source or
  commercial firmware, BIOS, or game-ROM bytes were used to create it.
- The former separate dual-player libretro build is now one optional mode in the main core. The
  mode is read once in `retro_init` and applies after a core restart; solo execution keeps its
  original direct `gamateRunFrame` path, with the mode branch only at the frontend frame boundary.
  This avoids adding a mode check to CPU or master-clock hot paths. Dual mode registers two
  controller ports, keeps two machine states in lockstep with their UARTs always connected, and
  serializes both machines as a pair; invalid paired states are validated before either live
  machine is changed. The cable-disconnect option was removed because this mode represents two
  locally connected players, and a disconnected dual-console configuration has no intended use.
  The default remains solo mode, which retains Netpacket registration. `gamatecoretest` checks
  default and invalid
  option handling, restart-only activation, both controller ports, dual state sizing, malformed
  pair rejection without mutation, and switching back to solo on restart. A direct comparison with
  the preserved dual build matched video and audio hashes for five cartridges under UMC, Bit, and
  embedded SWK BIOS selection (1,000 frames each, 15 combinations). No external hardware or
  firmware source informed this frontend-only change. The Screen option also supports a 320×150
  side-by-side composition of both 160×150 LCD views and a 300×160 head-to-head composition that
  rotates player 1 clockwise and player 2 counterclockwise, placing their bottom edges on opposite
  outer sides. Both composite layouts keep separate ghosting and redraw-filter history per machine;
  audio follows Gamate 1, and the debug full-framebuffer view remains a single selected machine.
  The synthetic integration test checks live geometry and exact pixel mappings against the
  corresponding unrotated 1P and 2P views. Side by Side selects split controls: player 1 uses the
  D-pad and left stick for directions, L1=B, L2=A, L3=Start, and physical Select=Select; player 2
  uses SNES-positioned ABXY and the right stick for directions, R1=B, R2=A, R3=Start, and physical
  Start=Select. Head to Head rotates player 1's D-pad clockwise with the display, maps left-stick
  vertical movement to A and horizontal movement to B, and keeps L3=Start and Select=Select. Player
  2's right stick rotates counterclockwise with the display, X=A, A=B, R3=Start, and physical
  Start=Select. The physical P2 Select is unused in both composite schemes. Contrast shortcuts are
  suppressed in composite layouts while L3/R3 are reassigned; 1P and 2P retain standard controls.
  Input descriptors and synthetic tests cover each live mapping.
- A direct solo-core timing comparison ran 2,000 frames after 100 warm-up frames for five local
  cartridges, under UMC, Bit, and embedded SWK BIOS selection, with two paired runs per combination
  against the preserved pre-merge core (30 pairs total). The aggregate elapsed time was 0.02%
  slower for the combined core; the median paired difference was effectively zero (+0.007%), and
  the average absolute paired difference was 0.28%. Isolated approximately 1.6% slow and fast
  pairs did not reproduce on adjacent repeats, so these measurements show no resolved solo-path
  regression and no demonstrated speed gain. The comparison used a local headless libretro harness;
  host scheduling noise and the five-title sample limit its precision. Full CTest passed after the
  change.

### Corpus sweep and title-specific validation

- `tools/gamate-sweep.sh` and equivalent direct read-only invocations covered all 62 locally supplied
  cartridges under both validated BIOS revisions for 1,000 frames after `$6020`: 124/124 combinations
  booted and produced nonblank video with no unsupported opcode or persistent self-loop diagnosis.
  Cartridge sizes covered 16, 32, 64, 128,
  256, and 512 KiB, including the fingerprinted 4-in-1 mapper. The report remains outside the
  repository and contains local filenames, hashes, and counters but no input bytes. All titles
  performed controller reads in this window. World Cup Soccer and Mighty Boxer exercised the UART;
  the latter produced 768 clocks under either BIOS. See `docs/COMPATIBILITY_SWEEP_ANALYSIS.md`. This
  is broad automated smoke coverage, not a claim that every title is playable or hardware-accurate.
- Tornado was the sole title without audible output during the unattended 1,000-frame sweep. It was
  investigated with per-register AY/channel and controller-read diagnostics. At its title state
  it deliberately rewrites registers 0–13 in sequence, leaving periods and volumes zero and mixer
  register 7 at `$3F`; all three synthesized channels are consequently inactive. A targeted trace
  found that the game polls controls sparsely (25 reads in 400 frames), so a six-frame Start pulse
  could be missed. A 20-frame Start pulse at frame 120 was observed once, entered gameplay under both
  BIOS revisions, and yielded
  audio in 270/400 frames with all three channels active and a peak of 30,558. Tornado's initial
  silence is therefore title-state behavior, not evidence of an AY synthesis fault.
- Further Adventures of Hannibal The Cat first produced unattended audio at frame 357 and was audible
  for 432 or 430 of 1,000 frames, depending on BIOS entry phase. A targeted 30-frame Start pulse at
  frame 120 entered gameplay under both BIOS revisions and produced audio on all three channels; an
  A-only pulse did not leave the title flow.
- Famous 7, One Million Whys, and QuizFighter first produced audio at frame 277 under both BIOS
  revisions and were respectively audible for 724, 513, and 521 frames in the current 1,000-frame
  UMC/NCR run. This strongly suggests a shared title sequence or engine timing (an inference from
  matching behavior, not a source-derived claim). Famous 7 and QuizFighter do not begin controller
  polling until frame 564; a 30-frame Start pulse at frame 600 was observed and changed their
  subsequent execution. One Million Whys polls from frame 2 and observed the same pulse, but remained
  in its current flow. The delayed observations are title sequencing, not evidence of an audio or
  input fault.
- The two BIOS-dependent final-video cases, Mini Golf and Money Maze, were isolated to inherited
  entry phase rather than memory, mapper, or rendering nondeterminism. At `$6020`, both BIOSes leave
  identical RAM and VRAM hashes, scroll/LCD control, and IRQ phase. The BIT BIOS arrives 29 CPU
  cycles (58 master clocks) later, moving the progressive LCD from row-event/clock `362/128` to
  `363/24` and shifting frame and AY oscillator/sample phase. A diagnostic-only experiment reset
  clock, LCD, IRQ, and AY phase at entry while preserving CPU, memory, registers, and cartridge
  state. Under that normalization, each game produced identical video/audio hashes, PCs, and
  activity counters across BIOSes through the targeted 300-frame experiment. That shorter result is
  retained because it describes the phase-normalization experiment rather than general catalog
  coverage. The ordinary differing hashes therefore sample slightly different execution instants
  because the diagnostic numbers frames from cartridge entry;
  normal emulation continues to preserve each real BIOS path's timing. Audio hashes for other games
  commonly differ for the same phase reason.

### CPU interrupt validation

- Focused IRQ tests now verify assertion at exactly 32,768 master clocks, persistence while masked,
  service only after the current instruction boundary, IRQ-vector and stack contents, I/B/U status
  handling, diagnostic counting, timer restart, pending-state serialization, BRK's distinct stacked
  B flag, and reset clearing. The MOS manual supplies the NMOS 6502 service semantics; Kevtris's
  physical Gamate notes supply the timer period and report that an IRQ or reset vector pull clears
  the timer/flag. The CPU is instruction-granular, so it currently performs that logical vector pull
  before advancing the seven service cycles. The exact physical clock within those cycles and
  whether a BRK vector pull has identical timer side effects still require a Gamate trace or focused
  hardware test; the tests explicitly preserve this distinction rather than claiming cycle accuracy.
- The NMOS interrupt-mask audit found and corrected delayed polling across CLI, SEI, and PLP; RTI
  applies its restored mask immediately. The then-current 58-cartridge/two-BIOS/1,000-frame matrix was
  116/116. This validates compatibility and the tested CPU boundary cases, but not
  the NCR 65CX02's unmeasured interrupt-vector bus cycle.
- BRK cartridge-callback matrix: purpose-written BRK and `$6026` callback programs were installed
  only in private in-memory cartridge copies, never in local ROM/BIOS files. The
  `gamatebiosbrk` checker ran 65,536 cases for each of UMC, Bit, and the independently authored SWK
  BIOS: all 64 P combinations, all 256 S values, callback enabled and disabled, and direct plus
  absolute-JMP callback forms. A controlled `S=$FF` capture checked the BRK pushed status, low PC,
  and high PC; the matrix checked PC/stack restoration, entry P to post-RTI P, entry A/Y restoration,
  callback-modified X, `$0B` callback-counter behavior, and zero added hardware-IRQ/NMI diagnostics.
  This establishes emulator-level BRK vector and callback behavior against both authentic revisions
  and the replacement BIOS. It does not establish physical BRK/timer side effects, arbitrary callback
  reentrancy, callback-modified stack aliases, or nested interrupts. No authentic or commercial
  firmware instruction sequence or cartridge payload was copied or retained.

### LCD boundary validation

- LCD stop/blank boundary tests now distinguish LCDcon E from N using Kevtris's measured register
  behavior. E freezes the internal 162-clock pass and row-event position because the physical pixel,
  row, frame, and inversion clocks stop; clearing E resumes that position. N continues refresh while
  emitting zero pixel data, so a plane pass completed before mid-line blanking remains accumulated.
- The special Y-scroll/window audit corrected two mappings against the same physical notes. Values
  `$C8-CF`, `$D8-DF`, `$E8-EF`, and `$F8-FF` now use the ordinary row-zero origin instead of
  repeating row zero on every LCD line. For `$D0-D7`, `$E0-E7`, and `$F0-F7`, the low three bits now
  remove leading rows from the fixed `$F8-FF` area in the measured order (F0 exposes eight rows, F1
  seven, through F7 one), then normal rows resume; the fixed portion ignores X scroll. LCDcon W's
  explicit 16-row `$D0-DF` window takes precedence for the top of the display even with a special Y
  value. Pixel-level tests cover these boundaries. The post-change 116-case sweep passed, and none
  of its frame-300 video/audio/PC lines changed, consistent with Kevtris's observation that known
  games may not use the special window behavior during ordinary execution.

### UART validation

- The UART now follows Kevtris's measured register behavior independently of any future frontend
  link transport. A write to `$4400-$47FF` loads the transmitter and immediately exposes bit 7.
  Every read or write at `$4C00-$4FFF` clocks one MSB-first transmit bit; after the eighth clock the
  data line remains low until another byte is loaded. The explicit `gamateUartReceiveBit` boundary
  supplies one external rising receiver clock and data bit, shifts MSB-first, latches the byte for
  `$4800-$4BFF`, and requests NMI after eight clocks. Kevtris supplies the Gamate-specific register,
  bit-order, clock, and NMI observations; the MOS manual supplies the CPU fact that NMI ignores I
  and vectors through `$FFFA`. Our instruction-granular CPU gives a pending NMI priority over IRQ at
  the next instruction boundary and does not apply the Gamate IRQ timer's IRQ-vector-clear side
  effect to NMI. Tests cover receive assembly, NMI stack/vector behavior and priority, reset, and
  serialization. State format version 4 includes in-flight transmit/receive state and a pending NMI.
  Standalone emulation still receives zero unless a caller injects link bits: peer transport,
  electrical timing, and exact NMI/IRQ collision timing are not yet modeled or claimed.

## Local performance experiments and validation

### Clock and AY scheduling

- The performance pass used local GNU `gprof` sampling of a 2,000-frame Brick Blaster run, not code
  from another emulator. It identified `gamateRunClocks` as roughly 75% of sampled runtime before
  optimization. A 5,000-frame run dropped from 6.32 to 4.72 seconds on the development system after
  batching master-clock work to the next observable AY/audio/IRQ/LCD/frame event. Before/after
  1,000-frame `gamateboot` reports for Brick Blaster, Tornado, Money Maze, and Mini Golf were compared
  byte-for-byte; their video/audio hashes, machine diagnostics, and reported state remained exact.
  These measurements justified only event batching, an avoidable-ROM-modulo guard, and a direct
  raw-palette frontend path when both presentation filters are disabled; no timing was omitted.
- A second profile after link integration still placed clock-event processing first. AY tone, noise,
  and envelope periods are now derived once on reset/load and their relevant register writes instead
  of being rebuilt on every instruction's clock advance. They remain derived runtime values outside
  the state format. This reduced the same 5,000-frame Brick Blaster benchmark from about 4.80 to 4.69
  seconds with exact output. CMake's official `CheckIPOSupported` module documentation
  (<https://cmake.org/cmake/help/latest/module/CheckIPOSupported.html>) was used while evaluating
  release IPO/LTO. Once the event-free fast path was present, otherwise identical local GCC builds
  measured about 4.29 seconds both with and without IPO. It was therefore not enabled in the final
  build, avoiding extra release-toolchain risk for no demonstrated gain. No source-level emulator
  implementation was consulted.
- The same profile motivated an event-free fast path for the overwhelmingly common case where one
  CPU instruction crosses no AY, audio-sample, IRQ, LCD-row, or frame boundary. It advances exactly
  the same counters once and falls back to the ordered event loop at every boundary. Together with
  cached AY periods, the release build at the time reduced the 5,000-frame Brick Blaster benchmark from
  about 4.80 to 4.29 seconds (approximately 10.6%). The batched-versus-single-clock equivalence test,
  four byte-identical 1,000-frame game reports, and the complete 116-case/two-BIOS 1,000-frame sweep
  all passed after this second pass.
- A follow-up local `gprof` profile of the production machine core used 5,000 unattended frames
  including boot in Brick Blaster and World Cup Soccer with the UMC BIOS. `gamateRunClocks`
  accounted for approximately 61% and 55% of sampled time, respectively; sampling and compiler
  inlining limit the attribution. The event loop now bounds the step by other device events before
  calculating the next sample deadline, and divides only if that step can reach the sample. Event
  processing order and serialized state remain unchanged. Batched-versus-single-clock tests cover
  simultaneous device events, pending NMI, in-flight UART, sample phases, and sample rates from 1
  through the maximum 32-bit value. Sixteen 1,000-post-entry-frame comparisons across eight titles,
  both BIOSes, the 32/64/128/256/512 KiB size classes, and the 4-in-1 matched full-frame
  video/audio hashes, activity counts, PC, and serialized-state hashes. Baseline and optimized
  1,000-frame reports also matched byte-for-byte across the 62-cartridge/two-BIOS sweep; both
  completed 124/124 cases. After correctness checks, seven alternating uninstrumented
  5,000-post-entry-frame benchmark pairs with no input and the UMC BIOS measured
  median times of 4.2326 versus 4.2012 seconds for Brick Blaster and 4.3087 versus 4.2623 for World
  Cup Soccer, improvements of 0.74% and 1.08%. These small gains are host-specific and do not
  establish ARM performance. This work used local experiments and no external emulator source.

- The clock loop was re-profiled with the current core after the later bus-path experiments. A
  temporary counter build ran all 62 cartridges with the UMC BIOS for 2,000 post-entry frames per
  cartridge and the repeated `controller_cycle` input schedule. All 62 video, audio, RAM, VRAM, PC,
  cycle, clock, and AY summaries matched the uninstrumented runner. The event-free branch handled
  1,320,206,387 of 1,948,970,103 clock advances (67.74%); the other 628,763,716 calls (32.26%) used
  the event loop, which averaged 1.984 substeps per fallback call. Of 1,247,278,958 event-loop
  substeps, 78.69% advanced at most four clocks and 98.91% at most eight. The loop processed 599.5
  million AY tone edges, 136.3 million noise edges, 2.18 million envelope edges, and 118.1 million
  audio samples; it also processed 67.35 million LCD row edges, 332,493 IRQ edges, and 149,668 frame
  edges. These are instrumented software-workload counts, not timer measurements; counters and
  reports remained temporary. A separate temporary `gprof` build of 2,000-frame UMC runs in Brick
  Blaster and World Cup Soccer attributed 55.5% and 59.3% of sampled runtime to `gamateRunClocks`,
  respectively, followed by `gamateCpuStep` at 17.1% and 13.6%, and `gamateRead` at 9.6% and 11.4%.
  Sampling is coarse and host/compiler-specific. Together, the results point to the event loop's
  short AY-driven steps as the main remaining place to investigate; they do not yet identify a safe
  transformation with a predicted net gain. Temporary profiling code was checked against the
  uninstrumented summaries; no profiling code or generated data was retained, and no external
  emulator source or implementation was consulted or copied.
- To characterize why the event-free branch misses, a second temporary counter build classified
  each fallback by the first failing condition in the predicate. Of 628,763,716 fallbacks, 67.90%
  first failed an AY tone comparison, 11.04% the noise comparison, 13.69% the audio-sample deadline,
  and 7.31% the LCD-row deadline; envelope, IRQ, and frame checks together accounted for the
  remaining 0.07%. The original tone-check loop evaluated all three channels even after finding a
  failed comparison. A temporary short-circuit check ordered channels 2, 1, then 0, matching the
  measured descending tone-edge counts (232.4M, 188.0M, and 179.1M). Three alternating full-corpus
  UMC rounds at 2,000 repeated-input frames matched baseline summaries for all 62 cartridges in
  every round (186/186 pairs) and measured 107.438/106.962 seconds, 107.460/106.884 seconds, and
  107.368/106.947 seconds (baseline/candidate), for gains of 0.444%, 0.536%, and 0.392% (0.457%
  mean). The short-circuit order was applied in the core. All four CTest targets passed, and the
  candidate matched output/state summaries across all 62 cartridges with each of UMC, Bit, and SWK
  at 2,000 frames (186/186 pairs). This is a small local host/compiler/workload gain; other targets
  remain unmeasured. The temporary profiling code and harnesses were not retained; the local BIOS
  and cartridge corpus was read-only, and no external emulator source or implementation was
  consulted or copied.
- Noise-period check ordering was then compared with the retained tone-first predicate. A
  short-circuit candidate checked the noise deadline first, followed by AY tone channels 2, 1, and 0.
  Across three alternating 2,000-frame UMC corpus rounds, all 62 cartridge summaries matched in
  each round (186/186 pairs); aggregate times were 106.807/106.161 seconds, 106.783/106.073 seconds,
  and 106.823/106.121 seconds (tone-first/noise-first), gains of 0.605%, 0.664%, and 0.657% (0.642%
  mean). The noise-first order was applied. All four CTest targets passed, and output/state summaries
  matched the tone-first baseline across all 62 cartridges under UMC, Bit, and SWK at 2,000 frames
  (186/186 pairs). The gain is small and specific to the tested host, compiler, and workload; other
  targets remain unmeasured. No external emulator source or implementation was consulted or copied.
- A sample-deadline candidate delayed computing `sampleAfter` until after noise, tone, envelope,
  IRQ, LCD, and frame checks passed, so calls already headed to the event loop would avoid the
  64-bit multiply/add. It matched all 62 UMC cartridge summaries in three alternating 2,000-frame
  rounds (186/186 pairs), including audio and video hashes, but was slower than the retained
  noise-first version by 6.303%, 6.389%, and 6.471%. The repeated regression indicates that the
  nested fast-path structure costs more than the skipped arithmetic saves on this compiler and
  workload. The candidate was not retained; no sample timing or event-loop behavior changed.
  Temporary sources, harnesses, and timing reports remained outside the repository, and no external
  emulator source or implementation was consulted or copied.
- The LCD-row deadline was also moved to the first fast-path predicate position, ahead of the noise,
  tone, and sample checks. Three alternating 2,000-frame UMC corpus rounds matched all 62 cartridge
  summaries (186/186 pairs) and measured gains of 0.212%, 0.236%, and 0.403% over noise-first order
  (0.284% mean). The LCD-first ordering was applied. All four CTest targets passed, and output/state
  summaries matched across all 62 cartridges under UMC, Bit, and SWK at 2,000 frames (186/186 pairs).
  These results are specific to the tested host, compiler, and workload; other targets remain
  unmeasured. No external emulator source or implementation was consulted or copied.

### LCD row expansion

- A further local performance experiment grouped pixels by source byte within each existing LCD
  row-latch event, without changing the three-pass timing or per-pixel diagnostic read accounting.
  The existing physical LCD measurements above specify the row and plane behavior; no external
  emulator implementation was consulted or copied. Synthetic progressive-row tests compare against
  the independent snapshot renderer for all 256 horizontal scroll values in nine combinations of
  row, vertical scrolling, window, plane swap, and blanking, including byte and row wrapping. They
  also check diagnostic read counts and read-before-write coverage for unaligned scrolling. Sixteen
  1,000-post-entry-frame comparisons across eight titles, both BIOSes, the 32/64/128/256/512 KiB
  size classes, and the 4-in-1 matched full-frame video/audio hashes, activity counts, PC, and
  serialized-state hashes. Baseline and optimized 1,000-frame sweep reports matched byte-for-byte
  across all 62 titles and both BIOSes, with 124/124 cases passing in each. Three titles under both
  BIOSes also produced identical 1,000-frame reports with VRAM coverage diagnostics enabled.
  LCD-focused tests passed with undefined-behavior sanitization; an `-O1` full-unit sanitizer run
  failed the indirect-JMP/open-bus assertion on both the original and modified cores without a
  sanitizer diagnostic. The later CPU bus-order correction described above resolves this
  compiler-dependent ordering issue. The standard release tests passed. After correctness checks,
  seven alternating uninstrumented 5,000-post-entry-frame benchmark pairs with no input and the UMC
  BIOS measured median times of
  4.1855 versus 3.8319 seconds for Brick Blaster and 4.2678 versus 3.9250 seconds for World Cup
  Soccer, improvements of 8.45% and 8.03%. These local measurements do not establish ARM
  performance or additional physical accuracy.

### CPU and bus dispatch

- A local `gprof` profile of 5,000 unattended post-entry Brick Blaster frames with the UMC BIOS
  attributed approximately 53.6% of sampled time to `gamateRunClocks`, 24.3% to `gamateCpuStep`, and
  14.7% to `gamateRead`; sampling and inlining limit attribution. The read dispatcher now checks
  cartridge and BIOS ranges before the lower-address peripheral ranges, retaining RAM first and
  preserving protection, mapper, diagnostic, open-bus, and peripheral effects. Focused synthetic
  tests cover the affected region boundaries, and the CPU pointer-read ordering correction above
  fixes a separate compiler-dependent bus-order issue. Sixteen 1,000-post-entry-frame comparisons
  across eight titles, both BIOSes, the 32/64/128/256/512 KiB size classes, and the 4-in-1 matched
  video and audio hashes accumulated for every frame, activity counts, PC, and final serialized-state
  hashes. Baseline and candidate 1,000-frame sweep reports matched byte-for-byte across all 62
  titles and both BIOSes, with 124/124 cases passing in each; three titles with both BIOSes also
  matched with RAM and VRAM coverage enabled. The standard tests, the external 6502 functional test,
  and the full `-O1` undefined-behavior sanitizer unit run passed. After correctness checks, seven
  alternating uninstrumented 5,000-post-entry-frame benchmark pairs with no input and the UMC BIOS
  measured median times of 3.8327 versus 3.6208 seconds for Brick Blaster and 3.9225 versus 3.6934
  for World Cup Soccer, improvements of 5.53% and 5.84%. The local experiments used read-only
  user-supplied BIOS and cartridges without retaining their payloads, and no external emulator
  source was consulted or copied. These results do not establish ARM performance, exhaustive
  compatibility, or new physical hardware accuracy.
- A temporary out-of-tree counter build captured implied-opcode-fetch hits, group-1 and group-2
  addressing modes, branch outcomes by opcode, and `gamateRead` address regions/high bytes during the
  same 62-cartridge, 1,000-post-entry-frame `controller_cycle` workload under UMC, Bit, and SWK.
  All 186 runs passed. Counters include BIOS startup and post-entry execution. Across all runs,
  the implied-fetch helper matched 245,838,503 of 3,460,759,668 fetched opcodes (7.10%); `$88` was
  the largest individual match (3.12%), followed by `$CA` (0.95%), `$C8` (0.76%), and `$0A` (0.70%).
  Group-1 mode 3 (absolute) was 46.1% of UMC calls and 46.6% for SWK; group-2 mode 2 (accumulator)
  was 44.2% for UMC and 52.2% for SWK. The most frequent reads were BIOS space (64.5% UMC/Bit,
  64.7% SWK), cartridge/protection space (23.2%/23.1%), and RAM (12.0%/11.9%). The hottest read
  page was `$F2xx` for UMC/Bit (58.2% of reads) and `$F1xx` for SWK (58.6%).
- To see whether read-region mix changes later in play, the UMC capture was extended to 2,000
  post-entry frames over the same 62-cartridge corpus. The existing 1,000-frame `controller_cycle`
  schedule was repeated in frames 1,001–2,000. A 1,000-frame Box Forum run reproduced its saved
  read-region counters exactly, confirming the schedule. Including BIOS startup, the 1,000-frame
  corpus had 3,128,754,310 reads: 64.54% BIOS space, 23.19% cartridge/protection, 11.98% RAM, and
  0.29% other regions. The 2,000-frame corpus had 5,315,278,657 reads: 56.15% BIOS, 31.55%
  cartridge/protection, 11.88% RAM, and 0.42% other. Subtracting the matching 1,000-frame totals
  isolates the added interval: its 2,186,524,347 reads were 44.15% BIOS, 43.51% cartridge/protection,
  11.74% RAM, and 0.59% other. BIOS read share declined in 56 of 62 cartridges (median change
  -7.88 percentage points), so the aggregate shift is broad across the corpus. These are software
  workload measurements, not evidence about physical use; reports stayed in temporary storage and
  no BIOS or cartridge data was retained.
- This longer workload was then used to test read-dispatch changes. Moving the BIOS-space check
  ahead of cartridge dispatch, while retaining the common completion path for open bus and
  watchpoints, matched outputs in all 186 UMC pairs and measured 0.62%, 0.53%, and 0.55% aggregate
  gains over three alternating 2,000-frame rounds (0.57% average). Next, the protected cartridge
  path read directly from the resolved mapper offset, retaining protection fallback, ROM coverage
  diagnostics, watchpoint handling, and open-bus updates. Compared with BIOS-first dispatch, this
  matched all outputs and measured 5.42%, 5.20%, and 5.33% gains (5.32% average); it was faster on
  all 62 cartridges in the first round and 61 in each of the next two. The combined candidate
  matched the baseline's video, audio, RAM, VRAM, PC, cycle, master-clock, and AY summaries across
  all 62 cartridges with each of UMC, Bit, and SWK at 2,000 frames (186/186 pairs). All four CTest
  targets passed. These are local host measurements; other compilers and targets remain unmeasured.
  The read-path experiments used the local user-supplied corpus read-only, kept reports under
  temporary storage, and consulted or copied no external emulator source or implementation.
- The 2,000-frame UMC read profile attributed 819,493,687 cartridge reads to plain 32 KiB ROMs,
  812,923,441 to ordinary banked ROMs, and 44,033,274 to the 4-in-1; plain 16 KiB ROMs accounted
  for another 523,896. Temporary `romOffset()` early returns were tested for plain ROMs of at least
  32 KiB and for the fixed lower window on ordinary banked ROMs. The combined version measured
  +0.02%, -0.06%, and -0.21% over three 2,000-frame UMC rounds (candidate faster is positive).
  Testing the paths separately was also slower: plain-only measured -0.13%, -0.29%, and -0.35%;
  banked-only measured -0.18%, -0.12%, and -0.09%. All 186 UMC output pairs matched for each
  candidate. None was retained. These local measurements do not establish performance on other
  compilers or targets; harnesses and reports remained under temporary storage, and no external
  emulator source or implementation was consulted or copied.
- A direct BIOS-array read (`g->bios[address & 0x0FFF]`) was compared with the existing `readValue()`
  call after the BIOS range check, using the same 62-cartridge UMC, repeated-input, 2,000-frame
  workload. All 186 output pairs matched, but aggregate timing changes were +0.05%, -0.19%, and
  -0.09% across three alternating rounds (candidate faster is positive), averaging about 0.08%
  slower. The direct BIOS read was not retained. The experiment used temporary harnesses and reports;
  no external emulator source or implementation was consulted or copied.
- A temporary `gamateRead()` candidate replaced calls to `readValue()` with direct reads or fixed
  values after the dispatch had already established the RAM, BIOS, `$4000`, `$4400`, `$4800`,
  `$4C00`, and VRAM-data ranges. It retained the cartridge fast path, UART clock and VRAM increment
  side effects, diagnostics, watchpoints, and shared open-bus completion. All 62 cartridges matched
  baseline output summaries in each of three alternating UMC rounds at 2,000 repeated-input frames
  (186/186 pairs). Aggregate timing was 107.525/107.525 seconds, 107.419/107.501 seconds, and
  107.470/107.661 seconds (baseline/candidate), corresponding to 0.000%, -0.077%, and -0.177%
  change with positive meaning faster; mean change was about 0.085% slower. The candidate was not
  retained. Removing the calls did not produce a measurable gain, consistent with the compiler
  already simplifying the known-range `readValue()` calls; this result applies only to the tested
  compiler, host, and workload. The experiment used temporary sources, harnesses, and reports with
  the local user-supplied corpus read-only. No external emulator source or implementation was
  consulted or copied.
- A temporary write counter profiled the same 62-cartridge UMC corpus for 2,000 post-entry frames,
  repeating the 1,000-frame `controller_cycle` schedule. Of 140,626,703 writes, 73.88% targeted
  RAM, 25.20% the LCD/VRAM register range, 0.19% AY registers, and the remaining 0.73% UART,
  protection, mapper, or other addresses. The RAM path is already first in `gamateWrite()`. About
  62.95% of LCD/VRAM-range writes targeted the VRAM data port. Moving the LCD branch ahead of the
  rare AY/UART branches matched outputs across all 186 UMC pairs and measured 0.17%, 0.04%, and
  0.34% faster over three alternating 2,000-frame rounds (0.18% average). A direct `$5007` port
  shortcut inside that branch added no measurable gain: +0.05%, +0.02%, and -0.03% (0.01% average).
  The LCD branch was moved ahead of AY/UART handling; the direct data-port shortcut was not kept.
  Counters and reports stayed under temporary storage. These are local workload measurements, not
  hardware usage evidence; no external emulator source or implementation was consulted or copied.
- Branch outcomes varied by branch opcode. UMC/Bit `$90` BCC was taken without crossing a page on
  99.41% of calls, while `$D0` BNE was taken without crossing on 92.42%, not taken on 4.63%, and
  taken across a page on 2.95%. SWK's corresponding `$D0` shares were 92.43%, 4.77%, and 2.80%.
  Thus opcode frequency alone does not predict the branch helper's fast/slow paths. Region, mode,
  and outcome counters were added only to temporary diagnostic sources; a Box Forum UMC smoke run
  matched the existing runner's normal report with profile lines removed. These counts characterize
  this software corpus and input schedule, not physical use or performance. Per-run outputs and the
  aggregate histogram remain under temporary storage; no diagnostic instrumentation or generated
  report was added to the repository, and no external emulator source was consulted or copied.

### Opcode-frequency dispatch

- A temporary opcode counter in an out-of-tree diagnostic build counted fetched opcodes across all
  62 cartridges in the local user-supplied collection. Each run used the UMC BIOS and the existing
  1,000-post-entry-frame `controller_cycle` input schedule. The aggregate included BIOS boot and
  post-entry execution, totaling 1,152,532,814 fetched opcodes. The most common were `$A5` LDA zero
  page (25.303%), `$90` BCC (24.474%), `$C9` CMP immediate (24.434%), `$D0` BNE (5.748%), and `$88`
  DEY (3.138%). The count is a software workload profile, not evidence about typical physical
  controller use or a hardware measurement.
- Since `$A5` and `$C9` accounted for nearly half of fetched opcodes and previously went through the
  generic group-1 decoder, direct fast paths were compared with that decoder. The `$A5` path retains
  its zero-page fetch/read, Z/N updates, and three-cycle result; `$C9` retains its immediate fetch,
  compare flags, and two-cycle result. An additional `$90` path invokes the existing branch helper
  before grouped and general opcode dispatch. No bus, branch, or cycle behavior was intentionally
  changed. Temporary production harnesses ran the same 1,000-frame controller-cycle workload; video,
  audio, RAM, VRAM, PC, cycle, master-clock, and AY summaries matched for every compared game.
- Across one paired run per cartridge, the `$A5`/`$C9` fast paths reduced aggregate runtime from
  67.322 to 65.376 seconds for the 62-game corpus, with the candidate faster on 61 games. Three
  alternating full-corpus rounds then compared that version against the combined `$90`/`$A5`/`$C9`
  paths. The `$90`-first candidate reduced aggregate runtime by 0.80%, 0.97%, and 1.10% in the three
  rounds (0.95% average per-game improvement) and added 48 text bytes. Outputs matched in all 186
  pairs. These are local host timings; they do not establish speed on ARM or other targets.
- To decide fast-path ordering, the `$90`-first form was compared against `$A5`-first while keeping
  `$C9` third. Three more alternating full-corpus rounds matched outputs in all 186 pairs. `$90`-first
  was faster in all three aggregate rounds and on 51 of 62 games on average, by about 0.30%; this
  small result is host- and compiler-specific. The measured ordering is therefore `$90`, `$A5`, `$C9`,
  despite `$A5`'s slightly higher raw frequency. Source-order frequency alone did not predict the
  fastest generated path, and simply moving a `switch` case had previously produced identical
  machine code.
- `$D0` BNE was tested as a further fast path in two positions: immediately after the `$C9` path,
  before grouped dispatch, and after grouped dispatch immediately before the general `switch`. Three
  alternating full-corpus UMC/controller-cycle rounds matched baseline output for all 186 runs per
  candidate. The `$C9`-adjacent placement was slower by 0.35%, 0.35%, and 0.42% per round (0.38%
  average paired per-game regression) and added 16 text bytes. The pre-switch placement was slower by
  0.13%, 0.27%, and 0.20% (0.21% average paired per-game regression) and added 116 text bytes. It
  was the less costly placement but still slower in aggregate and on 51 of 62 games. Neither
  candidate was retained; `$D0` remains in the general switch. These are local host results and do
  not establish behavior on another compiler or target.
- Final validation passed all four standard CTest targets and the 1,000-frame, 62-cartridge sweep
  under both UMC and Bit BIOSes (124/124). Counter builds and benchmark harnesses were temporary;
  no ROM or BIOS bytes or generated reports were retained in the repository. No external emulator
  implementation or source code informed or was copied for this experiment.
- The same counter experiment was repeated for all 62 cartridges under UMC, Bit, and the
  independently authored SWK BIOS, each with the same 1,000-frame controller-cycle schedule. All
  186 runs passed. Counts include BIOS startup and all post-entry frames, matching the original UMC
  methodology; the UMC total exactly reproduces its earlier 1,152,532,814-opcode result. Bit totaled
  1,152,532,310 opcodes, only 504 fewer than UMC. SWK totaled 1,155,694,544, about 0.27% more. Across
  all three BIOSes the runs executed 3,460,759,668 fetched opcodes. Top pooled frequencies and the
  per-BIOS counts are:

  | Opcode | UMC count (share) | Bit count (share) | SWK count (share) | Pooled count (share) |
  | --- | ---: | ---: | ---: | ---: |
  | `$A5` | 291,630,609 (25.303%) | 291,630,527 (25.303%) | 291,942,763 (25.261%) | 875,203,899 (25.289%) |
  | `$90` | 282,068,296 (24.474%) | 282,068,212 (24.474%) | 282,323,565 (24.429%) | 846,460,073 (24.459%) |
  | `$C9` | 281,613,790 (24.434%) | 281,613,690 (24.434%) | 281,809,353 (24.384%) | 845,036,833 (24.418%) |
  | `$D0` | 66,247,957 (5.748%) | 66,247,890 (5.748%) | 67,912,226 (5.876%) | 200,408,073 (5.791%) |
  | `$88` | 36,170,975 (3.138%) | 36,170,948 (3.138%) | 35,535,175 (3.075%) | 107,877,098 (3.117%) |
  | `$8D` | 22,360,900 (1.940%) | 22,360,892 (1.940%) | 22,717,115 (1.966%) | 67,438,907 (1.949%) |
  | `$AD` | 13,196,238 (1.145%) | 13,196,176 (1.145%) | 13,290,437 (1.150%) | 39,682,851 (1.147%) |
  | `$F0` | 11,896,825 (1.032%) | 11,896,787 (1.032%) | 11,175,124 (0.967%) | 34,968,736 (1.010%) |
  | `$CA` | 10,627,485 (0.922%) | 10,627,479 (0.922%) | 11,556,212 (1.000%) | 32,811,176 (0.948%) |
  | `$C8` | 8,595,568 (0.746%) | 8,595,562 (0.746%) | 9,146,420 (0.791%) | 26,337,550 (0.761%) |
  | `$C5` | 8,468,671 (0.735%) | 8,468,664 (0.735%) | 8,577,169 (0.742%) | 25,514,504 (0.737%) |
  | `$0A` | 8,109,658 (0.704%) | 8,109,636 (0.704%) | 8,033,974 (0.695%) | 24,253,268 (0.701%) |
  | `$B1` | 6,256,241 (0.543%) | 6,256,239 (0.543%) | 6,815,227 (0.590%) | 19,327,707 (0.558%) |
  | `$85` | 5,958,667 (0.517%) | 5,958,725 (0.517%) | 5,519,971 (0.478%) | 17,437,363 (0.504%) |
  | `$A9` | 5,518,914 (0.479%) | 5,518,961 (0.479%) | 5,475,602 (0.474%) | 16,513,477 (0.477%) |
  | `$4C` | 4,459,151 (0.387%) | 4,459,148 (0.387%) | 5,884,306 (0.509%) | 14,802,605 (0.428%) |

- The exact full 256-opcode histogram, including per-BIOS counts and shares, was written to a
  temporary TSV for this analysis and was not added to the repository. The top three remain `$A5`,
  `$90`, and `$C9` on each BIOS, so the UMC-only trace did not misidentify the common dispatch paths.
  SWK raises `$D0` BNE from 5.75% to 5.88% and `$4C` JMP absolute from 0.39% to 0.51%; other
  displayed shares remain close. BIOS choice does not materially change the frequency case for the
  existing fast paths. Because counts include BIOS startup, small differences are whole-run
  workload differences, not a separately measured post-entry game-only distribution.
- The first implied-fetch optimization prototype replaced the mask-plus-switch classifier with a
  32-byte bitmap for the same 22 opcodes. The all-BIOS profile above shows that this helper matches
  7.10% of fetched opcodes across the corpus, so most calls previously took its negative path. Three
  alternating full-corpus production-harness rounds under UMC measured aggregate time changes of
  64.842 to 64.520 seconds, 65.242 to 64.533 seconds, and 64.800 to 64.457 seconds, for average
  per-game improvement of 0.64% (faster on 53 games, slower on 8; one tie). The helper's benchmark
  workload was 62 cartridges with 1,000 controller-cycle frames each, including BIOS startup. Video,
  audio, RAM, VRAM, PC, cycle, master-clock, and AY summaries matched in all 186 UMC pairs; a separate
  baseline-versus-bitmap parity run matched all 62 cartridges under each of UMC, Bit, and SWK (186
  pairs total). The bitmap build's text section was 350 bytes smaller in the same local build. All
  four CTest targets passed. This was the first measured alternative to the original classifier;
  performance on other compilers and targets, including ARM, is unmeasured. The experiment used the
  local user-supplied BIOS and cartridge corpus read-only, retained only summary outputs under
  temporary storage, consulted no external emulator source, and copied no external implementation.
- A 256-byte direct boolean table was then compared with that bitmap using three alternating
  full-corpus UMC rounds, with 1,000 controller-cycle frames per cartridge. Aggregate runtime was
  64.497 versus 63.993 seconds, 64.678 versus 64.078 seconds, and 64.418 versus 64.039 seconds
  (bitmap versus direct table), a 0.77% average gain. Paired output summaries matched for every
  cartridge in all 186 comparisons. A separate comparison across all 62 cartridges under each of
  UMC, Bit, and SWK also matched in all 186 pairs. The direct table's text section was 240 bytes
  larger than the bitmap's, but 110 bytes smaller than the original mask-plus-switch implementation.
  All four CTest targets passed with the direct table in the core. These local measurements support
  the direct table on the tested compiler and host; performance on other compilers and targets,
  including ARM, is unmeasured. The runs used the local user-supplied BIOS and cartridge corpus
  read-only, retained summary outputs only under temporary storage, and consulted or copied no
  external emulator source or implementation.
- Group-1 absolute (mode 3) accounted for 46.1% of instrumented group-1 calls in the UMC corpus
  profile. The opcode histogram shows that mode-3 instructions were 3.61% of all fetched opcodes:
  `$8D` STA absolute was 1.940%, `$AD` LDA absolute 1.145%, and `$CD` CMP absolute 0.409%; all other
  mode-3 operations together were about 0.115%. A temporary specialization that handled mode 3
  directly inside `group1()` matched the existing output summaries across all 62 cartridges in
  three UMC/controller-cycle rounds, but aggregate runtime changed by only +0.10%, +0.20%, and
  -0.04% (candidate faster is positive), too small and inconsistent to retain. A second temporary
  candidate added direct handling for `$8D`, `$AD`, and `$CD` inside `group1()`; it also matched all
  outputs and measured +0.08%, +0.18%, and +0.31% across three full-corpus rounds, about +0.19% on
  average. The small aggregate change did not justify adding three more opcode checks to the group-1
  hot path, so neither candidate was retained. These local UMC measurements do not establish gains
  on other compilers or targets. The runs used local user-supplied content read-only; harnesses and
  reports stayed in temporary storage, and no external emulator source or implementation was
  consulted or copied.
- Group-2 accumulator mode accounted for 44.2% of instrumented group-2 calls under UMC and 52.2%
  under SWK, while its four opcodes were about 1.00% of all fetched opcodes under UMC/Bit and 1.06%
  under SWK. `$0A` ASL was the largest at 0.70% of opcodes, followed by `$4A` LSR at 0.25%; `$6A`
  ROR was 0.04% and `$2A` ROL was below 0.01%. Since `group2()` already handles accumulator mode
  before its other address modes, a temporary `$0A` specialization was tested inside that branch to
  bypass the generic shift-operation selection. The candidate matched output summaries across all
  62 cartridges in three UMC/controller-cycle rounds, but measured +0.01%, +0.13%, and -0.25%
  (candidate faster is positive), averaging about 0.04% slower. It was not retained. These local
  measurements do not establish performance on other compilers or targets. The experiment used
  local user-supplied content read-only; its harness and reports remained in temporary storage, and
  no external emulator source or implementation was consulted or copied.

### Frontend presentation

- `swk 5x6 font` bitmap by Ry, supplied in this conversation. Status: user-authored font, licensed
  GPL-2.0-or-later with the project. The 5×6 uppercase A–Z glyphs were extracted from its 7-column
  character grid and embedded as pixel masks for the standalone menu. The SDL renderer draws those
  pixels directly, so its logical-size scaling enlarges them without interpolation. The image
  contains no lowercase letters, digits, or punctuation; the six numeric glyphs used for scale
  choices were drawn locally to match its style. Menu labels use uppercase letters, spaces, and
  those digits. The bitmap itself is not copied into the repository.

- A frontend presentation pass used the purpose-written libretro integration workload, which cycles
  raw output, every ghosting level, every redraw-flicker level, live option transitions, palettes,
  and contrast states. The filtered renderer now has separate flicker-only and ghosting-only loops;
  the raw path seeds filter history once when a filter is enabled instead of rewriting two history
  buffers every frame. Two interleaved ten-run samples measured 14.678/14.628 seconds before and
  14.527/14.585 seconds after on the development system, about a 0.7% improvement for the complete
  mixed emulation-and-presentation test rather than a display-only claim. A conditional test hash
  covered all 487 delivered frames and matched exactly at `6C6C28E5` before and after. No external
  emulator implementation or source code informed these changes.

### NEON presentation and LCD rendering experiments

- The experiments ran on an AArch64 host. The direct synthetic and presentation harnesses used the
  same C compiler flags (`-O3 -march=armv8-a+simd`); baseline and candidate game comparators both
  used `-O3` with the toolchain's native AArch64 target. Inputs were deterministic, and reports
  compared output hashes and serialized state. Reports and harnesses stayed under `/tmp`; local
  user-supplied BIOS and cartridge files were read-only. No external emulator source or
  implementation informed or was copied for this work.
- **Flicker-only output completion — kept.** `reduceFlickerNeon()` already vectorized flicker
  history, but its following level-buffer and palette-output pass was scalar. The candidate vector
  stores eight levels and maps eight palette indices per iteration. Nine alternating 3,000-frame
  flicker-only runs measured median times of 0.153731 seconds before and 0.078436 seconds after, a
  48.66% median paired gain. Every pair matched both the output hash and full presentation-state
  hash. The presentation test also compares filtered output and state against its scalar reference;
  an added raw-mode assertion checks palette mapping for every framebuffer pixel.
- **Raw palette table lookup — rejected.** Replacing the raw renderer's compare-and-select chain
  with NEON byte-table lookups produced identical hashes, but nine alternating 30,000-frame pairs
  measured median runtimes of 0.189759 seconds before and 0.188294 seconds after (0.77% by ratio of
  medians; 1.07% median paired gain), with individual results fluctuating around zero. The extra
  lookup path was not retained.
- **Unaligned progressive LCD expansion — kept.** The core and snapshot renderers now form each
  eight-pixel output group from one or two source bytes, avoiding scalar per-pixel extraction when
  horizontal scroll starts inside a source byte. A synthetic active-LCD comparison covered all 256
  horizontal scroll values and eight combinations of blanking, plane swap, window, and row
  increment (2,048 cases); frame-buffer and LCD-accumulator hashes matched the scalar baseline.
  Nine alternating 5,000-frame synthetic clock runs measured 0.567197 seconds before and 0.532031
  seconds after (6.20% median runtime gain). More relevantly, a no-input 1,000-post-entry-frame
  comparison covered all 62 local cartridges under UMC, Bit, and built-in SWK (186 pairs). Every
  frame's video and audio hashes and each final serialized machine state matched. Median paired
  runtime gains were 1.69% for UMC, 1.73% for Bit, and 1.83% for SWK; the combined median paired gain
  was 1.76%. The one-pass timings showed 10 slower UMC cases, five slower Bit cases, and two slower
  SWK cases. Seven-pair follow-ups for the four largest UMC outliers measured gains of 2.44%, 1.26%,
  2.16%, and 1.69%, with exact output/state matches in every run. The complete 10-target CTest suite
  passed.
- **Head-to-head tile traversal reorder — rejected.** Making the 4×4 composition loop x-major rather
  than y-major kept its scalar layout test exact and was faster in eight of nine 30,000-composition
  pairs. The median saving was approximately 0.20 microseconds per composition, too small to justify
  the extra tail-handling complexity for this optional view. The original traversal remains.

  These results are specific to the tested AArch64 host and compiler. They do not establish gains on
  other ARM CPUs, compiler versions, frontends, or workloads.

### Additional NEON presentation experiments

- These follow-up experiments used temporary AArch64 benchmark variants and the local 62-cartridge
  collection with UMC and built-in SWK BIOSes, for 124 runs per variant at 1,000 post-entry frames.
  The reports compared rendered video, audio, frontend presentation history, and machine-state
  hashes. They and their harnesses remain in temporary storage; no external implementation or source
  code informed or was copied for these experiments.
- **Ghosting shade output — not retained.** A vectorized level update followed by scalar shade
  gathering measured a 3.17% median per-game runtime gain over 124 runs, with exact hashes in all
  runs and three slower cases. This was one non-counterbalanced corpus pass, so the small gain is
  insufficient evidence to add more SIMD shade-generation complexity. Revisit only with repeated,
  alternating whole-game runs.
- **Combined flicker and ghosting — not retained.** Vectorizing the smoothing arithmetic while
  keeping shade gathering scalar measured a 2.41% median per-game gain; all 124 output/audio/state
  hashes matched, with three slower cases. As with ghosting alone, a single-pass small gain did not
  justify retaining more code without counterbalanced confirmation.
- **Progressive LCD source-byte batching — already retained in the current renderer.** The renderer
  forms each eight-pixel output group from adjacent source bytes for unaligned scroll positions.
  An earlier 124-run raw-render comparison measured an 8.11% median per-game gain with exact output,
  audio, and state hashes. The broader, counterbalanced 186-cartridge/BIOS comparison and synthetic
  scroll matrix are recorded in the preceding NEON experiment section; no duplicate source-load
  optimization was added here.
- **Debug framebuffer byte batching — not retained.** A temporary batched expansion variant measured
  a 19.22% median gain across 124 runs of the debug-framebuffer workload with exact hashes. That
  benchmark rendered the debug framebuffer on every emulated frame; it does not represent ordinary
  gameplay, and no repeated counterbalanced debug-view benchmark was available. Keep the existing
  debug renderer and reconsider if profiling shows visible debug output is a material workload.

  The filter and debug figures are exploratory screening results, not claims of repeatable user-level
  speedups. No conclusions should be drawn for non-AArch64 targets from them.

### NEON suitability checks in the emulation core

- These checks compared the current AArch64 NEON build with a build of the same sources compiled
  with NEON disabled. Temporary harnesses lived under `/tmp`; no commercial data or generated
  reports were added to the repository. Core output hashes included frame-buffer and LCD state.
- **CPU instruction execution — rejected as a NEON target.** No vector candidate was added. Each
  `gamateCpuStep()` executes one opcode whose bus reads, register/flag changes, and next address
  depend on prior state; processing multiple instructions together would change that order. A
  sampling profile could not be collected because `perf record` produced an empty profile on this
  host. Existing CPU unit and functional coverage remains the relevant correctness check; a future
  CPU optimization should target scalar decode/dispatch and be justified by a usable profile.
- **Snapshot renderer — current NEON path retained; no tail optimization needed.** The output width
  is 160 pixels, exactly 20 eight-pixel vectors per row, so the scalar tail loop executes zero
  iterations. Nine alternating 3,000-render scalar/NEON pairs produced identical frame-buffer and
  LCD hashes. Median time was 0.190894 seconds scalar versus 0.054223 seconds NEON (71.6% less
  elapsed time). There is no further tail work to implement.
- **Reset and save-state memory operations — no hand-written NEON.** Reset and state transfer use
  `memset`/`memcpy`, which the system library/compiler already optimizes. A reset harness showed
  high run-to-run noise across nine pairs (individual apparent changes ranged from an 85.9% loss to
  a 48.0% gain); those operations also occur only at lifecycle boundaries. No custom SIMD copy or
  clear was justified. Save-state round-trip and lifecycle tests remain covered by the core suite.
- **Stereo AY high-pass sample filter — temporary NEON candidate rejected.** The two independent
  stereo lanes were vectorized with exact signed-division rounding and clipping. Five alternating
  1,000-frame gameplay pairs matched aggregate video, audio, RAM, VRAM, and serialized-state hashes.
  The median paired runtime change was a 0.56% slowdown, with four of five candidate runs slower.
  The candidate was reverted.
- **Progressive LCD row rendering — existing NEON path retained; no additional vector change.** Five
  alternating 1,000-frame `gamateRunClocks()` pairs with CPU stepping omitted matched frame-buffer
  and LCD hashes. The median runtime gain was 3.58% with NEON enabled. This isolates the clock/LCD
  path and is not a gameplay speedup estimate; the broader game sweep for the renderer is recorded
  in the earlier LCD experiment. Row events still run at their measured boundaries.

  These results apply to the tested AArch64 machine and compiler. No timing or machine-state changes
  were retained from these checks.

### Frontend archive loading

- PKWARE, “ZIP File Format Specification,” APPNOTE version 6.3.3. URL: <https://www.pkware.com/documents/APPNOTE/APPNOTE-6.3.3.TXT>.
  Status: archive-format specification. Used for the end-of-central-directory, central directory,
  and local file header fields needed to locate a cartridge member and its compressed data. The
  loader accepts single-disk, non-ZIP64 entries using stored or DEFLATE compression; encrypted
  entries and archives without a `.bin` or `.gam` member are rejected. It extracts the first
  supported cartridge member and verifies its CRC. ZIP64, multi-disk, and other compression methods
  remain unsupported.
- zlib, “inflateInit2_()” manual. URL: <https://zlib.net/manual.html>.
  Status: API documentation. Used to inflate raw DEFLATE streams with `inflateInit2` and a negative
  window size; no zlib implementation code was copied. Decompression is bounded by the Gamate
  maximum cartridge size.

## Still needed

- CPU validation traces or tests specifically for the NCR 65CX02, especially decimal mode and the
  reported bit-manipulation instructions.
- Direct test ROMs or logic-analyzer traces for the within-sequence IRQ/BRK clearing clock and LCD
  mid-frame writes.
- Native hardware identification for the 4-in-1 cartridge, independent of the current cartridge-layout
  policy.
