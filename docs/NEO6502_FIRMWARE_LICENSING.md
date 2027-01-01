<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# Neo6502 firmware licensing review

This is an engineering review, not a legal opinion. It records the initial review of the fork at
commit `a0bc7c959244145f87283a7665767d4d215406a9`; review the actual source and dependency
revisions used by any release. The [firmware plan](NEO6502_FIRMWARE_PLAN.md) tracks the remaining
work.

## Firmware and hardware

- The [upstream firmware repository](https://github.com/paulscottrobson/neo6502-firmware) and
  the fork's root `LICENSE` identify the firmware project as MIT licensed, with a 2023 Paul Robson
  copyright notice. Preserve the copyright and permission notice when distributing copies or
  substantial portions. Individual files and included dependencies can carry different terms.
- The [Olimex Neo6502 board repository](https://github.com/OLIMEX/Neo6502) describes its hardware
  as CERN-OHL-S-2.0 and its software as GPLv3. This statement applies to material from that
  repository; it does not by itself establish the license for every separate firmware project.
  Check the origin and license of any board-repository material before reuse.
- Superwhizkid is GPL-2.0-or-later. MIT-licensed firmware code can be combined with it while
  preserving upstream notices. A distributed combined firmware must meet the applicable GPL
  obligations, including corresponding source. GPLv3 is an available choice for the combined
  distribution if a selected dependency requires it; that does not replace third-party notices.

## Reviewed components and outstanding work

- `core/firmware/include/system/wdc65C02cpu.h` carries an Andre Weissflog zlib license notice.
  Retain the notice in source distributions and plainly mark altered source versions.
- `core/firmware/lib/fatfs/source/ff.c` and related files carry ChaN's FatFs notice and terms.
  Preserve the notices and verify the actual files selected in each build.
- The build references Pico SDK, TinyUSB, PicoDVI, and an SD-card library. Pico SDK and PicoDVI
  publish BSD-style licenses, but each pinned revision and the files actually linked into the USB
  and SD-card variants still need an inventory. Environment-provided dependency paths can change
  what a build uses. Review transitive dependencies, build tools and their output as applicable,
  and preserve all required notices.
- `core/firmware/common/bootdisplay/LOGO-Olimex.eps` contains a Corel copyright notice. Its
  presence does not establish redistribution rights for the asset. Determine its provenance and
  whether it or derived data is included in the intended firmware before distribution. Review fonts,
  graphics, ROMs, and other generated or bundled assets in the same way.
- Never include commercial Gamate BIOS or cartridge data in the repository or distributed firmware.

The validated 2026-12-31 upstream USB and SD-card build fetched these exact revisions:

| Dependency | Revision | Observed top-level license |
| --- | --- | --- |
| Pico SDK | `079c6f39023649b154152db30f1d781e884879bc` (2.3.1) | BSD 3-Clause |
| TinyUSB | `dae3f9a366bfcddbf9dcf1b48d7500286a849539` (0.21.0) | MIT |
| PicoDVI | `dccd738bfa9af75badcb32acde3e41bd6a3fa30a` | BSD 3-Clause |
| no-OS-FatFS-SD-SPI-RPi-Pico | `bbccc5d2deea09e128e2576ef35f72b473c5ba5f` | Apache-2.0 |
| FatFs bundled in the SD dependency | R0.15 | ChaN/FatFs BSD-style terms |

This table inventories the declared build inputs, not every transitive Pico SDK or TinyUSB
component. The USB and SD images link different storage paths, and the asset conversion steps
consume additional files from the fork. A release still requires a per-configuration linked-code
and generated-asset audit.

Before distributing firmware, record the exact fork and dependency revisions, licenses and notices,
selected assets, applicable combined-work license, and a reliable way to obtain corresponding
source and build instructions. The initial review does not establish that every possible fork build
is ready for distribution.
