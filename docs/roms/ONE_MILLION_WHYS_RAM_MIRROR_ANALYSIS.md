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
index depend on cartridge state. The normal walk does not preserve the relationships needed to
resolve this path. There may be other paths too.

The reached control-flow graph provides a stronger conditional result for that particular mapper
edge. Its only reached entries to the copy loop set X to zero and have `$00-$01` equal to either
`$0368` or `$03A0`. The loop makes eight `STA ($00),Y` stores, increments Y once after each, and
does not otherwise write the pointer. A finite-state check of all 256 starting Y values and all
possible stored bytes excludes `$C000` for both entry pointers, including pointer overwrites through
RAM mirrors. The check is independent of the actual buffer contents. It assumes the loop starts
with those pointer values, executes without an interrupt or another writer changing the pointer,
and completes the modeled eight iterations. It does not resolve an indirect jump or another entry
that the reachability walk missed. The normal corpus walker does not yet propagate this conditional
loop result into its bank forks, so the `$1004` row remains a candidate.

For example, after putting the single game listing in a separate directory, the checks can be
reproduced with `--explain-site 26:A444 --check-store-loop 0368:8:C000 --check-store-loop
03A0:8:C000`. The loop checks require independently established entry and instruction assumptions;
they are not an automatic proof that a specific cartridge follows them.

The displayed witness itself enters the helper immediately after the caller sets `$03DE` to zero.
With no intervening interrupt or unmodeled effect changing that byte, the helper loads Y as zero
and copies eight bytes before returning; its destination does not reach either pointer mirror on
that invocation. The current walker forgets the RAM value and does not enforce the loop count, so
its displayed route is not evidence of an actual bank switch. Later invocations use an updated
`$03DE`, and ruling those out requires analysis beyond this one witness.

The witness replay now finds an earlier contradiction: at bank 7 `$A272`, the path exits a loop
after `LDX #$00`, one `INX`, and `CPX #$08`, even though `BNE` must branch back. This replay
assumes uninterrupted execution and rejects only the displayed witness. A separate emulator run
exercised the bank 7 copy helper without observing the candidate; its input schedule, address
coverage, and limitations are recorded in
[ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md](ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md#one-million-whys-copy-helper).

The current reachability report and its limitations are in
[ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md); instructions
for reproducing an abstract path are in [ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).
