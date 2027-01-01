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
