# One Million Whys RAM mirror candidate

The reachability report identifies one direct read site and one direct write site at `$1004`.
Both describe the same decoded instruction, `ASL $1004`, at CPU `$A444` in physical cartridge
bank 26 (ROM offset `$068444`). This is an abstract reachability candidate, not an observed access.
The surrounding bank contains question text, and the linear disassembly does not begin an
instruction at this offset. Neither observation rules out an overlapping execution path.

An abstract path to the candidate enters the upper window in bank 7, sets `$00-$01` to `$0368`,
and reaches `STA ($00),Y` at `$A442`. Even with unknown Y, that first store targets only
`$0368-$0467`, so it cannot write the upper-bank selector at `$C000`. The analysis previously
forked the mapper at this instruction anyway. It now rules out that first fork using the tracked
pointer and the possible Y values.

The path still reaches the candidate on a later loop iteration. The first store's range includes
`$0400` and `$0401`, which mirror `$0000` and `$0001`; therefore the store may alter the pointer
used by a subsequent iteration. With that pointer unknown, the analyzer must allow a mapper write
and a switch to bank 26. The walked path does not establish that the necessary Y, pointer value,
written byte and branch outcomes can occur together. In particular, the loop count and buffer
index depend on cartridge state. Proving their joint bounds, or observing the specific access in a
representative execution, would be needed to resolve this path. There may be other paths too.

The displayed witness itself enters the helper immediately after the caller sets `$03DE` to zero.
With no intervening interrupt or unmodeled effect changing that byte, the helper loads Y as zero
and copies eight bytes before returning; its destination does not reach either pointer mirror on
that invocation. The current walker forgets the RAM value and does not enforce the loop count, so
its displayed route is not evidence of an actual bank switch. Later invocations use an updated
`$03DE`, and ruling those out requires analysis beyond this one witness.

The current reachability report and its limitations are in
[ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md); instructions
for reproducing an abstract path are in [ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).
