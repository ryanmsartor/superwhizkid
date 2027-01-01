<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# Neo6502 firmware implementation plan

## Goal and feasibility

Build a third superwhizkid frontend as firmware for the Olimex Neo6502. The board should boot to a
menu based on the standalone frontend, where the user can configure the system and launch a game.
The board's physical W65C02S should execute the game CPU instructions; the RP2040 should provide
the remaining Gamate hardware, menu, input, output, and storage services.

The first milestone is a hardware feasibility prototype. The Neo6502 uses its RP2040 to supply
memory and peripherals to the W65C02S and control its clock. Superwhizkid models the Gamate's NCR
65CX02 as NMOS-6502-like, so instruction behavior, interrupt timing, and bus cycles may differ from
the physical W65C02S. The RP2040 may not be able to correct every difference externally. Measure
those differences before promising compatibility or committing to a full frontend.

## Proposed architecture

```text
                 RP2040 firmware
 +---------------------------------------------+
 | Menu, game browser, settings, USB input      |
 | Display output and audio                    |
 +---------------------------------------------+
 | Gamate hardware: memory, mapper, protection |
 | LCD, AY, UART, interrupts and timing         |
 +---------------------------------------------+
 | Bus service and physical CPU clock control  |
 +--------------------+------------------------+
                      | address, data, control
                  W65C02S CPU
```

Keep the desktop software CPU as the reference. Connect the physical CPU's bus reads and writes
to the existing machine behavior through a narrow bus and timing interface, refactoring portable
core code where needed. Reuse portable standalone menu and presentation logic where practical;
replace SDL-specific windowing, rendering, audio, filesystem, and input with board services.
Determine the division between RP2040 cores, PIO, DMA, and interrupt handlers from measurements
of the board's bus circuitry and available resources.

The target CPU clock is approximately 2.2165 MHz, derived from the project's 4.433 MHz Gamate
master clock. Each physical CPU bus cycle must advance the corresponding Gamate hardware events
in the correct order. The board's nominal CPU speed does not establish that the RP2040 can service
Gamate memory, LCD, audio, and presentation at that rate simultaneously.

## Revision B hardware baseline

The target is the red, publicly sold revision B board. Olimex's current `Neo6502-rev-B1` files
describe the production signal layout and are usable as the routing reference, with one important
qualification: B1 adds a 1N5819 diode across `FUSE1` to provide protected 5 V on the HDMI
connector. That diode is not present on revision B.

The manufacturer design files at board repository revision
`94dbd1c4bbf4ad6cc79a259927c8a539d39c3cde` establish the following revision B interfaces:

- The board has a W65C02S6TQTG-14, an RP2040, a 2 MiB QSPI flash device, a 40-pin 6502 bus
  connector, HDMI/DVI, USB-C power, USB-A host, UEXT, a 3.5 mm audio output, and an on-board speaker.
- GPIO 0-7 are multiplexed through two 74LVC245 buffers for A0-A15 and through a third 74LVC245
  for D0-D7. GPIO 8-10 drive the buffer output enables, GPIO 11 samples W65C02 `R/W`, and GPIO 21
  drives `PHI2`. The upstream PIO state machine and service loop match this routing.
- `RESB`, `IRQB`, and `NMIB` reach the UEXT/SPI nets through `SWITCH1`, respectively at GPIO 26,
  GPIO 25, and GPIO 27. The upstream driver initializes each interrupt line high and drives reset
  low, then high. Its interrupt/reset assumptions therefore require switches 2-4 on; switches
  2-4 must be off whenever those GPIOs are used for other UEXT or SPI devices.
- `D0-D7`, `A0-A15`, `PHI2`, `R/W`, `RESB`, `SOB`, `MLB`, `VPB`, `SYNC`, `NMIB`, `IRQB`, `BE`,
  and `RDY` are available on `BUS1`. The RP2040 does not directly sample `SYNC`, `VPB`, `MLB`,
  `SOB`, `BE`, or `RDY`; an external probe or additional wiring is required to classify
  instruction and interrupt boundaries independently of address-vector reads.
- HDMI uses PicoDVI on core 1 and GPIO 12, 14, 16, and 18. The upstream DVI setup uses 640x480p at
  60 Hz and sets the RP2040 system clock to the selected DVI timing clock. Its CPU, display, and
  input combination does not establish the service margin at a 2.2165 MHz physical CPU clock.
- RP2040 on-chip SRAM is 264 KiB; the board's separate 2 MiB flash is not executable main-memory
  capacity available to a flat 64 KiB CPU map without copying or caching. Cartridge storage and
  resident-memory policy remain unresolved.
- USB flashing uses the physical BOOT button and a USB A-to-A cable on the USB-A host connector
  while USB-C power is disconnected. The board exposes an `RPI-RP2` mass-storage drive and boots
  from a copied UF2. SWDCLK and SWDIO are also available on the 40-pin connector.

This routing is sufficient to build a bus tracer, but not to infer interrupt entry or sustained
real-time behavior. No physical revision B was attached during the initial work.

## Roadmap

### Building the firmware fork

Initialize the submodule with `git submodule update --init`, configure the normal superwhizkid
build, then run `cmake --build build --target neo6502-firmware`. This opt-in target builds the
fork's current upstream firmware, not a superwhizkid firmware port. It copies the submodule source
into `build/neo6502-firmware/source`, runs the fork's `make firmware`, and places the USB and SD
UF2 files in `build/neo6502-firmware/`. Each invocation recreates that generated source copy;
make firmware changes in the submodule, not in the copy. The isolated copy has no Git metadata,
so the upstream firmware's generated version prompt uses its fallback version.

The build requires GNU Make, 64tass, the ARM bare-metal GCC C and C++ toolchains and libraries,
zip, and Python 3 with Pillow and GitPython. The fork can fetch its third-party sources unless
configured to use local dependencies; see its README. This target does not run by default or
flash the board.

The complete USB and SD-card upstream firmware builds were validated on 2026-12-31 after
serializing the fork's top-level build. Its BASIC image targets share temporary filenames and
collide when the parent CMake jobserver supplies a parallel job count. The wrapper now supplies
`make -j1` only to the isolated fork build. The resulting `build/neo6502-firmware/firmware_usb.uf2`
and `firmware_sd.uf2` files are upstream baselines, not superwhizkid ports.

The first superwhizkid firmware overlay is a separate `neo6502-probe-firmware` target. It
substitutes only the fork's main entry point and PIO service loop, leaving the submodule unchanged.
Build it with:

```sh
cmake --build build --target neo6502-probe-firmware
```

The resulting USB and SD UF2 files are in `build/neo6502-probe-firmware/`. Flash either image using
the normal RP2040 BOOT procedure. Use the USB image for trace capture: insert a FAT32 USB flash
drive before power-up, because the SD variant remains only a build-compatibility output. The probe
initializes PicoDVI, the USB host stack, and the USB mass-storage layer. It then resets the physical
W65C02S into a purpose-written synthetic flat-memory
program, records up to 1,024 ordered address/value/read-write slots, and stops the PIO state machine
after the completion write or capture limit. It derives the PIO divider at runtime from the
DVI-selected RP2040 clock so
the 24-cycle PIO loop targets the Gamate-derived 2.2165 MHz CPU rate.

The probe prints the trace at 115200 baud on UART0 through GPIO 28/29 (the revision-B UEXT UART).
Connect a 3.3 V UART adapter to those pins and capture an 8-N-1 terminal before powering the board.
The output begins with `SWK Neo6502 revision-B probe`, followed by `XXXX R VV` or `XXXX W VV`
lines, five `RESULT` lines, and `TRACE complete` (or `TRACE incomplete`). The workload includes decimal ADC/SBC, indexed page crossing,
zero-page read-modify-write, branch page crossing, and `JMP (indirect)` crossing a page boundary.
The final indirect JMP deliberately accepts either the NMOS-like destination `$3430` or W65C02S
destination `$4030`, making the page-wrap difference visible without causing either CPU to miss
the completion sentinel.

The USB image waits up to 30 seconds for the flash drive to finish mounting, then writes
`0:/SWK-NEO6502-TRACE.TXT`, calls FatFs sync, closes the file, and declares completion on HDMI. A
successful write produces three 350 ms speaker beeps followed by a four-second pause, repeating
until power is removed. Only `SAFE TO POWER OFF` plus that success pattern indicate that all
capture writes have completed and the board can be unplugged. A failed or missing flash drive
produces `TRACE SAVE FAILED` and a repeating rapid five-beep warning; do not power off under that
indication unless the trace is being deliberately abandoned.

The five-beep pattern covers all save failures, not just a missing drive. The display identifies
the probe build (`USB TRACE OUTPUT` or `SD COMPATIBILITY BUILD`) and reports whether the USB host
is uninitialized, no mass-storage drive is detected after the wait, or mass storage is detected
but FAT mounting has not completed. Once mounted, it prints `USB FAT MOUNT READY`; file
open/write/sync/close failures include the numeric FatFs result, and a short write is reported
separately. The upstream mount callback does not expose its specific mount error to the probe.
FAT32 support and the mount/write callbacks have been verified in the built USB image, and one
successful physical USB capture is recorded below. Formatting a drive does not by itself establish
USB enumeration or successful file creation; the original five-beep failure remains unexplained.

### Extended CPU and interrupt probe

The board and `neo6502-cpu-reference --firmware` now use the same purpose-written flat-memory
payload in `src/neo6502/firmware/probe/core/firmware/include/system/swk_probe.h`. The original bus
workload continues through either indirect-JMP destination to a second stage, which:

- Saves A, X, Y, and PHP status immediately after decimal `50 + 50` and `00 - 01`.
- Executes BRK with decimal mode set and returns through a synthetic handler.
- Changes the IRQ vector, enables IRQ, and writes a nonzero value to `$02F0`. The RP2040 asserts
  GPIO 25 low until the IRQ handler writes `$02F1`.
- Leaves the interrupt-disable flag set and writes a nonzero value to `$02F2`. The RP2040 asserts
  GPIO 27 low until the NMI handler writes `$02F3`. This is a held-low edge, not a timed pulse.
- Saves each handler's entry A/X/Y, stacked status and return PC, plus PHP status before any
  flag-changing handler instruction. Each handler restores A/X/Y and returns with RTI.

Switches 2-4 must be on for reset, IRQ, and NMI routing; do not attach conflicting UEXT/SPI devices
to those GPIOs. Line changes follow the recorded control-register writes rather than host-time
delays. FIFO latency and the CPU's interrupt sampling can move the actual entry point, so handler
registers, flags, and return PCs must be interpreted with the bus trace, not assumed to match the
software reference. This test does not establish exact pin-edge phase or IRQ-mask-delay behavior.

The USB file keeps its `entries=N overflow=N` first line. The second line is
`probe=2 complete=N`, followed by bus entries and five `RESULT` lines. All five `done` values
must be `A5` and `complete` must be `1` for a finished workload. Result `p` is the PHP value for
arithmetic or the interrupt's stacked status for handlers; PHP sets the reported B bit.
`handler_p` is a separate PHP snapshot taken at handler entry. Return PCs are meaningful only
for interrupt results.

If IRQ or NMI is not delivered, the synthetic program waits until the 1,024-access capture limit.
The firmware stops the CPU, releases both interrupt lines, and saves a partial trace with
`overflow=1 complete=0`. HDMI reports `PROBE INCOMPLETE`. Successful USB saving still produces the
safe-to-power-off indication and three-beep pattern; it does not imply that the CPU test completed.

For the next physical check, flash the rebuilt USB probe, perform three separate power-up captures,
and preserve each file externally before the next run overwrites it. Compare completion,
register/flag results, interrupt stack accesses, handler returns, and save success across runs.
One extended physical capture is recorded below; repeated-boot validation remains outstanding.

The shared software workload completes with 505 accesses, no overflow, and these results:

| Case | A | X | Y | P | Handler P | Return PC |
| --- | --- | --- | --- | --- | --- | --- |
| Decimal ADC | `00` | `12` | `34` | `FD` | — | — |
| Decimal SBC | `99` | `12` | `34` | `BC` | — | — |
| BRK | `9A` | `56` | `78` | `BD` | `BD` | `520B` |
| IRQ | `5A` | `12` | `34` | `29` | `3D` | `5318` |
| NMI | `9A` | `56` | `78` | `AD` | `BD` | `540C` |

These are NMOS-like software reference results, not expected physical-board pass criteria.
The focused `neo6502-probe` CTest verifies the complete shared workload, result formatting, and
bounded incomplete capture when either interrupt line is modeled as disconnected.

### First extended physical capture (2027-01-01)

The supplied version-2 USB trace contains exactly 541 valid transactions, `overflow=0 complete=1`,
five `done=A5` result blocks, and the final `$02FF W A5` completion write.

| Case | Physical A | Physical P | Handler P | Return PC |
| --- | --- | --- | --- | --- |
| Decimal ADC | `00` | `7F` | — | — |
| Decimal SBC | `99` | `BC` | — | — |
| BRK | `9A` | `BD` | `B5` | `520B` |
| IRQ | `00` | `2B` | `37` | `531B` |
| NMI | `00` | `2F` | `37` | `540F` |

X/Y match the software result blocks in all five cases. The trace establishes:

- Decimal ADC's result matches, but N/Z differ: physical PHP status `7F` has N clear and Z set,
  whereas the NMOS-like software result `FD` has N set and Z clear. Decimal SBC matches A and
  saved status for this single input.
- BRK saves `BD` on the stack and snapshots handler status `B5`: D is cleared on physical
  interrupt entry. The software reference retains D. IRQ/NMI also enter with D clear, and their
  stacked B bit is clear rather than BRK's set B bit.
- IRQ executes `LDA $021F` after `$02F0 W 5A`, reading zero before entry. Its stack holds
  return PC `531B` and status `2B`. NMI likewise executes `LDA $0227` after `$02F2 W 9A`,
  then stacks return PC `540F` and status `2F`. These reads explain A=`00`, Z set, and the
  one-instruction-later entry relative to the software reference; the result differences do not
  indicate failed delivery.
- Both handlers acknowledge their lines, pull the recorded return frames, and resume at those
  PCs. NMI is delivered with I set. BRK also returns successfully before the IRQ/NMI tests.

This proves basic physical BRK/IRQ/NMI delivery and return for the synthetic workload, not exact
interrupt sampling or Gamate compatibility. The capture contains 14 leading reads at `$FFFF`
before reset-vector setup; startup and dummy accesses contribute to the count difference from
the software reference. Total access counts are not measured instruction timing or clock rate.
The RP2040's line assertion occurs after FIFO observation of the trigger write; without pin-edge
timestamps or `SYNC`, the one-instruction delay cannot be attributed solely to the W65C02.
The original trace remains external. One version-2 capture does not establish repeated USB
reliability; sustained bus service and broader CPU cases remain to be tested.

### First physical USB capture (2027-01-01)

A user-supplied revision-B capture from `SWK-NEO6502-TRACE.TXT` contains exactly 57 transactions,
matching its `entries=57 overflow=0` header. Reset-vector reads select `$2000`, the synthetic
workload runs to completion, and the final transaction is `$02FF W A5`. This establishes successful
USB mounting and file creation for this run, not repeatability across drives or power cycles.
The diagnostic update did not change USB enumeration or FAT mounting, so its successful run
does not establish the cause of the earlier failure.

The cached `neo6502-cpu-reference` runner supplies the following software bus comparisons.
Its cases run separately and use different program addresses or data in some cases; these are
selected instruction-level observations, not a whole-trace equivalence comparison.

| Operation | Physical probe | Software CPU reference |
| --- | --- | --- |
| Indexed page-crossing load | Dummy read at `$2010` (instruction operand), then `$3100 R 40` | Dummy read at `$3000` (uncorrected effective address), then `$3100 R 42` |
| `INC $40` | `$0040 R 7F`, `$0040 R 7F`, `$0040 W 80` | `$0040 R 7F`, `$0040 W 7F`, `$0040 W 80` |
| Taken page-crossing branch | Two reads at `$20FF`, then execution at `$2100` | Reads at `$20FF` and `$2000`, then execution at `$2100` |
| `JMP ($30FF)` | Pointer reads at `$30FF` and `$3100`; reaches `$4030` | Pointer reads at `$30FF` and `$3000`; demonstrates NMOS page wrap with separate reference data |

The capture includes decimal ADC/SBC instruction fetches but does not save their result registers
or flags, so arithmetic equivalence is not established. Reset/setup accesses are not assumed to
match the software runner's zero-initialized CPU. The trace has no independent clock timestamps,
`SYNC` observations, IRQ/NMI test, or sustained workload. PicoDVI is active during the short
capture; USB trace writing occurs after the CPU stops. This does not establish a sustained
2.2165 MHz service rate or full Gamate compatibility. The original trace remains external;
only these derived observations are retained.

### 1. Establish feasibility and compatibility

- Record the exact board revision, schematic, firmware interfaces, clock and bus signal routing,
  available IRQ, NMI, and reset control, memory capacity, and programming procedure. Done for
  revision B at the schematic and firmware level; physical continuity remains unmeasured.
- Use the initialized `third_party/neo6502-firmware` fork as the firmware starting point. The
  [licensing review](NEO6502_FIRMWARE_LICENSING.md) records the initial findings; inventory the
  exact dependencies and assets used by each intended build before distribution.
- Run purpose-written programs on the physical CPU and the current software CPU. Compare registers,
  status flags, instruction timing, interrupt boundaries, and bus addresses and read/write
  sequences. Include decimal mode, read-modify-write instructions, page crossings, and documented
  instruction differences. The host-side production-CPU
  reference is implemented and captures these representative cases, including reset, BRK, IRQ,
  and NMI entry. Physical bus, arithmetic-result, and basic interrupt-delivery/return comparisons
  are recorded above. Exact interrupt sampling, broader arithmetic cases, repeated captures,
  and expanded compatibility coverage remain outstanding.
- Measure whether the RP2040 can service the bus continuously at the target clock while maintaining
  a basic display and input. The first capture runs a short workload with DVI active and saves
  to USB after stopping the CPU; sustained service with input and storage load remains unmeasured.

**Gate:** Document measured CPU differences, their visibility to Gamate software, and whether
real-time bus service is sustainable. If required behavior cannot be reproduced, define a clearly
described compatibility target or revise the hardware approach. The static routing review does
not satisfy this gate.

### 2. Build the physical CPU backend

- Implement board-specific address capture, data direction, reads, writes, clock generation, reset,
  IRQ, and NMI. Connect these to the existing memory map, mapper, and protection logic.
- Preserve observable bus accesses and timing. Advance LCD, AY, UART, IRQ, and frame events from
  the emulated master clock. Define and report deadline misses without silently skipping events.
- Create a minimal synthetic cartridge that boots, reads input, writes display memory, and produces
  audio.

**Gate:** Compare physical bus traces and hardware state against the software CPU for representative
synthetic workloads. Measure clock jitter, service latency, missed deadlines, and sustained load on
the board.

#### Host-side bus boundary

`src/neo6502/bus.h` and `bus.c` provide an experimental adapter to the existing machine bus.
The caller supplies every observed read and write in order and advances two master clocks per
physical CPU cycle. Interrupt acknowledgement is explicit: the driver must identify the relevant
entry before clearing a pending IRQ or NMI; a vector address alone is insufficient. BRK uses the
IRQ vector and also resets the modeled IRQ timer, so the eventual driver must account for that
separately. This API is a starting point for host integration, not a proven physical timing model.

The board driver still needs an approach for identifying interrupt entry, preserving distinct NMI
edges, sequencing access relative to clock phases, resetting machine state without accidentally
executing the software CPU reset sequence, and controlling the physical CPU. The existing machine
load path copies a cartridge into RAM; feasible cartridge storage and memory use on the RP2040
remain unverified. Physical CPU state is not synchronized with `struct GamateCpu`; save states,
debugger CPU state, and CPU diagnostics are therefore unavailable through this boundary.

Build `neo6502bustest` and run `ctest --test-dir build -R '^neo6502-bus$'` for the host smoke test.
It sends synthetic transactions through the adapter to exercise BIOS mirroring, the protection
handshake, bank switching, LCD and AY writes, clock advancement, and interrupt acknowledgements.

#### Firmware bus study

At submodule revision `a0bc7c959244145f87283a7665767d4d215406a9`, the fork's
`core/firmware/sources/system/sm0_memory_emulation_with_clock.pio` multiplexes address and data
through GPIO 0–7, drives three selects on GPIO 8–10, samples read/write on GPIO 11, and drives the
CPU clock on GPIO 21. Its read and write paths use the PIO FIFOs differently: writes produce a
separate data word. The RP2040 service loop in `processor_pio.cpp` reads and writes a flat
`cpuMemory` array, with special handling for its control port. That design must be adapted for
Gamate memory-mapped side effects; directly replacing the array with the host adapter has not been
shown to meet the PIO deadlines.

`core/firmware/include/system/wdc65C02cpu.h` defines reset, IRQ, and NMI GPIOs and initializes
them as outputs for the Neo6502 configuration. The PIO program shown above samples address and
read/write but does not report an instruction boundary or an interrupt acknowledgement. Determine
from the board schematic and physical captures which additional signals are available and how to
identify BRK and interrupt entry without mistaking a software vector read for one. Do not assume
the existing FIFO synchronization or a pulse sent to NMI establishes exact Gamate interrupt
semantics. Measure clock rate, duty cycle, FIFO stalls, read response timing, and bus direction
changes under display, audio, and storage load.

Revision B exposes `SYNC`, `VPB`, `MLB`, and `SOB` only on `BUS1`; none is connected to an RP2040
GPIO in the public schematic. A standalone trace firmware therefore cannot distinguish instruction
fetches from other reads or positively identify BRK/interrupt entry without external instrumentation
or a deliberate GPIO lead from the bus header. `BUS1` also exposes `BE` and `RDY`, so a future
hardware probe can observe or control bus enable/readiness without changing the W65C02S.

### 3. Boot games and measure compatibility

- Load user-provided BIOS and cartridge files. Choose supported storage devices after confirming
  USB host capabilities and the board's memory constraints.
- Test all three BIOSes for the loading path, then representative cartridges across mapper and ROM
  sizes, including 4-in-1.
- Compare boot, video, audio, PCs where observable, and activity counters against the desktop
  implementation. Classify failures as CPU differences, bus or timing issues, resource limits, or
  presentation issues.
- Determine how to handle cartridges larger than available RAM. A cache or external storage strategy
  must meet bus deadlines; otherwise define a supported size limit or required additional hardware.

**Gate:** Record the exact compatibility scope and known divergences. Reaching a game's menu does
not establish accurate gameplay.

### 4. Port presentation and the standalone experience

- Boot to a menu with game selection, BIOS selection, controller configuration, audio and video
  settings, and a return-to-menu action.
- Map the 160×150 display to the board's video output. Measure scaling, frame pacing, audio
  buffering, and input latency.
- Reinitialize transient presentation state on reset, game changes, and option changes, consistent
  with the existing frontend lifecycle.

**Gate:** Demonstrate sustained gameplay with responsive menus, no audible underruns, and measured
frame pacing under worst-case supported workloads.

### 5. State, debugging, and release readiness

- Investigate physical CPU state capture and restoration early. PC, registers, flags, interrupt
  state, and an in-flight bus cycle cannot be assumed readable or restorable like the software CPU.
  Implement save states only if the board can restore them faithfully; otherwise describe the
  limitation in the firmware.
- Add observational diagnostics for bus timing, CPU differences, clock overruns, and machine state.
  Keep diagnostics and transport state out of machine saves.
- Document UF2 updates, recovery, configuration persistence, and safe failure when BIOS or cartridge
  loading fails.
- Complete the licensing and asset inventory for each release configuration, and provide the
  required notices, corresponding source, and build instructions.
- Run relevant focused tests, physical bus comparisons, and documented cartridge sweeps. Report
  regressions and the exact tested corpus.

The first deliverable should be a small RP2040 firmware that runs a synthetic 6502 program, records
its bus cycles, and compares them against superwhizkid.

### Host reference probes

Build and run `neo6502-cpu-reference` to capture the production software CPU's behavior on a flat,
synthetic bus:

```sh
cmake --build build --target neo6502-cpu-reference
./build/neo6502-cpu-reference
```

For the current board workload and its focused synthetic regression:

```sh
./build/neo6502-cpu-reference --firmware
ctest --test-dir build -R '^neo6502-probe$' --output-on-failure
```

`--firmware` prints the shared-workload trace and result records in the probe's version-2 format.
It models IRQ as a held level and NMI as an edge triggered by the same control writes as the board.
The software model's instruction-boundary interrupt sampling does not reproduce the board's
unmeasured physical pin timing. The no-argument mode retains the isolated reference cases below.

The runner resets its memory for each case and prints initial registers, ordered reads and writes,
final registers, and the CPU's reported cycle count. The cases cover decimal ADC and SBC, indexed
page crossing, a read-modify-write operation, a page-crossing branch, and indirect JMP at a page
boundary. It also records BRK, IRQ, and NMI entry with decimal mode set, plus the software CPU's
modeled power-on reset sequence. The reset case starts from a zeroed internal CPU state; the core
does not expose a warm external-reset sequence. The instruction bytes and initial data are defined
in the runner. Access indices describe
the order observed by the software core; they are not independently measured clock timestamps.
The flat bus has no Gamate peripheral side effects. A future board capture must use equivalent
initial memory and register state and distinguish reset and setup cycles from the measured instruction.
Interrupt sampling and mask-delay cases, physical reset sequencing, further instruction cases,
expanded hardware captures, and full CPU compatibility comparisons remain outstanding. The first
physical capture and selected bus differences are recorded above. Physical power-on
register and stack values must not be assumed to match the software model's initial conditions.

## Planning sources

- [Olimex Neo6502 project](https://github.com/OLIMEX/Neo6502): manufacturer project and hardware
  description. Establishes the stated W65C02S/RP2040 arrangement and provides board and firmware
  references. The target is revision B; source code was not copied into this project.
- [Olimex Neo6502 product page](https://www.olimex.com/Products/Retro-Computers/Neo6502/open-source-hardware):
  manufacturer product and schematic links, used to identify board interfaces for the initial plan.
- [Olimex Neo6502 board repository](https://github.com/OLIMEX/Neo6502/tree/94dbd1c4bbf4ad6cc79a259927c8a539d39c3cde):
  manufacturer KiCad and PDF revision B1 files. Used for the revision B routing baseline, parts,
  switch network, connector signals, flash, and programming procedure. Revision B1 has the HDMI
  protection diode that is absent from the target B board; no hardware continuity or timing
  measurement was taken from these files.
- [Raspberry Pi RP2040 datasheet](https://pip-assets.raspberrypi.com/categories/814-rp2040/documents/RP-008371-DS-1-rp2040-datasheet.pdf):
  manufacturer specification used for the 264 KiB on-chip SRAM capacity.
- [Gamate implementation sources](SOURCES.md): project record for Gamate timing and CPU behavior.
