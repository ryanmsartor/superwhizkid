# Reachable-code candidates for mirrored RAM accesses

The scan starts at the three cartridge header stubs and follows ordinary fall-through,
conditional branches, JSR/RTS, and direct JMP. Upper-window targets conservatively explore
available cartridge banks; writes to bank-select registers fork subsequent execution across
possible banks. This is an over-approximation, not a full CPU or bank-state emulator.

Only instructions reached by this control-flow walk are counted. Indirect jumps terminate that
path; runtime indirect data targets are counted separately. Embedded data reached by a bad or
computed control-flow edge can still be decoded as code.

Indexed candidates use recognized counted loops and exact register values. Small helper
summaries follow register values through stack saves/restores and propagate a loop bound only
when every reachable call site to that helper is covered by a recognized bounded context.
Selected scratch counters and finite byte-table indexes are also followed when all reachable
writers establish a bounded source range.

Scratch values were conservatively widened to unknown for 17 game(s) after the
per-game abstract-state budget was reached; these games retain broader index candidates.

The BIOS pointer summary follows exact immediate-byte values stored in `$00-$01` at reached
calls to pointer-taking graphics services. It does not model secondary pointers such as the
second `$F015` source at `$02-$03`. A resolved pointer identifies only an input start;
service-readable envelopes are never treated as exclusive data blocks.

| Game | Decoded instruction states / visited abstract states | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Graphics BIOS call sites | Indirect JMPs | Bank-select sites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 28077 / 28077 | 0 / — | 0 / — | 80 / 0 | 48 / 17 | 23 / 0 | $F012×35, $F018×3, $F01B×2, $F01E×1, $F027×5 | 0 | 0 |
| Bao Qing Tian (Bit Corp) (1994) | 101080 / 101080 | 0 / — | 0 / — | 154 / 4 | 101 / 4 | 215 / 0 | $F015×1 | 2 | 59 |
| Baseball (Bit Corp) (1991) | 25799 / 25799 | 0 / — | 0 / — | 10 / 0 | 10 / 212 | 29 / 0 | $F012×30, $F015×10, $F018×4, $F01B×4, $F01E×2, $F021×2, $F027×8 | 0 | 33 |
| Basketball (Bit Corp) (199X) | 15799 / 15799 | 0 / — | 1 / $0600 | 352 / 81 | 135 / 81 | 142 / 8 | $F015×2, $F018×1, $F01B×1 | 11 | 72 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 8809 / 8809 | 0 / — | 0 / — | 143 / 161 | 88 / 193 | 37 / 2 | $F012×18, $F015×5, $F01E×1, $F021×1 | 0 | 0 |
| Bomb Blaster (Bit Corp) (1990) | 8809 / 8809 | 0 / — | 0 / — | 143 / 161 | 88 / 193 | 37 / 2 | $F012×18, $F015×5, $F01E×1, $F021×1 | 0 | 0 |
| Boom (Bit Corp) (1991) | 7336 / 7336 | 0 / — | 0 / — | 210 / 12 | 234 / 12 | 36 / 0 | $F012×28 | 3 | 0 |
| Box Forum (Bit Corp) (1991) | 6256 / 6256 | 0 / — | 0 / — | 60 / 0 | 34 / 0 | 47 / 0 | $F012×23, $F015×3, $F018×1, $F01B×1, $F027×24 | 0 | 0 |
| Brick Blaster (Bit Corp) (1990) | 6278 / 6278 | 0 / — | 0 / — | 72 / 65 | 71 / 65 | 15 / 0 | $F012×9, $F015×5, $F018×1, $F01B×1, $F021×1, $F027×12 | 0 | 0 |
| Cosmic Fighter (Bit Corp) (1990) | 17418 / 17418 | 0 / — | 0 / — | 8 / 0 | 14 / 0 | 17 / 0 | $F012×12, $F015×3, $F018×3, $F01B×8, $F027×3 | 0 | 0 |
| Cube Up (Bit Corp) (1990) | 27740 / 27740 | 0 / — | 0 / — | 79 / 0 | 45 / 0 | 23 / 0 | $F012×31, $F018×2, $F01B×2, $F01E×1, $F027×5 | 0 | 0 |
| Devil Castle (Bit Corp) (1991) | 11638 / 11638 | 0 / — | 0 / — | 71 / 200 | 57 / 200 | 62 / 0 | $F012×19, $F015×6, $F018×4, $F01B×4, $F01E×3, $F021×3, $F027×29 | 0 | 0 |
| Dino Ball (Bit Corp) (1991) | 20885 / 20885 | 0 / — | 0 / — | 26 / 0 | 21 / 0 | 35 / 0 | $F012×30, $F015×21, $F018×1, $F01B×1, $F027×2 | 0 | 0 |
| Dino Bibo (Bit Corp) (1991) | 13683 / 13683 | 0 / — | 0 / — | 355 / 41 | 206 / 113 | 31 / 2 | $F012×42, $F015×14, $F027×1 | 0 | 0 |
| Dinosaur Park (Phinnex) (1993) | 6745 / 6762 | 0 / — | 0 / — | 153 / 81 | 45 / 81 | 71 / 8 | $F015×10 | 0 | 29 |
| Enchanted Bricks (Bit Corp) (1990) | 6135 / 6135 | 0 / — | 0 / — | 68 / 65 | 68 / 65 | 15 / 0 | $F012×7, $F015×3, $F018×1, $F01B×1, $F027×16 | 0 | 0 |
| Famous 7 (UMC) (1993) | 27856 / 27875 | 2 / $0700, $12AC | 1 / $0700 | 133 / 56 | 126 / 56 | 98 / 2 | $F012×33, $F015×47, $F01E×1, $F021×1 | 0 | 58 |
| Fantasy Travel (UMC) (1993) | 27821 / 27821 | 0 / — | 0 / — | 189 / 209 | 154 / 243 | 97 / 2 | $F012×10, $F015×2, $F018×1, $F01B×4, $F021×2 | 2 | 150 |
| Fist of Thunder (Bit Corp) (1991) | 66054 / 66054 | 0 / — | 0 / — | 327 / 121 | 220 / 0 | 44 / 2 | $F012×17, $F015×8 | 0 | 19 |
| Flipuzzle (Bit Corp) (1991) | 40244 / 40244 | 0 / — | 0 / — | 84 / 0 | 46 / 113 | 42 / 7 | $F012×32, $F015×3, $F027×4 | 0 | 0 |
| Flying Goblin (Bit Corp) (1991) | 20003 / 20009 | 0 / — | 0 / — | 428 / 58 | 305 / 58 | 50 / 1 | $F012×34, $F015×50, $F018×5, $F01B×5 | 0 | 31 |
| Fortress of Fierceness (World) | 5941 / 5941 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | $F012×6, $F015×2 | 2 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 16513 / 16513 | 0 / — | 0 / — | 28 / 219 | 13 / 219 | 59 / 0 | $F012×36, $F015×27, $F01E×3, $F021×3, $F027×3 | 0 | 39 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 15805 / 15805 | 0 / — | 0 / — | 310 / 216 | 224 / 216 | 153 / 0 | $F012×5, $F01E×4, $F021×1 | 8 | 65 |
| Galaxy Invaders (Bit Corp) (1990) | 15467 / 15467 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | $F012×21, $F015×5, $F018×3, $F01B×3, $F01E×1, $F021×1, $F027×13 | 0 | 0 |
| GP Race (Bit Corp) (1992) | 22530 / 22537 | 0 / — | 0 / — | 205 / 168 | 100 / 168 | 73 / 2 | $F015×3, $F018×5, $F01E×6, $F021×1, $F027×1 | 0 | 73 |
| Hot Hero (Bit Corp) (199X) | 27520 / 27881 | 2 / $070E, $1E8B | 1 / $1E8B | 607 / 617 | 283 / 617 | 445 / 14 | $F015×2, $F01E×4 | 1 | 95 |
| Incantational Couple (World) | 14853 / 14853 | 0 / — | 0 / — | 10 / 0 | 11 / 0 | 35 / 0 | $F012×14, $F015×13, $F01B×2, $F021×4, $F027×5 | 0 | 0 |
| Insect War (UMC) (1995) | 14026 / 14026 | 0 / — | 0 / — | 292 / 216 | 220 / 216 | 153 / 0 | $F012×5, $F01E×4, $F021×1 | 8 | 57 |
| Jewelriss (Bit Corp) (1990) | 36130 / 36130 | 0 / — | 0 / — | 81 / 0 | 45 / 113 | 31 / 2 | $F012×15, $F015×22, $F018×2, $F01B×2, $F027×1 | 0 | 0 |
| Kiki Inland (World) | 6804 / 6804 | 0 / — | 0 / — | 182 / 179 | 94 / 179 | 65 / 0 | $F012×6, $F015×4 | 3 | 36 |
| Kill Shot (Bit Corp) (1991) | 12066 / 12066 | 0 / — | 0 / — | 135 / 161 | 131 / 193 | 62 / 3 | $F012×19, $F015×11, $F018×3, $F01B×3, $F027×45 | 2 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 13140 / 13140 | 0 / — | 0 / — | 8 / 0 | 10 / 0 | 24 / 0 | $F012×9, $F015×1, $F018×4, $F01B×4, $F027×5 | 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 18428 / 18428 | 0 / — | 0 / — | 234 / 247 | 78 / 247 | 113 / 2 | $F012×8, $F015×9, $F018×3, $F01B×3, $F01E×2, $F021×2, $F027×4 | 8 | 46 |
| Magic Jigsaw (Bit Corp) (1991) | 8199 / 8199 | 0 / — | 0 / — | 223 / 0 | 184 / 0 | 57 / 0 | $F012×44, $F015×8, $F018×1, $F01B×1, $F027×7 | 0 | 0 |
| Marauder (Bit Corp) (1991) | 6499 / 6499 | 0 / — | 0 / — | 122 / 161 | 95 / 193 | 54 / 3 | $F012×18, $F015×8, $F027×9 | 0 | 0 |
| Mars Voyage (Bit Corp) (1991) | 18956 / 18962 | 0 / — | 0 / — | 525 / 231 | 434 / 231 | 59 / 1 | $F012×12, $F015×14, $F018×1, $F01B×1, $F01E×2, $F021×2, $F027×12 | 0 | 62 |
| Mighty Boxer (World) | 13996 / 14022 | 0 / — | 0 / — | 139 / 207 | 59 / 207 | 51 / 1 | $F012×42, $F015×30, $F018×47, $F01B×1, $F01E×11, $F027×1 | 0 | 70 |
| Mighty Tank (Bit Corp) (1990) | 12182 / 12183 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | $F012×7, $F018×6, $F01B×5, $F027×16 | 0 | 0 |
| Mini Golf (Bit Corp) (1990) | 15074 / 15074 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | $F012×14, $F015×6, $F018×20, $F01B×20, $F01E×1, $F021×1, $F027×8 | 0 | 0 |
| Money Maze (Bit Corp) (1990) | 90188 / 90188 | 0 / — | 0 / — | 198 / 0 | 153 / 0 | 33 / 0 | $F012×4, $F015×2, $F01E×1, $F021×1, $F027×16 | 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 5816 / 5816 | 0 / — | 0 / — | 67 / 0 | 21 / 0 | 32 / 0 | $F012×9, $F015×2, $F018×1, $F01B×1, $F027×5 | 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 9725 / 9725 | 0 / — | 0 / — | 50 / 0 | 17 / 0 | 41 / 0 | $F012×39, $F015×3, $F027×3 | 6 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 7746 / 7746 | 0 / — | 0 / — | 218 / 0 | 178 / 0 | 44 / 0 | $F012×14, $F015×2, $F018×1, $F027×18 | 0 | 0 |
| One Million Whys (UMC) (1993) | 26572 / 26665 | 1 / $1004 | 1 / $1004 | 139 / 424 | 67 / 168 | 119 / 6 | $F015×11, $F018×15, $F01E×21, $F021×2 | 1 | 45 |
| Pharaoh Revenger (Bit Corp) (1991) | 8494 / 8495 | 0 / — | 0 / — | 98 / 225 | 144 / 217 | 86 / 1 | $F012×8, $F015×5, $F027×3 | 0 | 0 |
| Pipemania (Bit Corp) (1991) | 9547 / 9547 | 0 / — | 0 / — | 71 / 0 | 45 / 0 | 42 / 0 | $F012×25, $F015×2, $F018×1, $F01B×1, $F01E×3, $F021×3, $F027×16 | 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 12614 / 12614 | 0 / — | 0 / — | 317 / 98 | 201 / 98 | 64 / 0 | — | 3 | 34 |
| QuizFighter (UMC) (1993) | 16058 / 16106 | 0 / — | 0 / — | 268 / 440 | 100 / 184 | 134 / 1 | $F015×8, $F018×6, $F01B×7, $F01E×6, $F021×3 | 2 | 35 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 19851 / 19851 | 0 / — | 0 / — | 231 / 91 | 96 / 91 | 134 / 0 | $F015×24, $F018×2, $F01E×11 | 4 | 55 |
| Robin Hood (Phinnex) (1994) | 18018 / 18026 | 0 / — | 0 / — | 220 / 113 | 97 / 113 | 120 / 8 | $F015×15, $F01E×1 | 0 | 38 |
| Snowman Legend (Bit Corp) (1991) | 14188 / 14188 | 0 / — | 0 / — | 210 / 232 | 106 / 232 | 54 / 2 | $F012×7, $F015×6, $F027×24 | 0 | 0 |
| Tennis (Bit Corp) (1991) | 22043 / 22044 | 0 / — | 0 / — | 188 / 122 | 64 / 122 | 49 / 3 | $F012×2, $F018×1, $F01B×1 | 1 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 7518 / 7537 | 0 / — | 0 / — | 267 / 217 | 92 / 111 | 146 / 0 | — | 2 | 28 |
| Time Warrior (Bit Corp) (1990) | 12977 / 12977 | 0 / — | 0 / — | 8 / 0 | 8 / 0 | 23 / 0 | $F012×11, $F015×13, $F018×8, $F01B×1, $F01E×3, $F021×2, $F027×23 | 0 | 0 |
| Tornado (Bit Corp) (1991) | 11001 / 11001 | 0 / — | 0 / — | 352 / 212 | 297 / 212 | 29 / 3 | $F012×14, $F015×8, $F018×2, $F01B×1 | 0 | 0 |
| Tough Guy (UMC) (1993) | 25096 / 25096 | 0 / — | 0 / — | 104 / 228 | 79 / 228 | 95 / 2 | $F012×17, $F015×2, $F018×1, $F01B×1, $F01E×2, $F021×2, $F027×1 | 2 | 84 |
| Treasure Hunter (Bit Corp) (1990) | 8012 / 8012 | 0 / — | 0 / — | 204 / 0 | 106 / 0 | 42 / 0 | $F012×10, $F015×2, $F018×1, $F01B×1, $F027×7 | 0 | 0 |
| Vindicators (Bit Corp) (1990) | 12564 / 12565 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | $F012×7, $F015×1, $F018×6, $F01B×5, $F027×16 | 0 | 0 |
| Volcano Panic (Bit Corp) (1991) | 42440 / 42440 | 0 / — | 0 / — | 14 / 0 | 20 / 0 | 58 / 0 | $F012×10, $F015×8, $F01E×16, $F021×58, $F027×32 | 0 | 124 |
| Witty Apee (Bit Corp) (1990) | 9816 / 9816 | 0 / — | 0 / — | 162 / 0 | 102 / 0 | 45 / 5 | $F012×6, $F015×2, $F018×1, $F01B×1, $F027×12 | 0 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 30878 / 30908 | 0 / — | 0 / — | 798 / 0 | 337 / 113 | 59 / 13 | $F012×13, $F015×9, $F027×11 | 0 | 49 |

## Corpus union

- Direct read aliases observed: 5 / 7168: $0700, $070E, $1004, $12AC, $1E8B
- Direct write aliases observed: 4 / 7168: $0600, $0700, $1004, $1E8B
- Indexed read candidate aliases: 1144 / 7168.
- Indexed write candidate aliases: 632 / 7168.
- Reachable graphics-service call sites: $F012=905, $F015=488, $F018=168, $F01B=99, $F01E=112, $F021=98, $F027=426
- Exact `$00-$01` graphics-service pointers resolved: 1592 call-site/pointer pairs
- Resolved `$00-$01` pointers targeting mirrored RAM: 0 pairs
  (requires exact immediate-byte flow into both `$00` and `$01`; unknown pointers are not counted).
- Resolved pointer targets by region: cartridge ROM=1426, mirrored RAM=0, canonical RAM=166, other=0
- `$F012` ROM descriptors resolved from their width byte: 647 call-site/pointer pairs
- Resolved `$F012` descriptor spans intersecting reachable code: 10

Indexed candidates cover 1144 read and 632 write aliases. Remaining uncertainty comes from unknown index
values, computed indirect targets, and mapper values that cannot be resolved statically.
These results still need runtime trace confirmation before any mirror can be considered
available for special use.

## `$F012` descriptor spans that also contain reachable code

For each resolved ROM pointer, the first byte gives the tile count and the following
selector bytes use the service's 8-bit pointer indexing. Width zero reads 256 selectors
and wraps to the width byte. The table shows only spans with at least one byte also decoded
on a reached code path; it demonstrates why a service-readable span cannot be blanket-ruled
out as data. It does not prove runtime execution order or exclude other kinds of overlap.

| Game | Call ROM bank | Call CPU PC | Descriptor ROM bank | Pointer | Width | Reached code bytes in descriptor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 0 | $628D | 0 | $68FE | 19 | 7 |
| Cube Up (Bit Corp) (1990) | 0 | $628D | 0 | $68FE | 19 | 7 |
| Fantasy Travel (UMC) (1993) | 1 | $A126 | 1 | $A1FF | 7 | 2 |
| Fortune 'n Luck (Bit Corp) (1992) | 5 | $A7E0 | 5 | $A8FF | 3 | 1 |
| Fortune 'n Luck (Bit Corp) (1992) | 7 | $A0D8 | 7 | $A0F8 | 11 | 2 |
| Mini Golf (Bit Corp) (1990) | 0 | $6696 | 1 | $C4FC | 8 | 2 |
| Pharaoh Revenger (Bit Corp) (1991) | 1 | $B3DD | 1 | $B804 | 5 | 2 |
| Pharaoh Revenger (Bit Corp) (1991) | 1 | $B81B | 1 | $B804 | 5 | 2 |
| Vindicators (Bit Corp) (1990) | 1 | $A461 | 1 | $A6FE | 5 | 1 |
| Volcano Panic (Bit Corp) (1991) | 5 | $A1ED | 5 | $A1FF | 1 | 1 |

## Direct absolute reference sites

The rows below record every reached instruction that directly names a mirror address.
ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.

| Game | Access | Mirror address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Basketball (Bit Corp) (199X) | write | $0600 | 7 | $01C1EE | $A1EE | $8D | `STA $0600` | $A1EB (fall-through) |
| Famous 7 (UMC) (1993) | read | $12AC | 3 | $00C046 | $A046 | $2D | `AND $12AC` | $A043 (fall-through) |
| Famous 7 (UMC) (1993) | read | $0700 | 2 | $0082E5 | $A2E5 | $0E | `ASL $0700` | $A2E3 (bank-select write) |
| Famous 7 (UMC) (1993) | write | $0700 | 2 | $0082E5 | $A2E5 | $0E | `ASL $0700` | $A2E3 (bank-select write) |
| Hot Hero (Bit Corp) (199X) | read | $070E | 2 | $00833C | $A33C | $0D | `ORA $070E` | $A33A (bank-select write) |
| Hot Hero (Bit Corp) (199X) | read | $1E8B | 14 | $03B52A | $D52A | $CE | `DEC $1E8B` | $D528 (fall-through) |
| Hot Hero (Bit Corp) (199X) | write | $1E8B | 14 | $03B52A | $D52A | $CE | `DEC $1E8B` | $D528 (fall-through) |
| One Million Whys (UMC) (1993) | read | $1004 | 26 | $068444 | $A444 | $0E | `ASL $1004` | $A442 (bank-select write) |
| One Million Whys (UMC) (1993) | write | $1004 | 26 | $068444 | $A444 | $0E | `ASL $1004` | $A442 (bank-select write) |
