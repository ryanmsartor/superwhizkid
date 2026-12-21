<!-- Copyright (c) 2026 Ry -->
<!-- SPDX-License-Identifier: GPL-2.0-or-later -->

# WhizLang BCD24 arithmetic measurements

These measurements describe the current WhizLang generator, not a guaranteed cost for every
program. They were collected using synthetic generated code and the project's Gamate CPU
emulator, with assembly optimization enabled. The generator and assembler placed the code at
`$6000`. No cartridge or BIOS data from commercial sources was used.

Each case initializes two `bcd24` variables, performs the specified compound update on the first,
and writes its three result bytes to RAM. The baseline has the same initialization and result
writes but no update. Both variables are kept live in every case. Each reported result was checked
against the expected packed BCD value. The table subtracts the 48-byte, 73-cycle baseline from
the assembled `CODE` segment size and execution time. The segment includes generated code and
any constant lookup data, but excludes the cartridge header, runtime, and font.

Times use the 2.2165 MHz CPU rate and are rounded to microseconds. Actual costs depend on values,
code and data placement, surrounding code, and compiler changes. These instruction-level
measurements do not include interrupt handling or other system activity.

| Operation | Initial value | Operand | Added ROM bytes | Added CPU cycles | Approx. time (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `*=` literal | 999999 | 2 | 88 | 98 | 0.044 |
| `*=` literal | 999999 | 5 | 353 | 340 | 0.153 |
| `*=` literal | 999999 | 10 | 80 | 118 | 0.053 |
| `*=` literal | 999999 | 29 | 106 | 1033 | 0.466 |
| `*=` literal | 999999 | 12345 | 640 | 602 | 0.272 |
| `*=` variable | 999999 | 29 | 462 | 961 | 0.434 |
| `*=` variable | 999999 | 999999 | 462 | 2431 | 1.097 |
| `/=` literal | 999999 | 2 | 293 | 267 | 0.120 |
| `/=` literal | 999999 | 5 | 148 | 171 | 0.077 |
| `/=` literal | 999999 | 10 | 80 | 118 | 0.053 |
| `/=` literal | 999999 | 29 | 958 | 1515 | 0.684 |
| `/=` literal | 999999 | 12345 | 794 | 1462 | 0.660 |
| `/=` literal | 999999 | 31 | 789 | 2546 | 1.149 |
| `/=` literal | 999999 | 99 | 789 | 1229 | 0.554 |
| `/=` variable | 999999 | 29 | 798 | 2639 | 1.191 |
| `/=` variable | 999999 | 999999 | 798 | 968 | 0.437 |
| `/=` variable | 999999 | 0 | 798 | 167 | 0.075 |
| `%=` literal | 999999 | 29 | 747 | 2424 | 1.094 |
| `%=` literal | 999999 | 31 | 747 | 2357 | 1.064 |
| `%=` literal | 999999 | 12345 | 747 | 1350 | 0.609 |
| `%=` variable | 999999 | 29 | 751 | 2573 | 1.161 |
| `%=` variable | 999999 | 0 | 751 | 156 | 0.070 |
| `*=` variable | `1234FF` | 29 | 462 | 998 | 0.450 |
| `/=` variable | `1234FF` | 29 | 798 | 1526 | 0.689 |
| `%=` variable | `1234FF` | 29 | 751 | 1460 | 0.659 |

Literal `+= 1`, `-= 1`, `+= 10`, and `-= 10` compound updates use a direct decimal path for
named variables. Minimal single-update programs used 130 `CODE` bytes before and 67 afterward
for unit updates, and 142 before and 79 afterward for ten updates. These sizes were the same for
six-digit values and four-digit `$FF` suffix values. A separate cycle probe initialized each value
and copied the result bytes to RAM after the update; those shared operations are included in both
totals:

| Update case | Before cycles | After cycles | Saved cycles |
| --- | ---: | ---: | ---: |
| `123456 += 1` | 186 | 97 | 89 |
| `1234FF += 1` | 175 | 87 | 88 |
| `123456 -= 1` | 186 | 97 | 89 |
| `1234FF -= 1` | 175 | 87 | 88 |
| `123490 += 10` | 186 | 97 | 89 |
| `9990FF += 10` | 175 | 87 | 88 |
| `120000 -= 10` | 184 | 95 | 89 |
| `0010FF -= 10` | 175 | 87 | 88 |

The direct literal ±100 path uses 67 `CODE` bytes, down from 142 in the same minimal update
program using the prior ±1/±10-only generator. The cycle probe produced:

| Update case | Before cycles | After cycles | Saved cycles |
| --- | ---: | ---: | ---: |
| `129900 += 100` | 186 | 89 | 97 |
| `9900FF += 100` | 175 | 79 | 96 |
| `120000 -= 100` | 184 | 87 | 97 |
| `0100FF -= 100` | 175 | 79 | 96 |

The direct literal ±1000 path uses 67 `CODE` bytes, down from 142 with the prior ±1/±10/±100
generator. Its cycle results were 186 to 89 for `129000 += 1000`, 175 to 79 for `9000FF +=
1000`, 184 to 87 for `120000 -= 1000`, and 175 to 79 for `1000FF -= 1000`.

Literal ±10,000 and ±100,000 updates use the same direct path. In minimal programs, normal
six-digit updates use 53 `CODE` bytes instead of 140, while suffix updates use 55 instead of
142. The suffix cases are no-ops because both deltas are zero modulo 10,000. Cycle probe results:

| Update case | Before cycles | After cycles | Saved cycles |
| --- | ---: | ---: | ---: |
| `990000 += 10000` | 184 | 79 | 105 |
| `1234FF += 10000` | 175 | 71 | 104 |
| `120000 -= 10000` | 184 | 79 | 105 |
| `1234FF -= 10000` | 175 | 71 | 104 |
| `900000 += 100000` | 184 | 79 | 105 |
| `1234FF += 100000` | 175 | 71 | 104 |
| `120000 -= 100000` | 184 | 79 | 105 |
| `1234FF -= 100000` | 175 | 71 | 104 |

All probes ran at `$6000` in the project CPU emulator with no IRQ activity. Current PaddleMate
has no literal updates by ±10, ±100, ±1,000, ±10,000, or ±100,000, so its generated `CODE` stays
at 8,713 bytes. These paths do not add compiler workspace or change allocator reservations.

The general variable multiplication path takes more cycles when multiplier digits require more
additions. General division and remainder costs vary with their operands and take a short path for
zero divisors. Uncommon literal divisors now use the shared runtime divider. In this harness,
literal division by 31 uses 789 bytes beyond baseline, down from 1,215 bytes in the previous
unrolled implementation, and takes 57 more cycles (about 26 microseconds). Literal division by
12345 saves 426 bytes and takes 17 more cycles (about 8 microseconds). The dedicated fast paths
for common divisors remain in place, including 17, 19, 23, and 29, where the shared routine's
runtime cost is substantially higher. Literal modulo now uses immediate divisor bytes in its
digit loop. Compared with variable modulo, literal 31 takes 144 fewer cycles, and literal 12345
takes 59 fewer cycles; both also use four fewer bytes in this harness. These figures do not
include interrupts or other system activity and are not a whole-cartridge benchmark.
