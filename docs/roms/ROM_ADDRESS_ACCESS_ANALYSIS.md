# Cartridge address access analysis

The address analysis tools accept one or more inclusive CPU address ranges. They default to the
RAM mirror range `$0400-$1FFF` when no range is specified. Numbers are hexadecimal; a range can be
one address or `START-END`. Repeat `--range` to select multiple ranges; overlaps are counted once.
The tools analyze CPU-visible addresses, not the physical RAM location to which an address maps.

For example, to examine canonical RAM and a separate register range in the local disassemblies:

```sh
python3 tools/gamate-rom-mirror-reachability.py analysis-output/gamate-disassembly \
  --range 0200-03ff --range 5000-5007 > /tmp/address-reachability.md
python3 tools/gamate-rom-mirror-access-report.py analysis-output/gamate-disassembly \
  --range 0200-03ff --range 5000-5007 > /tmp/address-linear.md
```

The reachability report follows its modeled cartridge control flow; the linear report scans every
listing instruction and includes code-like data. Both include zero-page and absolute operands,
including 8-bit zero-page wrap and 16-bit absolute indexed wrap. Unresolved indirect operands,
BIOS effects, computed control flow, and incomplete coverage prevent an unreported address from
being a proof that reclaiming it is safe. Selected BIOS pointer starts are reported separately;
their complete service read or write extents are not inferred from the selected range.

The reachability report also looks for a specific nested pointer-table pattern: a selector chooses
a bank and a ROM pointer, and another table supplies a pointer used by an indirect read. It explores
selector bytes and offsets with the corresponding bank choice and reports matching selected
addresses as structural candidates. It permits any final Y offset and does not prove that the
selector, table entry, intervening calls, or complete path can occur. Other patterns and unknown
pointer targets remain unresolved; this pass does not establish a complete set of indirect targets.

The reachability walk tracks selected scratch values up to 240,000 visited abstract states per
game. If it exceeds that budget, it retries the game with those values widened to unknown; the
report notes how many games required that fallback. This preserves broader candidates rather than
assuming the interrupted pass was complete.

To investigate why a particular physical bank and CPU address are reached, place one listing in
a separate directory and pass `--explain-site BANK:PC`. The bank is decimal and the PC is
hexadecimal; for example, `--explain-site 26:A444`. The report adds one path through the walk,
including bank mappings, tracked registers, `$00-$01` pointer bytes and incoming edge types. This is an abstract path, not
an execution trace: branches, call returns, interrupts and computed control flow are not completely
modeled. One path does not establish that there are no other paths to the same site. The option
bypasses the normal result cache. An example investigation is documented in
[ONE_MILLION_WHYS_RAM_MIRROR_ANALYSIS.md](ONE_MILLION_WHYS_RAM_MIRROR_ANALYSIS.md).

The explanation also replays tracked register constants and selected condition flags along that
one path. It reports a contradiction when a known conditional branch cannot take the displayed
edge. Unknown values and unmodeled effects are widened, and call returns discard tracked values.
The check assumes uninterrupted execution; it does not prove a path with no contradiction can
execute, and rejecting one witness does not rule out another path to the site.

`--check-store-loop POINTER:COUNT:TARGET[:Y]` checks a separately established indirect-store loop.
The pointer, target and optional initial Y are hexadecimal; the iteration count is decimal. For
the supplied Y, or all initial Y values when omitted, and every possible stored byte, it explores
`STA ($00),Y` followed by `INY`, including writes that
change `$00-$01` through any RAM mirror. It reports whether the target can be reached under those
assumptions, or unknown if its state budget is exceeded. It assumes no other pointer writer or
interrupt and does not infer loop entry, iteration count, or exclusive control flow. Repeat the
option to check multiple possible entry pointers. The conditional result does not change the
normal reachability report or prove the assumptions for a particular cartridge.

Separately, the corpus walk recognizes a strict counted-copy loop shape and checks its reached
entry pointers and all incoming edges. If the finite-state check excludes each mapper register,
the walk repeats without the loop's mapper forks and lists the conditional exclusions in the
report. Unknown entry pointers, other reached loop entries, or a state-budget limit retain the
forks. This refinement assumes uninterrupted execution and inherits the walk's limitations for
indirect jumps, BIOS effects, and other unmodeled control flow; it does not eliminate the loop's
potential indirect data accesses. For each recognized loop, the same finite-state exploration
enumerates possible store addresses across every initial Y and possible written byte, including
pointer changes through mirrors. The report identifies selected addresses in those sets as
conditional indirect-write candidates; it does not claim they occurred in a game.

The walk tracks exact values of the `$00-$01` pointer where possible. For indirect writes using
that pointer, it limits possible mapper writes to the computed addresses; an unknown Y includes
all 256 offsets, and unknown pointers retain the conservative mapper fork. Writes to any RAM mirror
of either pointer byte invalidate or update its tracked value. An indirect write that may reach
such a mirror also invalidates the affected byte before subsequent instructions.

## BIOS input data in listings

To make modeled BIOS input uses visible in copies of the disassemblies, run:

```sh
python3 tools/gamate-rom-mirror-reachability.py analysis-output/gamate-disassembly \
  --bios-annotations analysis-output/gamate-bios-annotated > /tmp/address-reachability.md
```

The output directory must differ from the input directory. Each copy preserves the original
instruction and data lines and adds `BIOS INPUT` comments at the corresponding physical ROM offsets.
For `$F012` calls with an exactly tracked `$00-$01` pointer into cartridge ROM, the pass marks
the width byte and the selector bytes implied by that width. Selector indexing is eight bits, while
adding the index to the descriptor pointer can cross a CPU page or cartridge mapping window. Width
zero reads 256 selectors and rereads the width byte as the last selector. For `$F015`, it marks
only the initial first-plane source byte when that pointer is known; it does not infer the bitmap's
extent or the second-plane source. These are conditional data uses under the modeled call state and
service contracts; they are not proof that the calls execute.

An input byte may also be code or another kind of data. The comments do not replace it with `.byte`,
remove instructions, exclude control-flow targets, or classify the glyph lookup envelope. They mark
overlap with reached instruction bytes; a span with no reached overlap may still contain code the
walk missed. Calls with unknown pointers and other BIOS input formats are not annotated by this
pass. Interrupts, bank changes, and incomplete reachability remain limitations. The service
contracts come from black-box observations in the BIOS development log: [`$F012`](../bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#fixed-height-tile-run-contract-f012)
and [`$F015`](../bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#two-plane-bitmap-copy-contract-f015).

For a runtime observation, build `gamate-mirror-trace` and pass the BIOS and cartridge from the
local user-supplied collection. Use the same range syntax, with a separate `--range` for each:

```sh
cmake --build build --target gamate-mirror-trace
build/gamate-mirror-trace BIOS_FILE CARTRIDGE_FILE 1000 --range 0200-03ff --range 5000-5007
```

The runtime tool reports CPU bus accesses after cartridge entry, including BIOS accesses and dummy
cycles. If selected addresses contain executable code, instruction fetches are included as reads.
Input scheduling and a prior corpus run are described in
[ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md](ROM_RAM_MIRROR_RUNTIME_OBSERVATIONS.md). An unobserved
address is not proven safe outside the exercised inputs, frames, BIOS, and emulator model.

Pass completed trace files back to the reachability analyzer to include observed reads and writes
alongside static candidates. Repeat `--trace` to include multiple runs:

```sh
build/gamate-mirror-trace BIOS_FILE CARTRIDGE_FILE 1000 --range 0200-03ff > /tmp/address-trace.txt
python3 tools/gamate-rom-mirror-reachability.py analysis-output/gamate-disassembly \
  --range 0200-03ff --trace /tmp/address-trace.txt > /tmp/address-with-observations.md
```

The report matches each trace's cartridge basename to the listing title; it does not verify a
content fingerprint. Use matching cartridge images and listings. Trace events may show accesses
outside the static direct/indexed union, because that union excludes unresolved indirect accesses.
Incomplete files are rejected and traces that report dropped events are labeled as incomplete.
