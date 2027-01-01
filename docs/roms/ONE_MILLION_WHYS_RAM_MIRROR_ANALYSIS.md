# One Million Whys RAM mirror candidate

The former direct read and write candidate at `$1004` was the same decoded `ASL $1004`, at
CPU `$A444` in physical cartridge bank 26. The reachability walk reached it through a supposed
bank switch at bank 7 `$A442`, an indirect store in a copy loop. The bytes around the candidate
also contain question text, but that alone does not rule out overlapping code.

The analyzer now recognizes the counted copy loop, verifies all its reached entry states and
incoming control-flow edges, and checks its possible writes before repeating the walk. Its reached
entries set X to zero and `$00-$01` to `$0368` or `$03A0`; the loop makes eight stores and
increments Y after each. For both pointers, the finite-state check excludes a write to the bank
selector `$C000` for every starting Y and every sequence of stored bytes, even when stores change
the pointer through RAM mirrors. The bank-26 instruction is no longer reached in the refined walk.
This result assumes uninterrupted execution and the modeled entries. Unresolved indirect jumps,
interrupts, BIOS effects, and other paths the walk misses prevent a global safety conclusion.

## Remaining indirect access risk

Removing that decoded instruction does **not** establish that `$1004` is safe. The refined walk
has no direct or indexed candidate for `$1004`, but it retains 98 unresolved indirect-read sites,
five other unresolved indirect-write sites, and one indirect jump. The bank 7 copy now has a
finite set of possible write targets under its modeled loop assumptions; that set includes
`$1004`. Its finite-state model admits this conditional sequence, without assuming the actual
cartridge supplies the required values:

1. Enter the eight-store loop with pointer `$03A0` and Y=`$60`. A first store of `$A0` goes to
   `$0400`, a mirror of `$00`, leaving the pointer low byte at `$A0`.
2. A second store of `$0F` goes to `$0401`, a mirror of `$01`, changing the pointer to `$0FA0`.
3. After two more stores, the fifth store uses Y=`$64` and targets `$1004`.

The caller normally starts its buffer index at zero and advances it by eight per outer iteration;
reaching `$60` requires a thirteenth iteration. With an uninterrupted outer counter initially taken
from the descriptor's high nibble, that requires a value of 13–15 or zero, since zero wraps and
causes 256 iterations. The reached caller
initializes the descriptor selector to zero, whose initial descriptor has a high nibble of two.
Other calls and iterations must still be accounted for before that observation can prove the
longer run impossible. The required copied bytes and complete path have not been established.

Use `--check-store-loop 03A0:8:1004:60` to reproduce the conditional possibility. The option checks
the supplied loop state rather than proving it is reachable. It supports an optional initial Y;
without one it checks all 256 values. Instructions and assumptions are described in
[ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).

The 1,000-frame runs documented in
[ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md](ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md#one-million-whys-copy-helper)
exercised the copy helper but did not observe `$1004`. They do not rule out other game states.
