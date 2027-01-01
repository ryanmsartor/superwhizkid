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
program, records up to 512 ordered address/value/read-write slots, and stops the PIO state machine after
the completion write. It derives the PIO divider at runtime from the DVI-selected RP2040 clock so
the 24-cycle PIO loop targets the Gamate-derived 2.2165 MHz CPU rate.

The probe prints the trace at 115200 baud on UART0 through GPIO 28/29 (the revision-B UEXT UART).
Connect a 3.3 V UART adapter to those pins and capture an 8-N-1 terminal before powering the board.
The output begins with `SWK Neo6502 revision-B probe`, followed by `XXXX R VV` or `XXXX W VV`
lines and `TRACE complete`. The workload includes decimal ADC/SBC, indexed page crossing,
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
  and NMI entry. The first physical capture and selected bus comparisons are recorded above;
  register/flag results, physical interrupt tests, and expanded compatibility coverage remain
  outstanding.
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
