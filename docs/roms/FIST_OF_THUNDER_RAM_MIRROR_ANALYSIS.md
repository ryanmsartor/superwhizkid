# Fist of Thunder RAM mirror access analysis

This is a focused static analysis of reachable code in Fist of Thunder. It refines the corpus-wide
counts in [ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md) with
recognized index bounds and call-site evidence. “Possible” means the current control-flow and value
analysis cannot rule an address out; it does not mean the game is known to access that address in a
normal play session.

## Summary

| Access form | Reached sites | Mirror aliases still possible | Result |
| --- | ---: | ---: | --- |
| Direct absolute read | 0 | 0 | No reached instruction directly names `$0400-$1FFF`. |
| Direct absolute write | 0 | 0 | No reached instruction directly names `$0400-$1FFF`. |
| Indexed read | 327 | 209 | Several high-frequency object and bitfield loops are proven to stay below `$0400`; other indexed sites remain unresolved. |
| Indexed write | 220 | 193 | Recognized writes stay in canonical RAM, while unresolved sites still cover mirror addresses. |
| Indirect read / write | 44 / 2 | Unresolved | Reachable pointer-based operations do not yet have resolved runtime targets. |

The scan reaches 53,092 abstract states across cartridge banks. These are static over-approximation
counts, not execution frequencies. The indexed alias counts are unions of possible addresses, so a
successful refinement at one instruction can leave the union unchanged when another instruction
still contributes the same aliases.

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
| `$7578` | `STA $0371,X` | X=0..15 | `$0371-$0380` | Canonical RAM only. |
| `$762C` | `LDA $03D1,X` | X=0..15 | `$03D1-$03E0` | Helper is reached from two calls inside the bounded X loop; both call sites preserve X. |
| `$7745-$7778`, `$7796-$77C9`, `$7B6C-$7BA8` | Bitfield shifts and rotates | X=0..7 | `$0311-$03D0` | Canonical RAM only. |
| `$793E` | `STA $03D1,X` | X=0..15 | `$03D1-$03E0` | Canonical RAM only. |
| `$7BD1`, `$7BD4` | `LDA $03A1,X` / `STA $0341,X` | X=0..15 | `$03A1-$03B0` / `$0341-$0350` | Canonical RAM only. |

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
| Read | `$72C9` | `LDA $0351,X` | `$0400-$0450` |
| Read | `$72D0`, `$72DC`, `$72E5`, `$7528` | `LDA $0341,X` | `$0400-$0440` |
| Read | `$74B3` | `LDX $0306,Y` | `$0400-$0405` |
| Read | `$752B` | `CMP $0311,Y` | `$0400-$0410` |
| Read | `$7530` | `CMP $0312,Y` | `$0400-$0411` |
| Read | `$7311` | `LDA $03D1,X` | `$0400-$04D0` |
| Read | `$77E8`, `$77F7` | `LDA` / `ORA $0371,X` | `$0400-$0470` |
| Read | `$77EB`, `$77FD` | `ORA $03A1,X` | `$0400-$04A0` |
| Read | `$77F0` | `AND $0311,X` | `$0400-$0410` |
| Write | `$74AD`, `$74BF` | `STA $0341,X` | `$0400-$0440` |
| Write | `$7539` | `STA $0315,Y` | `$0400-$0414` |
| Write | `$75C0` | `STA $0371,X` | `$0400-$0470` |
| Write | `$769A` | `STA $03B1,X` | `$0400-$04B0` |
| Write | `$76CE` | `STA $03C1,X` | `$0400-$04C0` |
| Write | `$7800` | `STA $0311,X` | `$0400-$0410` |
| Write | `$781D` | `STA $0371,X` | `$0400-$0470` |
| Write | `$7823` | `STA $03A1,X` | `$0400-$04A0` |

The remaining rows are not proof of actual mirror access. Indexes can be set by caller data,
indirect structures, or paths that the current loop recognizer does not establish. The next useful
refinement is to resolve those individual caller/index relationships, especially around `$72C9`,
`$74AD-$7539`, and `$769A-$7823`.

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
