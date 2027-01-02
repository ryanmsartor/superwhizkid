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

The superwhizkid firmware overlay is a separate `neo6502-probe-firmware` target. It substitutes
the fork's main entry point and PIO service loop and adds the shared synthetic payload header,
leaving the submodule unchanged. Version 7 restores the probe-only PicoDVI linker wrapper to
stop core 1 for the last two phases. The build wrapper can include an optional `overlay.cmake`
after the firmware target is defined.
Build it with:

```sh
cmake --build build --target neo6502-probe-firmware
```

The resulting USB and SD UF2 files are in `build/neo6502-probe-firmware/`. Flash either image using
the normal RP2040 BOOT procedure. Use the USB image for trace capture: insert a FAT32 USB flash
drive before power-up, because the SD variant remains only a build-compatibility output. The probe
initializes PicoDVI, the USB host stack, and the USB mass-storage layer. It then resets the physical
W65C02S into a purpose-written synthetic flat-memory
program and records up to 1,024 ordered address/value/read-write slots. It stops the PIO state
machine at the capture limit or briefly at the completion write before running the version-7
four-phase DVI-isolation test described below. The runtime divider uses the DVI-selected RP2040 clock and the
24-clock PIO read path to target the Gamate-derived 2.2165 MHz CPU rate. The existing write path
takes 25 PIO clocks without stalls; mixed traffic is therefore nominally slower. No clock or
PIO-sequence compensation has been introduced.

The probe prints the trace at 115200 baud on UART0 through GPIO 28/29 (the revision-B UEXT UART).
Connect a 3.3 V UART adapter to those pins and capture an 8-N-1 terminal before powering the board.
The output begins with `SWK Neo6502 revision-B probe`, followed by `XXXX R VV` or `XXXX W VV`
lines, five `RESULT` lines, twenty phase-tagged `STRESS` lines, and `TRACE complete` (or `TRACE incomplete`).
The completion label refers to the initial instruction probe, not a performance pass.
The workload includes decimal ADC/SBC, indexed page crossing,
zero-page read-modify-write, branch page crossing, and `JMP (indirect)` crossing a page boundary.
The final indirect JMP deliberately accepts either the NMOS-like destination `$3430` or W65C02S
destination `$4030`, making the page-wrap difference visible without causing either CPU to miss
the completion sentinel.

The USB image waits up to 30 seconds for the flash drive to finish mounting, then writes
`0:/SWK-NEO6502-TRACE.TXT`, calls FatFs sync, and closes the file. Version 7 keeps HDMI active
for its first two phases, then stops DVI before the final two phases. A
successful write produces three 350 ms speaker beeps followed by a four-second pause, repeating
until power is removed. That success pattern indicates that all
capture writes have completed and the board can be unplugged. A failed or missing flash drive
produces `TRACE SAVE FAILED` and a repeating rapid five-beep warning; do not power off under that
indication unless the trace is being deliberately abandoned.

The five-beep pattern covers all save failures, not just a missing drive. The display identifies
the probe build (`SWK PROBE 7: USB / DVI ISOLATION` or `SD COMPATIBILITY BUILD`). Probe status and
save diagnostics are also sent to UART, so errors remain observable with HDMI off. They report whether the USB host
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

The USB file keeps its `entries=N overflow=N` first line. The current second line is
`probe=7 complete=N phases=4 dvi_stopped=N`, followed by bus entries, five `RESULT` lines, and
twenty phase-tagged `STRESS` lines. Versions 4 and 7 report `dvi_stopped`; version 3 has four untagged
stress lines; earlier physical
captures use `probe=2` and omit stress metrics. All five `done` values
must be `A5` and `complete` must be `1` for a finished initial workload. Result `p` is the PHP value for
arithmetic or the interrupt's stacked status for handlers; PHP sets the reported B bit.
`handler_p` is a separate PHP snapshot taken at handler entry. Return PCs are meaningful only
for interrupt results.

If IRQ or NMI is not delivered, the synthetic program waits until the 1,024-access capture limit.
The firmware stops the CPU, releases both interrupt lines, and saves a partial trace with
`overflow=1 complete=0`. HDMI reports `PROBE INCOMPLETE`. Successful USB saving still produces the
safe-to-power-off indication and three-beep pattern; it does not imply that the CPU test completed.

All three planned version-2 power-up captures completed; results and limits are recorded below.
The next physical check is the version-7 DVI-isolation test, not another repetition of the short probe.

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
The original trace remains external. Limited repeated-boot observations follow; sustained bus
service, broader CPU cases, and general USB-drive reliability remain to be tested.

#### Repeated power-up captures

Boot 2 completes with 540 valid transactions, `overflow=0 complete=1`, the final completion write,
and all five result records identical to boot 1, including handler status and return PCs. It has
13 leading `$FFFF R 60` accesses rather than boot 1's 14. That startup-count difference accounts
for the one-access difference in totals; the first raw trace was not retained for a byte-for-byte
whole-workload comparison.

Boots 2 and 3 each have 521 transactions from the first `$2000 R F8` through completion.
SHA-256 of those lines as ASCII, each terminated by one LF, is identical on both boots:
`71391e18313004a6fd2fbbe965b1a1fe74ed46afe48e76640f28c65c607a0f6c`.
This digest excludes startup accesses, file headers, and result records. Boot 3 completes with
540 valid transactions, 13 leading startup reads, `overflow=0 complete=1`, the completion write,
and all five result records identical to both previous boots.

| Power-up | Accesses | Leading `$FFFF` reads | Overflow | Workload complete | Results |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 541 | 14 | 0 | Yes | All five complete |
| 2 | 540 | 13 | 0 | Yes | Identical to boot 1 |
| 3 | 540 | 13 | 0 | Yes | Identical to boots 1 and 2 |

The planned three-boot check passes for this board, drive, and workload. Boots 2 and 3 also match
the full normalized workload trace, not just result blocks. This is limited repeatability
evidence, not general USB compatibility or sustained real-time feasibility. The next engineering
gates are an RP2040 resident-memory budget and sustained bus-service measurements with DVI active,
before connecting the physical CPU to the Gamate machine hardware.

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
  a basic display and input. The latest four-phase flat-bus test reaches about 2.00 MHz in its
  fastest lean phase, below the target. Sustained service with Gamate hardware, input, and storage
  load remains unmeasured; see the timing-isolation results below.

**Gate:** Document measured CPU differences, their visibility to Gamate software, and whether
real-time bus service is sustainable. If required behavior cannot be reproduced, define a clearly
described compatibility target or revise the hardware approach. The static routing review does
not satisfy this gate.

### RP2040 resident-memory budget

`tools/neo6502-memory-report.sh` compiles layout symbols with the ARM Cortex-M0+ ABI and reads the
actual firmware ELF's allocation and linker symbols. Run it after building the probe:

```sh
bash tools/neo6502-memory-report.sh \
  build/neo6502-probe-firmware/source/core/firmware/build/usb/sources/firmware.elf
```

The version-3 builds on 2027-01-01 have these link-time bounds, in bytes:

| Allocation or bound | USB | SD compatibility |
| --- | ---: | ---: |
| Main SRAM static span, including RAM code/vector table | 180,324 | 178,492 |
| Main SRAM unallocated span to heap limit | 81,820 | 83,652 |
| Reserved core 0/core 1 stacks, in scratch SRAM | 2,048 / 2,048 | 2,048 / 2,048 |
| Existing flat CPU buffer | 65,536 | 65,536 |
| Existing trace buffer | 4,096 | 4,096 |
| Existing DVI graphics buffer | 76,800 | 76,800 |
| Normal `struct Gamate`, ARM ABI | 110,384 | 110,384 |
| Add machine + 32 KiB ROM without removing existing buffers | -61,332 | -59,500 |
| Replace flat CPU/trace buffers with machine + 32 KiB ROM | 8,300 | 10,132 |

The machine already contains 48,000 bytes of frame buffer, 24,000 of LCD accumulation,
21,504 of RAM/VRAM/BIOS storage, 16,408 of debugger state, and 256 of diagnostics. These are
components of the 110,384-byte total, not additional allocations. No commercial bytes were used
in this measurement.

The main-SRAM limit is 256 KiB; the RP2040's remaining 8 KiB is scratch SRAM used by stacks and
some code. Unallocated span is not measured free heap: it precedes runtime DVI/USB allocations,
allocator overhead, working buffers, and any extra stack requirements. Removing the flat buffer
and trace is only a prospective budget scenario, not an implemented change. Even a 32 KiB ROM
leaves inadequate proven margin; a 64 KiB ROM makes that nominal balance negative.

These figures describe the unchanged desktop machine layout, not a lower bound for a firmware
port. The replacement row already removes the 64 KiB flat buffer and counts one 32 KiB resident
ROM allocation, not two cartridge copies. A firmware-specific layout can reduce memory further
through windowed cartridge residency and different presentation/debugger storage. No machine,
save-state, or presentation behavior has been changed to improve the measured figures.

#### Proposed cartridge residency and display layout

The 6502's 64 KiB address space does not require a 64 KiB backing array. Allocate actual hardware
storage and resolve mirrors/ports in the bus layer:

- A plain 16 or 32 KiB cartridge needs only one resident copy. A 16 KiB image can serve both
  halves of the 32 KiB cartridge window through aliasing rather than duplicating its bytes.
- Banked cartridges use 16 KiB windows at `$6000-$9FFF` and `$A000-$DFFF`. The ordinary mapper
  keeps the lower bank fixed and switches the upper bank; 4-in-1 can switch both. Pin the active
  bank slots, share a slot when both windows reference the same bank, and read directly from those
  slots rather than copying a cached bank into a second memory-map buffer.
- Additional recently used 16 KiB banks can occupy a bounded cache if the final memory budget
  permits. Two active banks plus two extra banks cost at most 64 KiB, independent of total
  cartridge size. Cartridge identification/checksum work can read storage before execution.
- The current desktop `gamateLoad` allocates a complete ROM and its read path indexes that full
  image. A sparse resident cache cannot be passed to that API as though it were the whole image:
  the firmware needs a storage backend while preserving mapper offsets, wrapping, and protection.
  Cache eviction must not remove an active bank; a bank must be fully loaded before its slot
  becomes visible. Storage failures must not expose stale/partial bank data.

Actual Gamate RAM/VRAM/BIOS storage is only 21 KiB: 1 KiB RAM, 16 KiB two-plane VRAM, and 4 KiB
BIOS. With two active 16 KiB cartridge banks this is 53 KiB; with two extra cached banks it is
85 KiB. These are proposed storage subtotals, not complete linked/runtime budgets.

The fork's 76,800-byte allocation is a 320x240 DVI graphics buffer, not Gamate VRAM. The core
already allocates only 16 KiB VRAM, but separately holds a 48,000-byte output frame and a
24,000-byte progressive LCD accumulator. A scanline-oriented DVI path and packed shade buffers
could avoid the full DVI canvas and reduce these output buffers substantially: 160x150 two-bit
shade storage is 6,000 bytes per buffer. This requires preserving progressive LCD sampling and
accumulation; rendering directly from current VRAM must not silently replace that behavior.
Desktop framebuffer/save-state contracts must remain intact unless deliberately revised.

The main unresolved issue with dynamic USB loading is latency, not address-space capacity. A
newly selected uncached bank can be read on the next CPU access, and USB/FAT loading cannot be
assumed to meet a roughly 451 ns bus-cycle budget. Prefetching and a recent-bank cache can reduce
misses but cannot guarantee their absence. Whether a miss requires an explicit storage pause,
different backing storage, or a bounded compatibility policy must be decided and measured before
commercial-content execution; any pause must define its CPU, hardware-clock, audio, and video
effects rather than silently stretching gameplay.

This is the intended direction for a smaller firmware layout, not a claim that cartridge
residency alone resolves the current timing deficit. The flat-bus stress test already serves
reads from SRAM and still misses the target, so hot-path servicing must be improved independently.

### Sustained bus/DVI measurement

The version-3 USB image runs the initial CPU/interrupt probe, then continues into a purpose-written
loop at `$7000` for approximately 30 seconds with PicoDVI active. It repeatedly writes four
256-byte patterns at `$3000-$33FF`, including two read-back/transformation paths, and verifies every
data write against its address-derived expected value. The measurement keeps counters rather
than retaining millions of trace entries; the initial trace and result blocks remain available.
The software stress reference verifies 4,096 writes over repeated passes with zero pattern errors.

Clock reads and FIFO-stall snapshots are batched every 4,096 transactions. The file reports:

- `ran`, `elapsed_us`, `accesses`, `reads`, `writes`, `errors`, and `io_timeout`.
- `rate_hz` and an exact `target_met` comparison against 2,216,500 serviced accesses per second.
- `clk_sys`, the actual fixed-point `divider256`, and `nominal_us` computed from 24 PIO clocks
  per read and 25 per write, without stalls.
- `tx_stall_blocks` and `rx_stall_blocks`: blocks in which the corresponding sticky PIO FIFO
  stall bit was observed, not counts or durations of individual stalls.
- DVI frame-counter progress, checked-write count, a `verified` flag, and the first incorrect
  address/value if a data mismatch occurs.

`verified=1` requires nonzero writes, every write checked, no pattern errors, and no I/O timeout.
A stalled FIFO wait is abandoned after the measurement deadline plus 100 ms; the partial metrics
are still saved. `complete=1` describes only the initial probe. Three beeps and `SAFE TO POWER OFF`
describe successful file saving, not a passing rate or data check.

The version-3 board run used switches 2-4 on and a FAT32 drive, with power connected through the
30-second test and subsequent save. Its first physical result is recorded below. The next
board run uses the version-4 protocol after that result.

The timer-derived rate measures serviced transactions under this instrumented flat-bus load,
not independently measured PHI2 frequency, duty cycle, or worst-case response latency. Checked
data and timing instrumentation themselves consume service time. A mixed read/write stream can
miss the target solely because of the existing 25-clock write path; compare `nominal_us` with
`elapsed_us` before attributing all loss to host servicing. DVI frame progress is not proof of
correct HDMI pixels. USB polling/writing and Gamate hardware events are not serviced during the
hot loop. This is a bring-up measurement, not evidence of sustained Gamate gameplay.

#### First physical sustained result (2027-01-01)

The version-3 capture has 541 initial transactions, no overflow, the completion write, and the
same five completed CPU/interrupt result blocks as the version-2 captures. Its stress metrics are
internally consistent with the reported divider, counts, elapsed time, and exact target comparison:

| Metric | Physical result |
| --- | ---: |
| Elapsed time | 30,001,106 us |
| Accesses | 47,976,448 |
| Reads / writes | 43,296,712 / 4,679,736 |
| Checked writes / errors / I/O timeout | 4,679,736 / 0 / 0 |
| Verified / target met | 1 / 0 |
| Serviced rate | 1,599,155 Hz (integer report) |
| Target | 2,216,500 Hz |
| System clock / divider256 | 252,000,000 Hz / 1,213 |
| No-stall nominal time | 21,738,077 us |
| TX-stall blocks / RX-stall blocks | 11,713 / 0 |
| DVI frame-counter progress | 1,800 |

Data verification passes, but the service rate is 27.852% below target. The weighted no-stall
PIO model predicts about 2,207,024 Hz, only 0.428% below target; the extra clock in the write
path cannot explain the measured deficit. Elapsed time exceeds nominal time by 8,263,029 us,
or 27.542% of elapsed time. This is time beyond the modeled PIO sequence, not an independently
measured stall duration.

TX starvation is observed in every 4,096-access block; RX-full stalls are not observed. This is
consistent with read-response/servicing delay, but does not separate the FIFO handshake, checked
instrumentation, interrupt work, flash/SRAM contention, or DVI load. DVI's counter advances at
about 59.998 frames/s; that is progress evidence, not visual or timing-quality validation.
One run does not establish worst-case response latency or repeatability.

The current flat-bus implementation has not passed the Gamate-rate feasibility gate, even before
adding Gamate hardware work. Next isolate measurement overhead with checked versus lean service,
then compare DVI load under otherwise identical conditions and inspect the read-response path.
Do not compensate by changing Gamate timing, skipping hardware events, or claiming the 25-clock
write path explains the whole deficit. Any optimization must retain data correctness and be
validated on the board; the original trace remains external.

#### Version-4 checked/lean and DVI isolation probe

The version-4 image runs four 30-second phases in one boot, after the unchanged initial CPU/interrupt
capture:

| Phase | Per-write checks | DVI |
| --- | --- | --- |
| 0 | Enabled | On |
| 1 | Disabled (lean) | On |
| 2 | Enabled | Off |
| 3 | Disabled (lean) | Off |

Each phase reinitializes the PIO state machine, clears the four stress-data pages, and starts
the same program at `$7000`. Reset is held low for 64 serviced bus accesses, then a bounded
warmup waits for the first `$7000` read. The timer starts when serving that pending opcode read;
reset/warmup is excluded. The original `RESULT` blocks and captured trace remain available.
Both loop variants retain read/write counters, 4,096-access timing/FIFO sampling, and the same
I/O timeout. A compile-time selection removes per-write pattern verification only in lean
phases. The PIO sequence, divider policy, system clock, and CPU workload are not accelerated.
The reset boundaries and DVI callback hook make this a new controlled comparison, not an
instruction-for-instruction reproduction of the version-3 servicing implementation.

A probe-only linker wrapper installs a scanline callback on core 1 with its interrupts disabled
during installation. For phase 2, core 0 requests an orderly stop through atomics. The callback
stops DMA control channels before data channels, disables the DVI serialiser/PWM clock, checks
that those DMA channels and PIO/PWM outputs are inactive, and parks core 1 with interrupts
disabled. This avoids resetting a core while it may hold a queue lock. System clock and DVI
allocations are retained, so this isolates ongoing encoder/DMA/display activity, not memory
footprint. Stop acknowledgement has a 500 ms timeout; failure is reported and both off phases
remain `ran=0`. DVI is not restarted before saving.

The saved file identifies `probe=4 complete=... phases=4 dvi_stopped=...`. Each phase has five
`STRESS phase=N ...` lines: mode/counts/timeouts, rate/nominal time/DVI frames, clock/FIFO stalls,
per-write verification, and final-memory verification. A reset/warmup failure is reported as
`warmup_failed=1 ran=0`; later phases can still run. An I/O timeout preserves partial metrics.

After each timed phase, with CPU PIO stopped, all 1,024 stress-data bytes are checked against the
four expected patterns. `memory_verified=1` requires a completed non-timeout run, at least 1,024
writes, all 1,024 bytes checked, and no final-memory error. It is weaker than per-write checking:
transient corruption that is later overwritten may escape it. Lean phases always have
`checked_writes=0 verified=0`, even when final memory passes. Checked phases require both the
full per-write check and final-memory check for `verified=1`. Neither verification flag proves
the rate target, independently measured PHI2 timing, or correct HDMI pixels.

For a version-4 board run, flash `build/neo6502-probe-firmware/firmware_usb.uf2`, keep switches 2-4 on,
and insert the same FAT32 drive before power-up. Allow about two minutes plus file saving.
**HDMI intentionally goes dark for the final minute; do not unplug at that point.** Wait for the
repeating three-long-beep success pattern, then provide the overwritten `SWK-NEO6502-TRACE.TXT`.
Five rapid beeps still indicate a save failure. The SD image remains build-compatibility only.

The USB and SD version-4 builds and the two focused software probe tests pass. Software coverage
includes both checked/lean workloads, final-memory corruption detection, phase-output fields,
and rejection of skipped, warmup-failed, timeout, zero-time, and zero-write verification.
Both UF2 files pass block-count, magic, payload-size, flash-address, and RP2040-family checks.
The linked callback and both inlined timing loops run from SRAM. The final USB main-SRAM static
span is 181,800 bytes, leaving an 80,344-byte unallocated link-time span, not measured free heap.

Build identities (SHA-256):

- USB: `f92f955141c5c99fb3e6d831a12b0b0e704f8549ed539c61b989453efdf1554d`
- SD compatibility: `8daf0dc3b5fad2ad57ff5f3a1086f0132d477e31721efaf69d04e93c4db3981a`

The first physical four-phase result is recorded below. Broader reset/stop repeatability and
independent pin-edge timing remain unproven; this image does not resolve the Gamate-rate deficit.

#### First physical four-phase result (2027-01-01)

The supplied version-4 USB capture reports `complete=1 phases=4 dvi_stopped=1`, 541 initial
transactions, and no overflow. Its five CPU/interrupt result blocks match the earlier physical
captures. The normalized initial workload has 521 transactions and matches the three-boot
reference SHA-256 recorded above. The external file was read directly; only derived results
are retained here.

All four phases have `ran=1 warmup_failed=0 io_timeout=0`. They use the same 252,000,000 Hz system
clock and `divider256=1213`. Access totals equal reads plus writes, integer rates and nominal
times recompute exactly, and each phase samples `(accesses - 1) / 4096` blocks after its separately
counted first opcode read.

| Metric | 0: checked, DVI on | 1: lean, DVI on | 2: checked, DVI off | 3: lean, DVI off |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time (us) | 30,002,312 | 30,001,614 | 30,001,118 | 30,000,590 |
| Accesses | 49,766,401 | 55,758,849 | 50,753,537 | 55,472,129 |
| Reads | 44,912,068 | 50,319,998 | 45,802,916 | 50,061,246 |
| Writes | 4,854,333 | 5,438,851 | 4,950,621 | 5,410,883 |
| Serviced rate (integer Hz) | 1,658,752 | 1,858,528 | 1,691,721 | 1,849,034 |
| Below 2,216,500 Hz target | 25.163% | 16.150% | 23.676% | 16.579% |
| No-stall nominal time (us) | 22,549,103 | 25,264,275 | 22,996,373 | 25,134,362 |
| TX-stall blocks | 12,150 | 13,613 | 12,391 | 13,543 |
| DVI frame-counter progress | 1,800 | 1,800 | 0 | 0 |
| Checked writes | 4,854,333 | 0 | 4,950,621 | 0 |
| Full per-write `verified` | 1 | 0 | 1 | 0 |
| Final-memory `memory_verified` | 1 | 1 | 1 | 1 |

Checked phases report zero write errors. Every phase checks all 1,024 final-memory bytes with
zero errors; lean phases correctly do not claim full per-write verification. RX-full stalls
are zero in every phase. DVI-stop acknowledgement and zero frame progress support successful
shutdown for this run, and all four bounded reset/warmups complete. These are built-in
diagnostics, not independent electrical measurements or a general repeatability guarantee.

Removing per-write checks improves serviced rate by 12.044% with DVI on and 9.299% with DVI off.
Turning DVI off improves the checked phase by only 1.988%; the lean off phase is 0.511% slower
than the lean on phase. DVI generation is therefore not the dominant observed deficit in this
workload. The small inconsistent DVI effect must not be treated as a repeatable negative cost:
the phases are sequential, not randomized or repeated samples.

The fastest phase still needs 19.261% more throughput to reach the target. Lean phases exceed
their modeled no-stall times by 4,737,339 and 4,866,228 us, respectively. Every sampled block
still observes TX starvation, but these counters do not measure stall count or duration.
Removing checking explains a material part of the earlier deficit; neither removing checking
nor stopping DVI passes the rate gate.

The next focus is the SRAM bus-service loop and PIO address/read-response handshake, including
how much of each nominal CPU cycle is actually available to return a byte. Audit generated
instructions and any remaining hot-path helpers/literals, and isolate probe-only periodic
interrupt overhead if needed. The entry/timed loops already run from SRAM; moving only the
entry function there is not a new fix. Do not raise the nominal CPU rate to hide wait states,
shorten multiplexed-bus setup/hold delays without evidence, or disable Gamate hardware events
in the eventual frontend. Gamate hardware work and cache-miss latency remain separate,
unmeasured feasibility requirements.

#### Version-5 dedicated SRAM bus-loop probe

The version-4 linked-code audit confirms that GCC inlined both timed loops into the much larger
CPU entry function. The generated read paths poll TX fullness before replying and update the
phase's read counter in memory on every access. These are concrete software costs to isolate
before changing the multiplexed-bus waveform.

Version 5 runs four 30-second phases with DVI and ordinary RP2040 interrupts active throughout:

| Phase | Bus servicing | Per-write checks |
| --- | --- | --- |
| 0 | Baseline: blocking TX, per-access counters | Enabled |
| 1 | Baseline: blocking TX, per-access counters | Disabled |
| 2 | Fast: direct TX, batched counters | Disabled |
| 3 | Fast: direct TX, batched counters | Enabled |

All four timed loops are dedicated, non-inlined SRAM functions. Keeping them out of the CPU
entry function gives the compiler a separate register-allocation context; this is not a claim
that all stack spills disappear. Consequently even the version-5 baseline is a new compiled
control, not an instruction-identical version-4 binary. Compare phases within this image.

The fast read path writes its response directly to TX without polling fullness. This relies
on the single-reader bus protocol: the physical CPU cannot issue another read until the PIO
consumes the previous response and finishes that cycle. Only the pending first opcode and
actual read requests receive replies; no speculative bytes are queued. `TXOVER` is sampled
and cleared alongside the existing FIFO flags. Any overflow block prevents `target_met`,
`memory_verified`, and `verified` from reporting success.

Fast phases use the existing block-loop completion count and a local write count to commit
read/write totals once per block, including a partial block on timeout. Reads do not update
the phase counter in memory individually. Write-only pattern checking is shared with the
baseline wrapper, so checked fast phases still verify every write. The original first-opcode
count, reset/warmup, synthetic workload, 4,096-access sampling, timeout, and final-memory checks
remain in place. The PIO program, divider policy, system-clock target, GPIO waveform, and
hardware interrupt delivery are unchanged.

The USB file identifies `probe=5 complete=... phases=4`. Mode lines add `fast=0/1`; FIFO lines
add `tx_overflow_blocks`. As before, lean phases cannot claim full per-write verification.
The version-4 DVI-stop callback/linker hook is removed for this image. **HDMI stays on for all
four phases and file saving.** Allow about two minutes plus saving, keep switches 2-4 on,
insert the FAT32 drive before boot, and wait for the repeating three-long-beep success pattern.

USB and SD compatibility images build, and both focused software tests pass. The shared CPU
workload gives identical baseline/fast access and read/write totals, including an incomplete
final batch; checked fast writes and final-memory results agree with the baseline. Tests also
cover the new fast-mode output and rejection of TX overflow. Linked-code inspection confirms
four separate SRAM loops and a lean fast read path with no TX-fullness poll or per-read phase
counter store. Both UF2 files are checked separately before handoff.

The USB main-SRAM static/unallocated spans are 182,280/79,864 bytes; the latter is not measured
free heap. Build identities (SHA-256):

- USB: `e08382ad7c632ceb3ec1e042727466292424ca17d0fe5ffe708ec2aa1826689f`
- SD compatibility: `e398f1eaf8bc4d6dae7a05891b6816161b765d510470a1a8ed94f70c2a411ef7`

The first physical result below demonstrates a gain and no observed TX overflow in this run.
Broader repeatability remains unproven and no target-rate pass is claimed. Waveform retiming
requires verified CPU/transceiver timing constraints rather than assumed setup/hold margins.

#### First physical version-5 bus-loop result (2027-01-01)

The supplied USB capture reports `probe=5 complete=1 phases=4`, 541 initial transactions, and
no overflow. All five CPU/interrupt result blocks match the earlier physical captures, and
the normalized 521-access initial workload matches the recorded three-boot SHA-256. The file
was read directly from the external drive; only derived observations are retained.

All four phases complete with `ran=1 warmup_failed=0 io_timeout=0`. They retain the same
252,000,000 Hz system clock and `divider256=1213`. Access totals, integer rates, nominal times,
mode flags, and block counts recompute consistently. Each phase advances the DVI frame counter
by 1,800, with DVI on throughout.

| Metric | 0: baseline checked | 1: baseline lean | 2: fast lean | 3: fast checked |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time (us) | 30,000,497 | 30,000,837 | 30,000,008 | 30,000,391 |
| Accesses | 51,957,761 | 56,594,433 | 59,932,673 | 58,859,521 |
| Reads | 46,889,677 | 51,074,077 | 54,086,697 | 53,118,223 |
| Writes | 5,068,084 | 5,520,356 | 5,845,976 | 5,741,298 |
| Serviced rate (integer Hz) | 1,731,896 | 1,886,428 | 1,997,755 | 1,961,958 |
| Below 2,216,500 Hz target | 21.863% | 14.892% | 9.869% | 11.484% |
| No-stall nominal time (us) | 23,542,006 | 25,642,877 | 27,155,430 | 26,669,186 |
| TX-stall blocks | 12,685 | 13,817 | 14,632 | 14,370 |
| Checked writes | 5,068,084 | 0 | 0 | 5,741,298 |
| Full per-write `verified` | 1 | 0 | 0 | 1 |
| Final-memory `memory_verified` | 1 | 1 | 1 | 1 |

Both checked phases verify every write without errors: 10,809,382 checked writes in total.
Every phase checks all 1,024 final-memory bytes with zero errors. TX-overflow and RX-full
stall blocks are zero throughout. Lean phases correctly retain `checked_writes=0 verified=0`;
their snapshot checks do not exclude transient errors later overwritten.

Within this image, the fast path improves checked throughput by 13.284% and lean throughput
by 5.901%. Removing checking improves the baseline by 8.923%, but the fast path by only 1.825%.
This supports keeping direct replies and batched counters as the next experimental reference,
including the fast checked mode for correctness validation. These comparisons do not isolate
direct TX from batched counting, and version-4/version-5 differences cannot be attributed solely
to the separate SRAM-function layout.

The fastest phase still needs 10.950% more throughput to meet the target; all `target_met`
flags remain zero. Fast lean and fast checked exceed their modeled no-stall times by 2,844,578
and 3,331,205 us, respectively. Every sampled block still observes TX starvation, but these
flags do not measure individual stall durations or independently identify their cause.

Next isolate remaining polling/interrupt overhead and the PIO read-response window with the
fast path held constant. Do not assume the residual deficit is entirely PIO or interrupts,
retune the nominal clock to hide wait states, or disable Gamate events in the real frontend.
The gain is measured under this synthetic workload in one sequential four-phase boot, not a
general worst-case deadline guarantee. Gamate peripheral work and storage/cache misses remain
unmeasured, and DVI counter progress does not establish correct pixels.

#### Bounded feasibility investigation

Keep version 5 as the measured reference, but do not commit to an open-ended sequence of
flat-memory loop optimizations. The next work has two gates:

1. **Timing/resource isolation.** Hold the fast bus loop, synthetic workload, system clock,
   divider, and DVI activity constant while comparing ordinary core-0 interrupts enabled
   versus masked. Masking is a bounded diagnostic, not a production policy; core-1 DVI
   interrupts and DMA remain active. Inspect the linked polling/reply path and interrupt
   boundaries. Separately diagram address capture through data reply in the existing PIO:
   the whole CPU-cycle duration is not available for servicing a read. External PHI2/data
   measurements are needed to establish electrical margins and individual stall durations.
   SRAM code/data placement and contention with core 1/DMA remain controlled follow-ups,
   not variables to change in the same interrupt comparison.
2. **Minimal Gamate workload.** After this isolation run, add a purpose-written synthetic
   cartridge that exercises the hardware bus, LCD, AY, mapper, and interrupt timing before
   spending many more iterations closing the flat-memory deficit. Reaching the target with
   only SRAM reads/writes is insufficient; the real frontend needs margin for peripheral work.

If the reply window is structurally insufficient, reconsider the PIO/service architecture
using verified CPU/transceiver timing constraints rather than increasing the nominal CPU
clock to conceal stalls. The earlier small DVI-off effect lowers the priority of display
shutdown but does not exclude memory contention. W65C02 compatibility and cartridge cache-miss
latency are independent feasibility gates; neither is solved by faster flat-memory servicing.

#### Version-6 core-0 interrupt isolation probe

This iteration changes one runtime variable: core-0 interrupt delivery. All four phases use
fast direct replies and batched counters, with DVI running and ordinary core-1 DVI interrupts
and DMA left untouched. Each checked/lean pair calls the same dedicated SRAM function instance
with interrupts on and off; masking is outside the timed loop, not a separate compiled loop.

| Phase | Bus servicing | Per-write checks | Core-0 interrupts |
| --- | --- | --- | --- |
| 0 | Fast | Enabled | Enabled |
| 1 | Fast | Disabled | Enabled |
| 2 | Fast | Disabled | Masked |
| 3 | Fast | Enabled | Masked |

The fork's startup enables PWM audio sample interrupts and a 50 Hz sound-manager timer even
for the flat-memory probe. These are included in the ordinary-interrupt cost being isolated;
this experiment does not distinguish individual interrupt sources. In masked phases PWM
hardware continues with the last sample, but sample servicing and the core-0 timer callbacks
are suspended. This is not a Gamate audio implementation or an acceptable production policy.

Each phase still resets/warms up with interrupts enabled. Immediately before calling the
timed function, the probe saves and masks core-0 interrupts and verifies that the saved state
was enabled. An unexpected already-masked state skips the phase, reports `irq_setup_failed=1`,
and cannot claim rate or integrity success. Enabled phases immediately restore the saved state;
masked phases retain it until the function returns. Both normal completion and bounded receive
timeout return through the same interrupt-restoration path, before status output or USB saving.
The RP2040 hardware timer used for elapsed time and receive timeouts does not require interrupts.
Final-memory checking runs after stopping the CPU PIO and is excluded from the timed interval.

The saved file identifies `probe=6 complete=... phases=4`. Mode lines add `core0_irqs=0/1`;
FIFO lines add `irq_setup_failed`. Full checked-write verification, weaker lean final-memory
checking, FIFO overflow rejection, workload, PIO program, divider, and nominal clock policy
are unchanged. The baseline-only version-5 loop instances are no longer linked, so compare
phases within this image rather than attributing cross-build changes solely to interrupts.

Static inspection of the unchanged PIO gives the following read sequence:

```text
PHI2 high -> capture upper address -> capture lower address / push request
          -> select data buffer -> read/write branch -> output direction
          -> data reply (waits if unavailable) -> PHI2 low / release data
```

The short request-to-reply portion, not the whole CPU-cycle budget, is the relevant service
deadline. This is a control-flow diagram, not an electrical timing measurement. Do not shorten
buffer setup or data hold intervals without verified W65C02/transceiver constraints.

Both focused software tests pass, including enabled/masked mode output and rejection of IRQ
setup failure without weakening masked-phase integrity checks. USB and SD images build.
Linked inspection confirms two dedicated SRAM loop instances shared across the on/off modes,
and emitted interrupt save/mask/restore instructions around both calls. Both UF2 files pass
block numbering, payload, flash-address, and RP2040-family checks; authored/built sources match.
The first physical result is recorded immediately below.

USB main-SRAM static/unallocated spans are 181,256/80,888 bytes, with two 2,048-byte scratch
stacks. Unallocated span is a link-time bound, not free heap or a safe frontend budget.
Build identities (SHA-256):

- USB: `d7b967f910716b0f9763fb76d81f576246692631bff46ee511424a0d3e71ba4c`
- SD compatibility: `484c161f2220fee8ca0e306e202eff2b616bf27ffc3f03036924f6bf21add1bd`

For the physical run, keep switches 2-4 on, insert the FAT32 USB drive before boot, and allow
about two minutes plus saving. HDMI stays on throughout; audio sample servicing pauses during
phases 2-3. Wait for the repeating three-long-beep save-success pattern, then provide the new
trace. Compare phase 0 with 3 and phase 1 with 2, checking integrity and DVI progress alongside
rates. A single sequential boot remains exploratory, not a repeatability or worst-case guarantee.
Large gains would justify source-specific interrupt/audio scheduling work; small gains would
shift attention to the reply window and memory contention. Neither outcome proves Gamate
feasibility: the next gate remains the minimal synthetic peripheral workload.

#### First physical version-6 interrupt-isolation result (2027-01-02)

The supplied USB capture reports `probe=6 complete=1 phases=4`, 541 initial transactions,
and no overflow. The normalized 521-access workload has the same recorded SHA-256 as earlier
physical runs, and all five result records match. All four phases report `ran=1`,
`warmup_failed=0`, `io_timeout=0`, and `irq_setup_failed=0`; each advances DVI by 1,800 frames.
Checked and lean pairs therefore ran with their intended core-0 interrupt states.

| Metric | 0: checked/on | 1: lean/on | 2: lean/masked | 3: checked/masked |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time (us) | 30,001,969 | 30,001,443 | 30,000,330 | 30,001,265 |
| Accesses | 58,843,137 | 59,887,617 | 60,624,897 | 59,584,513 |
| Serviced rate (integer Hz) | 1,961,309 | 1,996,157 | 2,020,807 | 1,986,066 |
| Below 2,216,500 Hz target | 11.513% | 9.941% | 8.829% | 10.396% |
| No-stall nominal time (us) | 26,661,763 | 27,135,015 | 27,469,076 | 26,997,679 |
| TX-stall blocks | 14,366 | 14,621 | 14,801 | 14,547 |
| Checked writes | 5,739,700 | 0 | 0 | 5,812,015 |
| Full per-write `verified` | 1 | 0 | 0 | 1 |

Access totals, integer rates, and nominal times recompute exactly. The two checked phases
verify 11,551,715 writes with no errors. All phases verify 1,024 final-memory bytes with no
errors; their TX-overflow and RX-full-stall block counts are zero.

Within this image, masking core-0 interrupts improves lean throughput by 1.235% (phase 2
versus 1) and checked throughput by 1.262% (phase 3 versus 0). The enabled-pair result is
effectively unchanged from version 5's equivalent fast phases: checked is 0.033% slower and
lean is 0.080% slower, which is useful cross-build consistency evidence but not a formal
repeatability study. Removing write checking gains 1.777% with interrupts enabled and 1.748%
with interrupts masked in this run.

Interrupts are therefore measurable, but not the principal remaining cost. The fastest
phase still needs 9.684% more throughput to meet target and exceeds weighted PIO nominal
time by 2,531,254 us. All sampled blocks still observe TX starvation. Masking interrupts
reduces neither TX-starvation occurrence nor its unknown duration to zero.

This one ordered run does not separate PWM audio from the 50 Hz timer, remove core-1/DMA
memory contention, or measure individual stall duration. Keep global masking as diagnostic
evidence only. The next work should move to a measured reply-window/timing hypothesis and
then the synthetic Gamate peripheral workload, rather than treating further broad interrupt
suppression as a route to feasibility. The lean snapshot check cannot exclude a transient
write error later overwritten, although the checked phases retain full coverage.

#### Version-7 core-1/DVI contention probe

The version-6 result measured only a 1.2% contribution from global core-0 interrupt masking,
so the next controlled comparison is core-1/DVI activity. Version 7 retains the exact fast
direct-reply and batched-counter source loop and keeps core-0 interrupts enabled in all phases.
The four phases use the same 30-second workload and nominal PIO clock:

| Phase | Per-write checks | DVI/core 1 | Core-0 interrupts |
| --- | --- | --- | --- |
| 0 | Enabled | Active | Enabled |
| 1 | Disabled | Active | Enabled |
| 2 | Disabled | Stopped | Enabled |
| 3 | Enabled | Stopped | Enabled |

The build restores a probe-only linker wrapper around PicoDVI's
`dvi_scanbuf_main_16bpp()`. At wrapper entry on core 1 it replaces the scanline callback
and acknowledges readiness. Immediately after phase 1, core 0 requests a stop. The next
callback runs only after PicoDVI releases its queue locks, disables the three TMDS DMA
control/data channel pairs, aborts them, disables the TMDS serialiser, and confirms that DMA,
PIO state machines, and the DVI clock PWM are inactive before parking core 1 with `WFE`.

`dvi_stopped=1` in the trace header is therefore stronger evidence than zero frame progress
alone. A hook or inactivity timeout skips the off phases rather than labeling a DVI-on run as
off. DVI remains stopped through USB trace saving; status continues through UART because the
console's HDMI output is no longer advancing. This stop path is diagnostic and irreversible
until reboot, not a production display policy.

The file identifies `probe=7 complete=... phases=4 dvi_stopped=...`. Phase mode output retains
`fast=1 core0_irqs=1` and reports `dvi=1` only for the first pair. All integrity, FIFO,
warmup, timeout, setup-failure, and full-write checks from version 6 remain. Only checked
phases can claim `verified=1`; final-memory checks in lean phases remain snapshot checks.

Both focused software tests pass. USB and SD images build and pass UF2 payload, block,
address, RP2040-family, and authored/source comparison checks. Linked inspection confirms
the two shared fast SRAM loop instances, the DVI wrapper/callback, and IRQ save/restore
instructions. USB main-SRAM static/unallocated spans are 181,880/80,264 bytes, with two
2,048-byte scratch stacks. These are link-time bounds, not free heap measurements. Build
identities (SHA-256):

- USB: `f74124c0893b11b2d47f6c24e1e945c1aff2c4bb28a7dcf1cff6fcbffd65c654`
- SD compatibility: `73ccf07d23b93be31f23eb75bcf4e837eba70b3548212d1c19d65c089ab5ac4e`

For the physical run, keep switches 2-4 on and insert the FAT32 USB drive before boot. Allow
about two minutes plus saving. The display should stop after phase 1; UART remains available,
and the final three-long-beep pattern still indicates a successful save. Compare phase 1 with
2 and phase 0 with 3, requiring zero off-phase DVI frame progress and `dvi_stopped=1`.
This run isolates active DVI/core-1 contention relative to the previously measured interrupt
cost, but not the original electrical response deadline or future Gamate peripheral work.

#### First physical version-7 DVI-isolation result (2027-01-02)

The supplied USB capture reports `probe=7 complete=1 phases=4 dvi_stopped=1`, 541 initial
transactions, and no overflow. The normalized 521-access workload retains the recorded
SHA-256, and all five result records match earlier physical captures. Every phase reports
`ran=1 warmup_failed=0 io_timeout=0 irq_setup_failed=0`. The first pair advances 1,800 DVI
frames each; the stopped pair advances zero frames, consistent with the explicit DVI inactivity
acknowledgement.

| Metric | 0: checked/on | 1: lean/on | 2: lean/stopped | 3: checked/stopped |
| --- | ---: | ---: | ---: | ---: |
| Elapsed time (us) | 30,001,447 | 30,000,744 | 30,000,502 | 30,001,214 |
| Accesses | 58,793,985 | 59,887,617 | 60,035,073 | 58,867,713 |
| Serviced rate (integer Hz) | 1,959,704 | 1,996,204 | 2,001,135 | 1,962,177 |
| Below 2,216,500 Hz target | 11.586% | 9.939% | 9.716% | 11.474% |
| No-stall nominal time (us) | 26,639,492 | 27,135,015 | 27,201,828 | 26,672,898 |
| TX-stall blocks | 14,354 | 14,621 | 14,657 | 14,372 |
| Checked writes | 5,734,905 | 0 | 0 | 5,742,097 |
| Full per-write `verified` | 1 | 0 | 0 | 1 |

Access totals, integer rates, and nominal times recompute exactly. The checked phases verify
11,477,002 writes without errors. All phases verify 1,024 final-memory bytes without errors;
TX-overflow and RX-full-stall block counts are zero.

Stopping DVI improves lean throughput by 0.247% (phase 2 versus 1) and checked throughput by
0.126% (phase 3 versus 0). The active-DVI rates closely reproduce version 6: phase 0 is 0.082%
slower and phase 1 is 0.002% faster. The lean DVI-on access count is exactly the same across
the two images, though their elapsed times differ slightly. Full write checking changes
enabled-DVI throughput by -1.828% and stopped-DVI throughput by -1.947% in this run.

DVI/core-1 activity is therefore measurable but not the main remaining cost. The fastest
phase still needs 10.762% more throughput, exceeds weighted PIO nominal time by 2,798,674 us,
and remains below target despite all DVI DMA, PIO, and clock PWM activity being stopped. All
sampled blocks still observe TX starvation.

Combined with version 6, the result supports ending broad ISR/display suppression as the
primary approach. The remaining work should target the read request-to-reply window and
measure where the ARM/service path waits relative to the physical bus. A single ordered run
does not measure individual stall duration, pin-edge timing, ISR-attribution details, or
repeatability. Lean final-memory checks can still miss transient faults, and future Gamate
peripheral/cache workloads remain outside this measurement.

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
./build/neo6502-cpu-reference --stress
ctest --test-dir build -R '^neo6502-(probe|stress)$' --output-on-failure
```

`--firmware` prints the shared-workload trace and result records in the probe's version-2 format.
It models IRQ as a held level and NMI as an edge triggered by the same control writes as the board.
The software model's instruction-boundary interrupt sampling does not reproduce the board's
unmeasured physical pin timing. The no-argument mode retains the isolated reference cases below.
`--stress` executes the sustained payload for repeated passes and prints software read/write
counts; its execution speed is not a physical-board timing reference. The stress CTest also
checks write-error detection and the exact target-rate boundary.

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
