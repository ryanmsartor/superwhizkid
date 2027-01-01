# Riddle of the Ancient Tomb RAM mirror analysis

The [runtime observations](ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md) record non-dummy reads of
`$0C01-$0C1C` at cartridge PC `$6CBF` in a bounded emulator run. This document explains the
cartridge pointer chain and the corresponding static analysis; it does not establish complete
coverage of the game.

## Pointer construction

The following PCs refer to cartridge bank 0 in its lower window:

1. The caller at `$6C8F` invokes the initializer at `$6DFB`. The initializer reads a selector
   from `$02D7`, uses a bank table to select the upper cartridge bank, then uses a pointer table
   indexed by twice the selector. It dereferences the resulting ROM address into `$00-$01`.
2. The caller reads an entry from that pointer table at `$6CA8/$6CAC` and replaces `$00-$01` with
   the entry. Its table offset is derived from `$02D5`.
3. The indirect read at `$6CBF` uses that pointer. The loop calls `$6E26` to advance Y, increments
   the pointer high byte on Y wrap, and returns to the read through `$6CB5`.

The existing reachability walk loses the values when the pointer is loaded from a banked ROM table
and again at the initializer's return. Consequently `$6CBF` remains an unresolved indirect site;
direct and absolute-indexed operand counts cannot exclude its mirror reads.

## Static and runtime witness

The generalized structural pass recognizes this banked nested pointer-table shape. For the UMC
run described in the runtime observations, a temporary diagnostic at the first `$0C01` read found
selector `$55`, selected bank 10, and row 20. Independently evaluating that selector through the
recognized tables gives an initial ROM pointer at `$A05A`, a second table at `$DC1A`, and a row
offset of `$028`; the resulting CPU pointer is `$0C01`. The read at `$6CBF` used Y=0 at that point.
The following observed reads covered through `$0C1C`. The temporary diagnostic retained no ROM or
BIOS bytes.

The structural pass enumerates selectors and table offsets conservatively and permits all final Y
values. It reports possible addresses, not proof that every combination executes. Calls and writes
between the recognized pieces are not fully modeled, so the pass does not mark the indirect site
as completely resolved or prove that any other address is safe. For the full mirror range this
deliberately broad enumeration includes `$0400-$1FFF`; selecting `$0C01-$0C1C` isolates the observed
addresses and a static table witness in the generated report.
