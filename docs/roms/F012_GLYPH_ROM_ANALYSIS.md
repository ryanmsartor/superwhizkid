# F012 glyph data in cartridge ROMs

This document records the static location and contents of cartridge bytes read as glyphs by BIOS
service `$F012`, plus the per-selector image renderer that makes those bytes easy to inspect.
It describes ROM data and its CPU-address mapping; the measured BIOS call contract remains in
[`the BIOS development log`](../bios/OPEN_SOURCE_BIOS_DEVELPOMENT_LOG.md#fixed-height-tile-run-contract-f012).

## F012 address range

The measured `$F012` selector mapping reads eight consecutive bytes per selected glyph. Across all
256 selector values, the union of reachable glyph bytes is CPU address `$6029-$6250`, inclusive
(552 bytes). This lies just beyond the normal `$6020` cartridge entry. The selector-to-glyph
mapping has three lookup regions, and some selectors intentionally alias the same glyph:

| Selector values | Source base | Glyph indices |
| --- | ---: | --- |
| `$00-$40` | `$6021` | `$01-$20`, in the BIOS-defined selector order |
| `$41-$60` | `$6079` | `$01-$20` |
| `$61-$FF` | `$6149` | `$01-$20`, repeated every 32 selectors |

For each selector, the first byte address is `base + 8 * glyph_index`; the following seven bytes
are the remaining rows. The detailed per-selector formula and exceptional `$21-$40` ordering are
in the linked BIOS contract. `$F012` copies each row byte unchanged, with bit 7 at the left edge.

## ROM mapping and corpus comparison

The static scan covered the 62 cartridge images listed in [`ROM_CORPUS.md`](ROM_CORPUS.md). For
plain cartridges and ordinary banked cartridges, the F012 range is in the CPU `$6000` window's
initial ROM mapping, so the corresponding file offsets are `$0029-$0250`. The 16 KiB Cube Up
image uses those offsets directly; the core's mirroring of its upper CPU window does not affect
this range. For the 62-image hash comparison below, the 4-in-1 image was sampled at its reset
mapping, lower bank 0.

The `$F012` address location is therefore consistent across the ordinary mappings, but the bytes
are not a shared system font. SHA-256 comparison of each image's 552-byte range found 58 distinct
byte spans across the 62 images. The exact duplicate groups were:

| Image count | Images | SHA-256 of 552-byte span |
| ---: | --- | --- |
| 2 | Bomb Blaster; Bomb Blaster (alternate dump) | `b8e658e84abc705b950a56be8e7441e953536c3f8fb861a3302454c5f45458d9` |
| 2 | Cube Up; the 4-in-1 image's initial lower bank | `b9df836cfc7de31f33f6c86fbe5ea5e9594b47ceb49091006588f15742f95966` |
| 3 | Further Adventures of Hannibal The Cat; Hot Hero; Insect War | `7265d9d63fc4a3007203f74333643500f05d851ae0346d3a90e6b6632cde4f85` |

The remaining images had unique spans in this comparison. Hashes were used for equality testing;
commercial ROM bytes were not copied into this repository or retained in the report.

### 4-in-1 bank selection

The known 4-in-1 mapper makes CPU `$6000-$9FFF` read from its selected lower 16 KiB bank. Thus the
same F012 CPU addresses can resolve to different physical bytes depending on the caller's current
`firstBank` value. The tool renders every possible lower bank in that image (bank indices 0-7),
because static extraction does not establish which values each component game selects at runtime.
Only bank 0 matched the standalone Cube Up span in the comparison above; the other bank spans
differ.

## Per-selector atlas renderer

Run the renderer with a cartridge directory and an output directory:

```sh
python3 tools/gamate_rom_render_f012.py /path/to/gamate/cartridges analysis-output/f012-glyphs
```

It creates one 256-selector PNG atlas per ordinary cartridge. For the recognized 4-in-1 image, it
creates eight atlases, one for each possible lower bank. Each cell is labeled with the selector and
the CPU glyph address used by `$F012`.

Each atlas depicts selectors as separate one-tile `$F012` calls placed in a 16-by-16 grid. A set
glyph bit is shown as LCD shade 2, matching a one-tile call's initial plane-1 destination with the
other plane cleared; an unset bit is shade 0. This is an inspection layout, not a claim that one
long 256-selector F012 call would leave all 256 glyphs visible: the service wraps its 32-byte
column address and overwrites earlier locations. The outputs also do not show control-mode effects,
intervening LCD state, or game-specific runtime bank changes.

The renderer applies the measured selector lookup, 8-byte glyph rows, MSB-left bit order, and the
core's ordinary versus 4-in-1 lower-window mapping. It only reads ROM files and writes PNG output;
Pillow is required. It identifies the 4-in-1 using the same four component headers and checksums as
the core.

## Basis and limits

- The F012 selector mapping and byte-copy behavior are measured emulator observations documented in
  the linked F012 contract. Authentic firmware was run as a black box; no firmware implementation
  was copied.
- Cartridge images are the local user-supplied collection catalogued in `ROM_CORPUS.md`. The
  comparison is static and establishes bytes at the measured lookup addresses, not which selectors
  every title uses or whether every title calls `$F012`.
- The bank mapping is documented in [`MEMORY_MAP.md`](../MEMORY_MAP.md). The four-in-one bank
  atlases enumerate addressable physical slices; they do not establish each game's runtime bank
  selection.
