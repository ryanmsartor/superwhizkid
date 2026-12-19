<!-- Copyright (c) 2026 Ry; SPDX-License-Identifier: GPL-2.0-or-later -->
# Brick Blaster score-related execution trace

A local interactive session of Brick Blaster used the UMC BIOS and a temporary instrumented
standalone. The player reported that the displayed score increased by one with each brick hit. The
trace recorded controller changes, cartridge RAM accesses, and changes in the register inputs to
BIOS service `$F033`. It did not retain cartridge or BIOS bytes. The output descriptor and formatter
behavior are documented in the [BIOS runtime API](../bios/BIOS_RUNTIME_API_ANALYSIS.md).

During this session, the changed `$F033` inputs progressed from A/X/Y=`$00/$00/$00` through
`$00/$24/$00`. In particular, X changed from `$09` to `$10`. Immediately before the latter call,
the cartridge read `$09` from physical RAM `$0EA`, read `$01` from `$0EC`, and wrote `$10` to
`$0EA`. It subsequently loaded the three `$F033` inputs from `$0E9`, `$0EA`, and `$0EB`.

A separate headless replay used the recorded controller changes and matched the cycle and register
values for all 25 recorded input changes at `$F033`. In the replay, the cartridge executed `SED`
before the update, and the addition at the update had the decimal flag set in all 26 observed
executions. At the `$09` + `$01` rollover, carry-in was clear and the accumulator became `$10`.
The cartridge subsequently executed `CLD`; 26 matching decimal-clear instructions were observed.
This establishes execution of 6502 decimal-mode arithmetic in this game and session, as emulated by
this core. It is not a physical-hardware measurement.

The player's description and the counter progression are consistent with a score-related value,
but this trace did not independently decode the rendered score or prove the meaning of every field.
The final `$00` input byte supplies two further zero nibbles to `$F033`; do not assume the numeric
value represented by all six formatter inputs is identical to the player's reported count. This
single session does not establish how other games maintain their counters or use decimal mode.
