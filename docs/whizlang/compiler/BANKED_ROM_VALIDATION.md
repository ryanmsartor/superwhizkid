<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang banked ROM validation

The following local experiment checks boot and mapper activity for synthetic WhizLang cartridges.
It does not establish compatibility for all banked programs or original hardware.

- **256 KiB:** four functions, each containing 350 conditional increments, called twice. Assembly
  optimization was enabled; oversized functions were split by the banked build.
- **512 KiB:** twenty functions, each containing 250 increments, called twice. Assembly optimization
  was disabled.
- **BIOSes:** locally supplied UMC and Bit Corporation firmware, plus the project's SWK firmware.
- **Run:** `gamateboot` with 32 post-entry frames per cartridge and BIOS; no controller inputs.

All six runs passed cartridge protection and reached `$6020`. At frame 32, each had returned to
the fixed-bank runtime halt at `$6262`, with mapper bank zero selected. Each 256 KiB run recorded
68 bank changes; each 512 KiB run recorded 76. These observations establish boot and bank activity,
not the value of the program's final variables. Automated synthetic-BIOS tests separately check
the expected final counter for generated 256 KiB and 512 KiB programs.

The two commercial BIOS images were used locally as black boxes. No firmware or cartridge bytes
are included in this record.

An expanded PaddleMate experiment exercises the pointer-bearing calls used by a real WhizLang
program. It adds 41 reachable no-op functions of 1,000 instructions each to the example, leaving
all game logic unchanged. The automatic build selects 64 KiB and the generated bank call path
handles the original fixed-string and score-formatted `$F012` descriptors, the `$F015` bitmap,
the `$F01B` background stream, and the `$F027` compositor inputs. A 32-frame post-entry run passed
protection, reached `$6020`, remained alive through frame 32, and returned to bank zero with
SWK, Bit Corporation, and UMC BIOS images. Each BIOS recorded 78 bank changes. This test
establishes boot and mapper activity for this generated program, not identical output across BIOSes
or every possible PaddleMate pointer and interrupt schedule.
