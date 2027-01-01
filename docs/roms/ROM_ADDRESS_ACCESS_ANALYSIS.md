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
