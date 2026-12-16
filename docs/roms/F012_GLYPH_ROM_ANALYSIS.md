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
python3 tools/gamate_rom_render_f012.py /path/to/gamate/cartridges \
    analysis-output/f012-glyphs --unique

# Compare every ROM mapping against the same CPU-address axis.
python3 tools/gamate_rom_render_f012.py /path/to/gamate/cartridges \
    analysis-output/f012-glyphs --matrix
```

It creates one unique-glyph PNG atlas per ordinary cartridge. For the recognized 4-in-1 image, it
creates eight atlases, one for each possible lower bank. With `--unique`, glyphs are deduplicated
by their eight output bytes, so selectors reading the same address and selectors reading distinct
but byte-identical glyph data collapse into one cell. Each cell lists every selector value that
produces that glyph and every CPU glyph start address supplying those bytes. Address runs use
`/08` to mean successive glyph starts eight bytes apart. Without `--unique`, all 256 selector
values are shown separately with their CPU glyph addresses.

With `--matrix`, the tool writes one `f012-rom-address-matrix.png` instead of the per-cartridge
atlases. Its X axis contains glyph start addresses `$6029`, `$6031`, …, `$6249`, stepping by `$08`;
its Y axis contains one row per cartridge mapping, with labels right-aligned against the grid. Each
Y-axis title omits parenthetical filename metadata and mapper/bank suffixes. The alternate Bomb
Blaster dump is omitted because it is byte-for-byte identical to the standard dump across the examined
range: 69 glyphs and 552 bytes, with zero differences. Each X column also labels the lowest selector that addresses
that glyph; `$6029` uses `$20` to keep that
label sequence contiguous with the following columns. A `U#` label above each column gives the count
of distinct kept eight-byte glyph patterns across the included rows. Cells outside a game's kept
range are solid black; their ROM bytes are not rendered or counted as glyphs. The rows are arranged
roughly by glyph similarity, using their glyph bytes at `$6031` as a grouping guide. The final
glyph starts at `$6249` and its eight bytes end at `$6250`. The matrix omits QuizFighter and The
Golden Pyramid because neither showed a recognizable font in the examined range. It also omits the
4-in-1: its lower banks 0, 2, 4, and 6 match Cube Up, Mini Golf, Brick Blaster, and Vindicators,
respectively, byte for byte at every examined glyph start from `$6029` through `$6249` (552 bytes
per mapping). Its odd lower banks 1, 3, 5, and 7 showed no recognizable font in this range. These
omissions apply only to the comparative matrix; the per-cartridge atlas mode still includes all
cartridge images and all eight 4-in-1 banks. Every matrix entry occupies a fixed
square cell outlined in black, keeping adjacent glyphs separate. The matrix keeps all address
columns, even when a ROM has duplicate glyph contents, so it can be used to spot byte-identical
glyphs across addresses and cartridges. `--matrix-scale` controls the glyph pixel scale while
preserving the square grid cells. Each glyph bitmap is shifted up and left by one logical glyph
pixel from the cell's centered position; the address labels, ROM labels, and black grid remain
anchored. The cell padding leaves the complete glyph and border visible.

The following table defines the glyph-start address ranges retained for the current matrix. Both
endpoints are inclusive, and each address identifies an eight-byte chunk. For every game listed with
the full range, all matrix columns are retained.

| Game | Glyph-start range to keep |
| --- | --- |
| Bao Qing Tian | `$6029–$6249` |
| Baseball | `$6029–$6219` |
| Basketball | `$6029–$6249` |
| Bomb Blaster | `$6029–$6159` |
| Boom | `$6029–$6149` |
| Box Forum | `$6029–$6249` |
| Brick Blaster | `$6029–$6159` |
| Cosmic Fighter | `$6029–$6159` |
| Cube Up | `$6029–$61B1` |
| Devil Castle | `$6029–$61C9` |
| Dino Ball | `$6029–$6149` |
| Dino Bibo | `$6029–$6249` |
| Dinosaur Park | `$6029–$6249` |
| Enchanted Bricks | `$6029–$6151` |
| Famous 7 | `$6029–$61C9` |
| Fantasy Travel | `$6029–$61B1` |
| Fist of Thunder | `$6029–$6249` |
| Flipuzzle | `$6029–$6249` |
| Flying Goblin | `$6029–$61D1` |
| Fortress of Fierceness | `$6029–$6249` |
| Fortune 'n Luck | `$6029–$6249` |
| Further Adventures of Hannibal The Cat | `$6029–$6249` |
| Galaxy Invaders | `$6029–$6169` |
| GP Race | `$6029–$6249` |
| Hot Hero | `$6029–$6249` |
| Incantational Couple | `$6029–$6249` |
| Insect War | `$6029–$6249` |
| Jewelriss | `$6029–$6249` |
| Kiki Inland | `$6029–$6249` |
| Kill Shot | `$6029–$6249` |
| Kung-Fu Fighter | `$6029–$6161` |
| Legend of Dragon Knight | `$6029–$6149` |
| Magic Jigsaw | `$6029–$6249` |
| Marauder | `$6029–$6159` |
| Mars Voyage | `$6029–$61C9` |
| Mighty Boxer | `$6029–$6249` |
| Mighty Tank | `$6029–$6149` |
| Mini Golf | `$6029–$6159` |
| Money Maze | `$6029–$6149` |
| Monster Pitfall | `$6029–$6149` |
| Myth of Asamia | `$6029–$6149` |
| Nightmare of Santa Claus | `$6029–$6149` |
| One Million Whys | `$6029–$6249` |
| Pharaoh Revenger | `$6029–$6169` |
| Pipemania | `$6029–$6249` |
| Punk Boy | `$6029–$6249` |
| Riddle of the Ancient Tomb | `$6029–$6249` |
| Robin Hood | `$6029–$6249` |
| Snowman Legend | `$6029–$6249` |
| Tennis | `$6029–$6149` |
| Time Warrior | `$6029–$6149` |
| Tornado | `$6029–$6139` |
| Tough Guy | `$6029–$6249` |
| Treasure Hunter | `$6029–$6149` |
| Vindicators | `$6029–$6149` |
| Volcano Panic | `$6029–$61A9` |
| Witty Apee | `$6029–$6149` |
| World Cup Soccer | `$6029–$6151` |

Each displayed glyph is rendered as if produced by a separate one-tile `$F012` call. In the default
mode, cells follow selector order in a 16-by-16 grid. `--unique` sorts byte-distinct glyphs by their
lowest source glyph address and packs them into a smaller grid, labeling each with its selectors and
source addresses. The keep-range table applies to atlas modes as well: excluded selector cells are
black in the regular atlas and omitted from unique-glyph grouping. A set glyph bit is LCD shade 2, matching a
one-tile call's initial plane-1 destination with the other plane cleared; an unset bit is shade 0.
This is an inspection layout, not a claim that one long 256-selector F012 call would leave all 256
glyphs visible: the service wraps its 32-byte column address and overwrites earlier locations. The
outputs also do not show control-mode effects, intervening LCD state, or game-specific runtime bank
changes.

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
