# Runtime observations of cartridge RAM mirrors

These are observations from the superwhizkid emulator, not a proof that other paths or physical
hardware behave identically. They complement the [static reachability analysis](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md).
The watchpoint records the CPU-visible address, instruction PC, access type, dummy-cycle status,
first post-entry frame, and number of matching events. It does not retain cartridge or BIOS bytes.

## Local corpus pass

The local user-supplied collection contained 62 cartridge images. Each was run with both the UMC
and Bit BIOS for 1,000 frames after reaching cartridge entry `$6020`: 124 runs in total. The input
schedule pressed A for 10 frames starting at frames 120, 300, and 500. Watchpoints covered
`$0400-$1FFF` after entry, including BIOS and cartridge execution and dummy bus accesses.

| Game | BIOS | First frames | Instruction PC | Observed access | Count |
| --- | --- | --- | --- | --- | ---: |
| Riddle of the Ancient Tomb | UMC and Bit | 133–134 | `$6CBF` | Non-dummy reads `$0C01-$0C1C` | 28 per BIOS |

No other mirror bus accesses were observed in these runs; no event records were dropped. In the
Riddle listing, `$6CBF` decodes as `LDA ($00),Y`. This is an observed indirect read in the emulator,
not merely an absolute operand decoded from the ROM. The static report now recognizes a banked
nested pointer-table path to this instruction, including these addresses as structural candidates,
but it does not resolve all of the instruction's pointer targets. See
[RIDDLE_OF_THE_ANCIENT_TOMB_RAM_MIRROR_ANALYSIS.md](RIDDLE_OF_THE_ANCIENT_TOMB_RAM_MIRROR_ANALYSIS.md)
for the pointer chain. The direct and indexed alias totals alone do not include these indirect reads.

Fist of Thunder also had no observed mirror accesses in an additional 1,000-frame UMC run with no
buttons, and in another UMC run pressing Start at frames 120, 300, and 500 for 10 frames each and
Up and Down together for 120 frames starting at frame 600. The main corpus pass used A instead of
Start. These short unattended runs do not establish game-state coverage or rule out accesses during
other inputs, modes, later gameplay, or before cartridge entry.

## One Million Whys copy helper

With each of the UMC and Bit BIOSes, One Million Whys was run for 1,000 post-entry frames with A
pressed for ten frames starting at frames 120, 300, and 500. Watchpoints covered `$0368-$0467`,
`$1004`, and the bank selector at `$C000`. A temporary diagnostic also recorded the physical
cartridge bank for the copy helper's writes in the watched RAM range.

Each run observed 2,944 non-dummy writes by bank 7 instruction `$A442`: 92 writes to each address
in `$0368-$0377` and `$03A0-$03AF`. No write by PC `$A442` to `$C000`, and no access to `$1004`
from any PC, was observed. No events were dropped. These runs establish that the helper executes
in the emulator under this schedule and that its observed destinations were within those ranges;
they do not rule out other destinations or execution of the bank 26 candidate in other game states.

The trace tool is `tools/gamate-mirror-trace.c`. It takes BIOS, cartridge, and post-entry frame
count arguments; `GAMATEBOOT_PRESS` uses the same active-high `frame:mask:duration` input schedule as
`gamateboot`. The tool was built against the diagnostic core. A separate injected watchpoint check
observed one read at `$0400` and one write at `$0401`; those synthetic checks are not game events.
For selecting other CPU address ranges, see [ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).
