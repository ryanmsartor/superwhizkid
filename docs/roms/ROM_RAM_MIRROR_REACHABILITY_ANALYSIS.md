# Reachable-code analysis of mirrored RAM access candidates

This report follows likely cartridge code paths from the documented start, NMI, and IRQ stubs. It refines the all-bytes linear scan in [ROM_RAM_MIRROR_ACCESS_ANALYSIS.md](ROM_RAM_MIRROR_ACCESS_ANALYSIS.md), but remains static and conservative.

## Reproduction

```sh
python3 tools/gamate-rom-disassemble.py /path/to/cartridges analysis-output/gamate-disassembly
python3 tools/gamate-rom-mirror-reachability.py analysis-output/gamate-disassembly
```

The scan starts at the three cartridge header stubs and follows ordinary fall-through,
conditional branches, JSR/RTS, and direct JMP. Upper-window targets conservatively explore
available cartridge banks when the selector is unknown. The scan tracks immediate register
constants and simple transfers into mapper writes; a known selector value keeps only that bank.
This is an over-approximation, not a full CPU or bank-state emulator.

Only instructions reached by this control-flow walk are counted. Indirect jumps terminate that
path; runtime indirect data targets are counted separately. Indexed accesses use a known X/Y value
when available; otherwise all 8-bit values are considered. Memory loads, arithmetic, and
index-counter updates invalidate tracked register constants. Embedded data reached by a bad or
computed control-flow edge can still be decoded as code.

| Game | Decoded instruction states / visited abstract states | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Indirect JMPs | Bank-select sites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 3452 / 3452 | 0 / — | 0 / — | 80 / 0 | 48 / 17 | 23 / 0 | 0 | 0 |
| Bao Qing Tian (Bit Corp) (1994) | 4012 / 4019 | 0 / — | 0 / — | 35 / 0 | 13 / 0 | 137 / 0 | 0 | 54 |
| Baseball (Bit Corp) (1991) | 4404 / 4414 | 0 / — | 0 / — | 9 / 256 | 11 / 468 | 20 / 0 | 0 | 17 |
| Basketball (Bit Corp) (199X) | 3266 / 3289 | 0 / — | 0 / — | 103 / 81 | 68 / 81 | 58 / 8 | 0 | 42 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 8506 / 8506 | 0 / — | 0 / — | 143 / 193 | 88 / 193 | 37 / 2 | 0 | 0 |
| Bomb Blaster (Bit Corp) (1990) | 8506 / 8506 | 0 / — | 0 / — | 143 / 193 | 88 / 193 | 37 / 2 | 0 | 0 |
| Boom (Bit Corp) (1991) | 6106 / 6106 | 0 / — | 0 / — | 210 / 12 | 234 / 12 | 36 / 0 | 3 | 0 |
| Box Forum (Bit Corp) (1991) | 5286 / 5286 | 0 / — | 0 / — | 60 / 0 | 34 / 212 | 47 / 0 | 0 | 0 |
| Brick Blaster (Bit Corp) (1990) | 6276 / 6276 | 0 / — | 0 / — | 72 / 65 | 71 / 65 | 15 / 0 | 0 | 0 |
| Cosmic Fighter (Bit Corp) (1990) | 9509 / 9509 | 0 / — | 0 / — | 8 / 0 | 14 / 0 | 17 / 0 | 0 | 0 |
| Cube Up (Bit Corp) (1990) | 3265 / 3265 | 0 / — | 0 / — | 79 / 0 | 45 / 0 | 23 / 0 | 0 | 0 |
| Devil Castle (Bit Corp) (1991) | 10681 / 10681 | 0 / — | 0 / — | 71 / 200 | 57 / 200 | 62 / 0 | 0 | 0 |
| Dino Ball (Bit Corp) (1991) | 7793 / 7793 | 0 / — | 0 / — | 26 / 0 | 21 / 0 | 35 / 0 | 0 | 0 |
| Dino Bibo (Bit Corp) (1991) | 10987 / 10987 | 0 / — | 0 / — | 355 / 193 | 206 / 193 | 31 / 2 | 0 | 0 |
| Dinosaur Park (Phinnex) (1993) | 6259 / 6275 | 0 / — | 0 / — | 143 / 81 | 43 / 81 | 59 / 8 | 0 | 30 |
| Enchanted Bricks (Bit Corp) (1990) | 6133 / 6133 | 0 / — | 0 / — | 68 / 65 | 68 / 65 | 15 / 0 | 0 | 0 |
| Famous 7 (UMC) (1993) | 9830 / 9897 | 0 / — | 0 / — | 68 / 0 | 100 / 0 | 56 / 0 | 0 | 50 |
| Fantasy Travel (UMC) (1993) | 13661 / 13796 | 0 / — | 0 / — | 167 / 482 | 132 / 500 | 159 / 3 | 0 | 85 |
| Fist of Thunder (Bit Corp) (1991) | 4049 / 4068 | 1 / $067C | 0 / — | 139 / 465 | 96 / 209 | 13 / 2 | 1 | 19 |
| Flipuzzle (Bit Corp) (1991) | 8698 / 8698 | 0 / — | 0 / — | 84 / 193 | 46 / 193 | 42 / 7 | 0 | 0 |
| Flying Goblin (Bit Corp) (1991) | 4956 / 5081 | 4 / $0D0D, $1983, $1E8B | 2 / $1913, $1E8B | 59 / 800 | 59 / 288 | 72 / 17 | 1 | 53 |
| Fortress of Fierceness (World) | 5928 / 5928 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | 2 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 3354 / 3366 | 1 / $0985 | 0 / — | 11 / 219 | 13 / 211 | 19 / 0 | 1 | 13 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 4191 / 4280 | 18 / $0D0D, $0DFF, $0E0D-$0E0E, $0F1E | 15 / $0E0E, $0F1E | 48 / 216 | 27 / 216 | 46 / 1 | 1 | 51 |
| Galaxy Invaders (Bit Corp) (1990) | 9134 / 9134 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | 0 | 0 |
| GP Race (Bit Corp) (1992) | 10791 / 10815 | 1 / $079A | 2 / $079A, $1F67 | 61 / 168 | 26 / 168 | 12 / 2 | 0 | 64 |
| Hot Hero (Bit Corp) (199X) | 6981 / 7007 | 1 / $079A | 1 / $079A | 61 / 209 | 19 / 488 | 63 / 0 | 0 | 67 |
| Incantational Couple (World) | 8083 / 8083 | 0 / — | 0 / — | 10 / 0 | 11 / 0 | 35 / 0 | 0 | 0 |
| Insect War (UMC) (1995) | 3457 / 3547 | 2 / $1568, $1F1F | 0 / — | 42 / 216 | 35 / 216 | 64 / 2 | 2 | 50 |
| Jewelriss (Bit Corp) (1990) | 7138 / 7138 | 0 / — | 0 / — | 81 / 193 | 45 / 193 | 31 / 2 | 0 | 0 |
| Kiki Inland (World) | 3498 / 3515 | 0 / — | 0 / — | 129 / 435 | 73 / 179 | 31 / 0 | 1 | 39 |
| Kill Shot (Bit Corp) (1991) | 10235 / 10235 | 0 / — | 0 / — | 135 / 193 | 131 / 193 | 62 / 3 | 2 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 6481 / 6481 | 0 / — | 0 / — | 8 / 0 | 10 / 0 | 24 / 0 | 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 14323 / 14396 | 1 / $0D08 | 0 / — | 147 / 247 | 36 / 503 | 81 / 2 | 5 | 53 |
| Magic Jigsaw (Bit Corp) (1991) | 8168 / 8168 | 0 / — | 0 / — | 223 / 0 | 184 / 0 | 57 / 0 | 0 | 0 |
| Marauder (Bit Corp) (1991) | 6253 / 6253 | 0 / — | 0 / — | 122 / 193 | 95 / 193 | 54 / 3 | 0 | 0 |
| Mars Voyage (Bit Corp) (1991) | 2714 / 2795 | 0 / — | 0 / — | 47 / 5 | 56 / 5 | 24 / 0 | 1 | 41 |
| Mighty Boxer (World) | 1808 / 1872 | 1 / $0E3E | 1 / $0E3E | 35 / 256 | 24 / 463 | 19 / 3 | 0 | 50 |
| Mighty Tank (Bit Corp) (1990) | 10352 / 10353 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Mini Golf (Bit Corp) (1990) | 8825 / 8825 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | 0 | 0 |
| Money Maze (Bit Corp) (1990) | 10333 / 10333 | 0 / — | 0 / — | 198 / 17 | 153 / 17 | 33 / 0 | 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 5800 / 5800 | 0 / — | 0 / — | 67 / 0 | 21 / 0 | 32 / 0 | 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 8132 / 8132 | 0 / — | 0 / — | 50 / 0 | 17 / 0 | 41 / 0 | 6 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 7746 / 7746 | 0 / — | 0 / — | 218 / 0 | 178 / 0 | 44 / 0 | 0 | 0 |
| One Million Whys (UMC) (1993) | 7059 / 7095 | 0 / — | 0 / — | 60 / 168 | 25 / 168 | 72 / 5 | 1 | 39 |
| Pharaoh Revenger (Bit Corp) (1991) | 7434 / 7435 | 0 / — | 0 / — | 98 / 225 | 144 / 217 | 86 / 1 | 0 | 0 |
| Pipemania (Bit Corp) (1991) | 7659 / 7659 | 0 / — | 0 / — | 71 / 0 | 45 / 0 | 42 / 0 | 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 2944 / 2966 | 0 / — | 0 / — | 75 / 30 | 75 / 51 | 27 / 0 | 0 | 22 |
| QuizFighter (UMC) (1993) | 8606 / 8661 | 0 / — | 1 / $1DAD | 102 / 681 | 30 / 424 | 48 / 1 | 0 | 36 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 12311 / 12456 | 7 / $089A, $0C00, $1510, $1B1B | 6 / $089A, $0C00, $1B1B | 67 / 259 | 45 / 259 | 88 / 7 | 0 | 58 |
| Robin Hood (Phinnex) (1994) | 4271 / 4283 | 0 / — | 0 / — | 50 / 102 | 31 / 102 | 24 / 0 | 0 | 7 |
| Snowman Legend (Bit Corp) (1991) | 12496 / 12496 | 0 / — | 0 / — | 210 / 232 | 106 / 232 | 54 / 2 | 0 | 0 |
| Tennis (Bit Corp) (1991) | 9891 / 9892 | 0 / — | 0 / — | 188 / 122 | 64 / 122 | 49 / 3 | 1 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 5438 / 5465 | 1 / $10A0 | 1 / $10A0 | 136 / 217 | 41 / 111 | 98 / 0 | 2 | 25 |
| Time Warrior (Bit Corp) (1990) | 7366 / 7366 | 0 / — | 0 / — | 8 / 0 | 8 / 0 | 23 / 0 | 0 | 0 |
| Tornado (Bit Corp) (1991) | 10762 / 10762 | 0 / — | 0 / — | 352 / 212 | 297 / 212 | 29 / 3 | 0 | 0 |
| Tough Guy (UMC) (1993) | 7881 / 7941 | 1 / $10D3 | 4 / $10D3, $128D, $1913 | 76 / 228 | 56 / 228 | 59 / 3 | 2 | 88 |
| Treasure Hunter (Bit Corp) (1990) | 6390 / 6390 | 0 / — | 0 / — | 204 / 0 | 106 / 0 | 42 / 0 | 0 | 0 |
| Vindicators (Bit Corp) (1990) | 10180 / 10181 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Volcano Panic (Bit Corp) (1991) | 17575 / 17597 | 1 / $188D | 1 / $188D | 15 / 0 | 13 / 0 | 25 / 0 | 0 | 128 |
| Witty Apee (Bit Corp) (1990) | 7403 / 7403 | 0 / — | 0 / — | 162 / 0 | 102 / 0 | 45 / 5 | 0 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 7000 / 7080 | 0 / — | 0 / — | 149 / 193 | 85 / 193 | 20 / 24 | 0 | 44 |

## Corpus union

- Direct read aliases observed: 21 / 7168: $067C, $079A, $089A, $0985, $0C00, $0D08, $0D0D, $0DFF, $0E0D-$0E0E, $0E3E, $0F1E, $10A0, $10D3, $1510, $1568, $188D, $1983, $1B1B, $1E8B, $1F1F
- Direct write aliases observed: 15 / 7168: $079A, $089A, $0C00, $0E0E, $0E3E, $0F1E, $10A0, $10D3, $128D, $188D, $1913, $1B1B, $1DAD, $1E8B, $1F67
- Indexed read candidate aliases: 2406 / 7168.
- Indexed write candidate aliases: 1921 / 7168.

Indexed candidates cover 2406 read and 1921 write aliases. Remaining uncertainty comes from unknown index
values, computed indirect targets, and mapper values that cannot be resolved statically.
These results still need runtime trace confirmation before any mirror can be considered
available for special use.

## Direct absolute reference sites

The rows below record every reached instruction that directly names a mirror address.
ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.

| Game | Access | Mirror address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Fist of Thunder (Bit Corp) (1991) | read | $067C | 0 | $000106 | $A106 | $EC | `CPX $067C` | $A104 (fall-through) |
| Flying Goblin (Bit Corp) (1991) | read | $1E8B | 0 | $003E11 | $DE11 | $CE | `DEC $1E8B` | $DE0F (fall-through) |
| Flying Goblin (Bit Corp) (1991) | read | $1983 | 0 | $001F44 | $BF44 | $ED | `SBC $1983` | $BF42 (fall-through) |
| Flying Goblin (Bit Corp) (1991) | read | $1983 | 0 | $001F4C | $BF4C | $ED | `SBC $1983` | $BF4A (fall-through) |
| Flying Goblin (Bit Corp) (1991) | read | $0D0D | 0 | $001EFA | $BEFA | $0D | `ORA $0D0D` | $BEF7 (fall-through) |
| Flying Goblin (Bit Corp) (1991) | write | $1913 | 0 | $0022BE | $C2BE | $8D | `STA $1913` | $C2BC (fall-through) |
| Flying Goblin (Bit Corp) (1991) | write | $1E8B | 0 | $003E11 | $DE11 | $CE | `DEC $1E8B` | $DE0F (fall-through) |
| Fortune 'n Luck (Bit Corp) (1992) | read | $0985 | 5 | $014AC4 | $AAC4 | $AE | `LDX $0985` | $AAC1 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0F1E | 0 | $002DC3 | $CDC3 | $0E | `ASL $0F1E` | $CDC1 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0DFF | 11 | $02C3F2 | $A3F2 | $4D | `EOR $0DFF` | $A3EF (bank-select write) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0D0D | 0 | $001342 | $B342 | $0D | `ORA $0D0D` | $B340 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0D | 0 | $001345 | $B345 | $0D | `ORA $0E0D` | $B342 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001348 | $B348 | $0E | `ASL $0E0E` | $B345 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00134B | $B34B | $0E | `ASL $0E0E` | $B348 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00134E | $B34E | $0E | `ASL $0E0E` | $B34B (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001351 | $B351 | $0E | `ASL $0E0E` | $B34E (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001354 | $B354 | $0E | `ASL $0E0E` | $B351 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001357 | $B357 | $0E | `ASL $0E0E` | $B354 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00135A | $B35A | $0E | `ASL $0E0E` | $B357 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00135D | $B35D | $0E | `ASL $0E0E` | $B35A (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001360 | $B360 | $0E | `ASL $0E0E` | $B35D (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001363 | $B363 | $0E | `ASL $0E0E` | $B360 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001366 | $B366 | $0E | `ASL $0E0E` | $B363 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $001369 | $B369 | $0E | `ASL $0E0E` | $B366 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00136C | $B36C | $0E | `ASL $0E0E` | $B369 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $0E0E | 0 | $00136F | $B36F | $0E | `ASL $0E0E` | $B36C (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0F1E | 0 | $002DC3 | $CDC3 | $0E | `ASL $0F1E` | $CDC1 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001348 | $B348 | $0E | `ASL $0E0E` | $B345 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00134B | $B34B | $0E | `ASL $0E0E` | $B348 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00134E | $B34E | $0E | `ASL $0E0E` | $B34B (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001351 | $B351 | $0E | `ASL $0E0E` | $B34E (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001354 | $B354 | $0E | `ASL $0E0E` | $B351 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001357 | $B357 | $0E | `ASL $0E0E` | $B354 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00135A | $B35A | $0E | `ASL $0E0E` | $B357 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00135D | $B35D | $0E | `ASL $0E0E` | $B35A (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001360 | $B360 | $0E | `ASL $0E0E` | $B35D (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001363 | $B363 | $0E | `ASL $0E0E` | $B360 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001366 | $B366 | $0E | `ASL $0E0E` | $B363 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $001369 | $B369 | $0E | `ASL $0E0E` | $B366 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00136C | $B36C | $0E | `ASL $0E0E` | $B369 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $0E0E | 0 | $00136F | $B36F | $0E | `ASL $0E0E` | $B36C (fall-through) |
| GP Race (Bit Corp) (1992) | read | $079A | 0 | $003DA2 | $DDA2 | $CE | `DEC $079A` | $DDA0 (fall-through) |
| GP Race (Bit Corp) (1992) | write | $079A | 0 | $003DA2 | $DDA2 | $CE | `DEC $079A` | $DDA0 (fall-through) |
| GP Race (Bit Corp) (1992) | write | $1F67 | 0 | $000DFD | $ADFD | $8C | `STY $1F67` | $ADFC (fall-through) |
| Hot Hero (Bit Corp) (199X) | read | $079A | 0 | $003628 | $D628 | $CE | `DEC $079A` | $D626 (fall-through) |
| Hot Hero (Bit Corp) (199X) | write | $079A | 0 | $003628 | $D628 | $CE | `DEC $079A` | $D626 (fall-through) |
| Insect War (UMC) (1995) | read | $1F1F | 16 | $041198 | $B198 | $0D | `ORA $1F1F` | $B196 (bank-select write) |
| Insect War (UMC) (1995) | read | $1568 | 2 | $00974A | $B74A | $AD | `LDA $1568` | $B747 (bank-select write) |
| Legend of Dragon Knight (Bit Corp) (1991) | read | $0D08 | 0 | $0011A2 | $B1A2 | $0D | `ORA $0D08` | $B19F (fall-through) |
| Mighty Boxer (World) | read | $0E3E | 0 | $001892 | $B892 | $EE | `INC $0E3E` | $B88F (fall-through) |
| Mighty Boxer (World) | write | $0E3E | 0 | $001892 | $B892 | $EE | `INC $0E3E` | $B88F (fall-through) |
| QuizFighter (UMC) (1993) | write | $1DAD | 0 | $00044C | $A44C | $8C | `STY $1DAD` | $A44A (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $0C00 | 0 | $00002F | $A02F | $0E | `ASL $0C00` | $A02D (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $1B1B | 0 | $000071 | $A071 | $0E | `ASL $1B1B` | $A06F (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $089A | 21 | $05716E | $D16E | $CE | `DEC $089A` | $D14E (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $089A | 28 | $07316E | $D16E | $CE | `DEC $089A` | $D14E (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $089A | 21 | $057157 | $D157 | $CE | `DEC $089A` | $D155 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $089A | 28 | $073157 | $D157 | $CE | `DEC $089A` | $D155 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $1510 | 0 | $0032D3 | $D2D3 | $AC | `LDY $1510` | $D2C0 (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $0C00 | 0 | $00002F | $A02F | $0E | `ASL $0C00` | $A02D (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $1B1B | 0 | $000071 | $A071 | $0E | `ASL $1B1B` | $A06F (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $089A | 21 | $05716E | $D16E | $CE | `DEC $089A` | $D14E (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $089A | 28 | $07316E | $D16E | $CE | `DEC $089A` | $D14E (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $089A | 21 | $057157 | $D157 | $CE | `DEC $089A` | $D155 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $089A | 28 | $073157 | $D157 | $CE | `DEC $089A` | $D155 (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | read | $10A0 | 0 | $0002D1 | $A2D1 | $0E | `ASL $10A0` | $A2CF (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | write | $10A0 | 0 | $0002D1 | $A2D1 | $0E | `ASL $10A0` | $A2CF (fall-through) |
| Tough Guy (UMC) (1993) | read | $10D3 | 4 | $01268C | $C68C | $CE | `DEC $10D3` | $C689 (fall-through) |
| Tough Guy (UMC) (1993) | write | $128D | 0 | $000D2C | $AD2C | $8E | `STX $128D` | $AD2A (fall-through) |
| Tough Guy (UMC) (1993) | write | $1913 | 0 | $003915 | $D915 | $8C | `STY $1913` | $D941 (conditional branch) |
| Tough Guy (UMC) (1993) | write | $1913 | 0 | $003919 | $D919 | $8D | `STA $1913` | $D916 (fall-through) |
| Tough Guy (UMC) (1993) | write | $10D3 | 4 | $01268C | $C68C | $CE | `DEC $10D3` | $C689 (fall-through) |
| Volcano Panic (Bit Corp) (1991) | read | $188D | 0 | $000758 | $A758 | $0E | `ASL $188D` | $A756 (fall-through) |
| Volcano Panic (Bit Corp) (1991) | write | $188D | 0 | $000758 | $A758 | $0E | `ASL $188D` | $A756 (fall-through) |

## Triage notes

The table collapses repeated visits to the same physical instruction site. Its incoming-edge column
shows only the first edge found by the traversal, not a complete path proof.

The aligned-header rule continues to exclude the overlapping decode at Mars Voyage offset `$000022`.
The main remaining likely false positive is the run of repeated `ASL $0E0E` decodes in Further
Adventures of Hannibal The Cat around offsets `$001348-$00136F`: each three-byte unit is `0E 0E 0E`,
which is consistent with data bytes being followed as code. The repeated `$DEC $1E8B` loops in other
titles also need execution confirmation before being treated as real accesses.

The bank and index tracking narrowed the indexed union substantially, but unknown values remain
conservative. Indirect data pointers are unresolved, and bank changes made inside a called routine
are not propagated through its return. No address is established as safe to reuse by this analysis.
