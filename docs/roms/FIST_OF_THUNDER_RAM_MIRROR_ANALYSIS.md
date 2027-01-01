# Fist of Thunder RAM mirror access analysis

This is a focused static analysis of reachable code in Fist of Thunder. It refines the corpus-wide
counts in [ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md) with
recognized index bounds and call-site evidence. “Possible” means the current control-flow and value
analysis cannot rule an address out; it does not mean the game is known to access that address in a
normal play session.

For observed bus activity from bounded emulator runs, see
[ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md](ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md).

## Summary

| Access form | Reached sites | Mirror aliases still possible | Result |
| --- | ---: | ---: | --- |
| Direct absolute read | 0 | 0 | No reached instruction directly names `$0400-$1FFF`. |
| Direct absolute write | 0 | 0 | No reached instruction directly names `$0400-$1FFF`. |
| Indexed read | 329 | 35 generally; 9 conditional | The general scan retains 35 aliases. A manual caller review gives nine if intervening pointer writes preserve `$0306`. |
| Indexed write | 223 | 0 | All reached indexed writes are bounded below `$0400` or otherwise outside the mirror range. |
| Indirect read / write | 44 / 2 | Partly resolved | Twelve read sites have finite target sets that exclude mirrored RAM; 32 reads and both writes retain unknown targets. |

The scan reaches 65,951 abstract states across cartridge banks. These are static over-approximation
counts, not execution frequencies. The indexed alias counts are unions of possible addresses, so a
successful refinement at one instruction can leave the union unchanged when another instruction
still contributes the same aliases. Indexed site totals include zero-page indexed operands; these
wrap within zero page and cannot reach the mirror range.

The mapper walk now applies a physical-bank preference only to the explicit branch or call target;
fall-through follows the active mapper state. This removes an earlier false direct read at `$067C`
from a bank-0 decode at `$A106`. The broader corrected bank walk also reaches more indexed sites,
so earlier site totals should not be compared as if they used the same control-flow coverage.

## Bounds established from loop and helper structure

The analyzer recognizes counted loops, tracks X/Y values through small functions, and follows
save/restore behavior through stack operations. A caller’s loop bound is propagated into a helper
only when the helper preserves that index register and every reachable call site is covered by a
recognized bounded context.

| Code site | Indexed operation | Proven index range | Effective address range | Interpretation |
| --- | --- | ---: | ---: | --- |
| `$7284` | `LDA $03A1,X` | X=0..47 | `$03A1-$03D0` | Canonical RAM only. |
| `$7287` | `STA $0341,X` | X=0..47 | `$0341-$0370` | Canonical RAM only. |
| `$7295` | `LDA $0361,X` | X=0..15 | `$0361-$0370` | Canonical RAM only; X survives the loop’s calls. |
| `$729C` | `LDA $0341,X` | X=0..15 | `$0341-$0350` | Canonical RAM only. |
| `$7355`, `$735A` | `LDA` / `DEC $03D1,X` | X=0..15 | `$03D1-$03E0` | Canonical RAM only. |
| `$74AD`, `$74BF` | `STA $0341,X` | X=0..2 / 1..3 | `$0341-$0343` / `$0342-$0344` | A straight counted loop saves its temporary X value in `$1B`. |
| `$74B3` | `LDX $0306,Y` | Y=0..1 | `$0306-$0307` | Y advances alongside the finite X counter. |
| `$74F3`, `$74FA`, `$74FD`, `$7504` | Geometry reads and writes with Y | Y=0..1 | `$0311-$0312`, `$0341-$0342` | Canonical RAM only. |
| `$7528` | `LDA $0341,X` | X=0..3 | `$0341-$0344` | Internal parity branch and Y counter are followed to the loop exit. |
| `$752B`, `$7530`, `$7539` | `CMP` / `STA` with Y index | Y=0,2 | `$0311-$0313`, `$0312-$0314`, `$0315/$0317` | Both Y values stay in canonical RAM. |
| `$7578` | `STA $0371,X` | X=0..15 | `$0371-$0380` | Canonical RAM only. |
| `$75C0` | `STA $0371,X` | X=0..15 | `$0371-$0380` | `$1C` is stored at the loop head, preserved by callees, then reloaded before `INX`/`CPX #$10`. |
| `$762C` | `LDA $03D1,X` | X=0..15 | `$03D1-$03E0` | Helper is reached from two calls inside the bounded X loop; both call sites preserve X. |
| `$7745-$7778`, `$7796-$77C9`, `$7B6C-$7BA8` | Bitfield shifts and rotates | X=0..7 | `$0311-$03D0` | Canonical RAM only. |
| `$793E` | `STA $03D1,X` | X=0..15 | `$03D1-$03E0` | Canonical RAM only. |
| `$7BD1`, `$7BD4` | `LDA $03A1,X` / `STA $0341,X` | X=0..15 | `$03A1-$03B0` / `$0341-$0350` | Canonical RAM only. |
| `$769A`, `$76CE` | `STA $03B1,X` / `STA $03C1,X` | X=0..15 | `$03B1-$03C0` / `$03C1-$03D0` | The loop counter is stored in `$1C`; its callees preserve it. |
| `$781D`, `$7823` | `STA $0371,X` / `STA $03A1,X` | X=0..47 | `$0371-$03A0` / `$03A1-$03D0` | The forward jump inside the counted loop does not change X. |
| `$77F0`, `$7800` | `AND $0311,X` / `STA $0311,X` | X=0..215 | `$0311-$03E6` | The selected table byte is at most `$D7`; both operations remain canonical. |

At `$77E5`, Y indexes the byte table at `$77D7`. The corpus walk finds a global `$0306` range of
0..20: high-nibble writers produce 0..15, another reachable path stores 5, and the alternate entry
at `$7A93` stores `$14` at `$7A95`. Call-site review narrows the value at this lookup. Its direct
callers at `$730A` and `$7C03` follow `$7708`, which stores the high nibble of `$0024,Y` into
`$0306`. The other reached entry is the `$6F19` jump stub; its caller at `$D9E3` also runs `$7708`
before entering the stub. The intervening helpers have no identified direct writes to `$0306`, but
their indirect writes have not all been resolved. If those writes preserve `$0306`, and the walked
incoming paths are complete, Y is 0..15 at `$77E2`. The `$14` writer at `$7A95` is not on the
identified incoming paths. The nine-address result below is conditional on these assumptions.

The 16 bytes at `$77D7-$77E6` are `07 0F 17 1F 27 2F 48 8A 48 98 48 AC 06 03 BE D7`. They include
the code bytes beginning at `$77DD`; those bytes are retained as table values. For starts below
`$80`, the `DEX`/`BPL` loop reads down through X=0. Starts above `$80` execute once because the
decremented X still has its sign bit set. The possible loop indexes are therefore 0..72 plus
`$8A`, `$98`, `$AC`, `$BE`, and `$D7`, rather than every value from 0 to `$D7`.

Additional small loops and constant index values resolve to addresses outside the mirror range. The
analyzer does not treat a BIOS-readable span as an exclusive data block. For example, Fist of
Thunder has reachable code immediately after some `$F012` descriptors; descriptor format and
control-flow evidence are evaluated separately.

## Remaining indexed candidates

These reached instructions still have an unknown or insufficiently bounded index. The right-hand
range is the set of mirror aliases the current interval analysis leaves possible for that site.
Many candidate ranges overlap, which is why the site count is larger than the alias union.

| Access | PC | Instruction | Possible mirror aliases |
| --- | ---: | --- | ---: |
| Read | `$77E8`, `$77F7` | `LDA` / `ORA $0371,X` | `$0409`, `$041D`, `$042F`, `$0448` |
| Read | `$77EB`, `$77FD` | `ORA $03A1,X` | `$042B`, `$0439`, `$044D`, `$045F`, `$0478` |

The four remaining rows are possible aliases under the conditional caller bound, not proof of actual reads. The
table index is data-dependent and reaches code bytes as well as the six leading table bytes; the
analysis retains those values because a reachable path can produce them. The corpus-wide analyzer
uses the global `$0306` range and reports 35 candidate aliases for Fist of Thunder; this focused
result applies the incoming-call bound and exact decrement-loop footprint to reduce that set to 9.

## BIOS pointer and code/data evidence

Resolved `$F012` pointer arguments include canonical RAM pointer `$00A1`, and ROM descriptors at
`$7EC2` and `$7EF1`. Their descriptor widths are 5 and 4 respectively; reachable code follows at
`$7EC8` and `$7EF6`. Other `$F012` pointers lead into banked ROM, including sites in banks 1 and 2.
These are pointer starts and format observations only. They do not establish that all bytes in any
BIOS service’s addressable envelope are graphics data, and no such envelope is excluded from code
discovery.

The unresolved indirect operations and pointers remain a separate source of uncertainty. Neither
the direct-reference result nor the loop bounds establish that the mirror region is globally safe
to reclaim. A runtime trace would be needed to establish which remaining reachable paths and
indirect targets occur in ordinary play.
