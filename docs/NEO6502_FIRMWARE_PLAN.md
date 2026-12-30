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
flash the board. The complete firmware build has not yet been validated on this development host.

### 1. Establish feasibility and compatibility

- Record the exact board revision, schematic, firmware interfaces, clock and bus signal routing,
  available IRQ, NMI, and reset control, memory capacity, and programming procedure.
- Use the initialized `third_party/neo6502-firmware` fork as the firmware starting point. The
  [licensing review](NEO6502_FIRMWARE_LICENSING.md) records the initial findings; inventory the
  exact dependencies and assets used by each intended build before distribution.
- Run purpose-written programs on the physical CPU and the current software CPU. Compare registers,
  status flags, instruction timing, interrupt boundaries, and bus addresses and read/write
  sequences. Include decimal mode, read-modify-write instructions, page crossings, and documented
  instruction differences.
- Measure whether the RP2040 can service the bus continuously at the target clock while maintaining
  a basic display and input.

**Gate:** Document measured CPU differences, their visibility to Gamate software, and whether
real-time bus service is sustainable. If required behavior cannot be reproduced, define a clearly
described compatibility target or revise the hardware approach.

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
hardware capture, and actual CPU compatibility comparisons remain outstanding. Physical power-on
register and stack values must not be assumed to match the software model's initial conditions.

## Planning sources

- [Olimex Neo6502 project](https://github.com/OLIMEX/Neo6502): manufacturer project and hardware
  description. Establishes the stated W65C02S/RP2040 arrangement and provides board and firmware
  references. The exact revision, implementation details, licenses, and performance remain to be
  checked for the selected board; source code has not been copied into this project.
- [Olimex Neo6502 product page](https://www.olimex.com/Products/Retro-Computers/Neo6502/open-source-hardware):
  manufacturer product and schematic links, used to identify board interfaces for the initial plan.
- [Gamate implementation sources](SOURCES.md): project record for Gamate timing and CPU behavior.
