<!-- Copyright (c) 2026 Ry; SPDX-License-Identifier: GPL-2.0-or-later -->
# Standalone input recording and diagnostic replay

The standalone can record the controller state actually supplied to the emulated machine. The
separate `gamate-replay-trace` tool replays that input with the same cartridge, BIOS, and core build,
and can report a selected program counter and recent RAM accesses. Recording and tracing are
frontend and diagnostic facilities; they do not change the emulated save-state format.

Build the standalone and replay tool, then start recording with a cartridge and BIOS:

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DSUPERWHIZKID_STANDALONE=ON
cmake --build build --target superwhizkid-standalone gamate-replay-trace --parallel
./build/superwhizkid-standalone --bios BIOS.bin --game GAME.bin --record-input RECORDING
```

Choose a new recording file in temporary storage; the standalone will not overwrite an existing
file. Play normally and exit the standalone normally to finalize the recording. If the machine is
reset, the cartridge or BIOS changes, or a write fails, the recording is stopped and marked
incomplete. An interrupted or incomplete recording cannot be replayed. `--record-input` requires
`--game`; the game browser is not a recording start point. If the embedded SWK BIOS is used, pass
the corresponding built BIOS file to the replay tool.

For example, inspect entries to F033 and recent accesses to two selected physical RAM locations:

```sh
./build/gamate-replay-trace GAME.bin BIOS.bin RECORDING --pc F033 --changed-axy --watch 0EA --watch 0EC > REPORT
```

Addresses are hexadecimal. `--pc` selects an instruction address; the tool reports each time that
instruction is about to execute, including A, X, Y, P, stack pointer, and pending interrupt state.
`--changed-axy` reports only when A, X, or Y differs from the previous reported entry. Repeat
`--watch` for each physical RAM address to track, or use `--watch-all` for all non-stack RAM.
Watches require `--pc`. At each reported PC the tool prints up to the latest 4,096 watched accesses
since the previous reported entry; `RAM_HISTORY_DROPPED` reports overwritten events. Reads from
RAM-resident code are excluded because they can include instruction bytes. Stack-page addresses
are not available as watches. Reports contain input, register state, RAM addresses and RAM values;
they do not contain fetched cartridge or BIOS bytes. Keep diagnostic output in temporary storage
and do not commit it.

The recording includes ROM size, ROM and BIOS CRC32 fingerprints, CPU-cycle positions, and the
active-low controller byte when it changes. CRC32 detects ordinary mismatches but is not a proof of
identity. Replay rejects mismatched content, malformed or unfinished recordings, and input or end
positions that do not fall on the reproduced instruction boundaries. A successful replay alone does
not prove equality of every machine state. Use the same core build and content as the recording;
changes to emulation behavior can invalidate replay. The standalone may load a ZIP cartridge, but
the replay tool currently requires its matching uncompressed cartridge file. No link-cable input
or state-load events are recorded.
