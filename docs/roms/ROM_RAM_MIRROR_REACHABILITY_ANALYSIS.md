# Reachable-code analysis of mirrored RAM access candidates

This report follows likely cartridge code paths from the documented start, NMI, and IRQ stubs. It refines the all-bytes linear scan in [ROM_RAM_MIRROR_ACCESS_ANALYSIS.md](ROM_RAM_MIRROR_ACCESS_ANALYSIS.md), but remains static and conservative.

## Reproduction


The scan starts at the three cartridge header stubs and follows ordinary fall-through,
conditional branches, JSR/RTS, and direct JMP. Upper-window targets conservatively explore
available cartridge banks; writes to bank-select registers fork subsequent execution across
possible banks. This is an over-approximation, not a full CPU or bank-state emulator.

Only instructions reached by this control-flow walk are counted. Indirect jumps terminate that
path; runtime indirect data targets are counted separately. Embedded data reached by a bad or
computed control-flow edge can still be decoded as code.

| Game | Decoded instructions / visited bank-PC states | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Indirect JMPs | Bank-select sites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 2568 / 2568 | 0 / — | 0 / — | 80 / 0 | 48 / 17 | 23 / 0 | 0 | 0 |
| Bao Qing Tian (Bit Corp) (1994) | 5696 / 5764 | 2 / $0ABB, $14B1 | 1 / $0ABB | 171 / 4 | 104 / 4 | 227 / 0 | 3 | 59 |
| Baseball (Bit Corp) (1991) | 9615 / 9627 | 0 / — | 0 / — | 14 / 0 | 10 / 212 | 32 / 0 | 0 | 33 |
| Basketball (Bit Corp) (199X) | 13264 / 13354 | 2 / $1E8B | 3 / $0600, $1E8B | 368 / 81 | 139 / 81 | 155 / 10 | 11 | 64 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 5083 / 5083 | 0 / — | 0 / — | 143 / 193 | 88 / 193 | 37 / 2 | 0 | 0 |
| Bomb Blaster (Bit Corp) (1990) | 5083 / 5083 | 0 / — | 0 / — | 143 / 193 | 88 / 193 | 37 / 2 | 0 | 0 |
| Boom (Bit Corp) (1991) | 4755 / 4755 | 0 / — | 0 / — | 210 / 12 | 234 / 12 | 36 / 0 | 3 | 0 |
| Box Forum (Bit Corp) (1991) | 3957 / 3957 | 0 / — | 0 / — | 60 / 0 | 34 / 212 | 47 / 0 | 0 | 0 |
| Brick Blaster (Bit Corp) (1990) | 4939 / 4939 | 0 / — | 0 / — | 72 / 65 | 71 / 65 | 15 / 0 | 0 | 0 |
| Cosmic Fighter (Bit Corp) (1990) | 8344 / 8344 | 0 / — | 0 / — | 8 / 0 | 14 / 0 | 17 / 0 | 0 | 0 |
| Cube Up (Bit Corp) (1990) | 2392 / 2392 | 0 / — | 0 / — | 79 / 0 | 45 / 0 | 23 / 0 | 0 | 0 |
| Devil Castle (Bit Corp) (1991) | 7628 / 7628 | 0 / — | 0 / — | 71 / 200 | 57 / 200 | 62 / 0 | 0 | 0 |
| Dino Ball (Bit Corp) (1991) | 7032 / 7032 | 0 / — | 0 / — | 26 / 0 | 21 / 0 | 35 / 0 | 0 | 0 |
| Dino Bibo (Bit Corp) (1991) | 7370 / 7370 | 0 / — | 0 / — | 355 / 193 | 206 / 193 | 31 / 2 | 0 | 0 |
| Dinosaur Park (Phinnex) (1993) | 30247 / 30529 | 0 / — | 0 / — | 678 / 593 | 62 / 337 | 105 / 11 | 0 | 29 |
| Enchanted Bricks (Bit Corp) (1990) | 4883 / 4883 | 0 / — | 0 / — | 68 / 65 | 68 / 65 | 15 / 0 | 0 | 0 |
| Famous 7 (UMC) (1993) | 10407 / 10424 | 1 / $12AC | 0 / — | 133 / 56 | 126 / 56 | 100 / 2 | 0 | 56 |
| Fantasy Travel (UMC) (1993) | 17290 / 17378 | 0 / — | 1 / $0885 | 203 / 1019 | 162 / 763 | 127 / 2 | 3 | 148 |
| Fist of Thunder (Bit Corp) (1991) | 9345 / 9367 | 1 / $0A3D | 1 / $0A3D | 338 / 209 | 224 / 209 | 47 / 2 | 0 | 17 |
| Flipuzzle (Bit Corp) (1991) | 7566 / 7566 | 0 / — | 0 / — | 84 / 193 | 46 / 193 | 42 / 7 | 0 | 0 |
| Flying Goblin (Bit Corp) (1991) | 10857 / 10868 | 0 / — | 0 / — | 427 / 58 | 305 / 58 | 52 / 1 | 0 | 30 |
| Fortress of Fierceness (World) | 3565 / 3565 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | 2 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 7587 / 7599 | 0 / — | 0 / — | 28 / 219 | 13 / 219 | 61 / 0 | 0 | 39 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 9386 / 9598 | 2 / $064C, $064E | 1 / $19B9 | 343 / 216 | 238 / 216 | 199 / 0 | 8 | 65 |
| Galaxy Invaders (Bit Corp) (1990) | 8099 / 8099 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | 0 | 0 |
| GP Race (Bit Corp) (1992) | 7868 / 7911 | 1 / $0F00 | 1 / $0F00 | 212 / 7168 | 102 / 7168 | 77 / 2 | 0 | 71 |
| Hot Hero (Bit Corp) (199X) | 15723 / 15993 | 1 / $092F | 2 / $092F, $0F95 | 606 / 1000 | 272 / 744 | 429 / 12 | 1 | 80 |
| Incantational Couple (World) | 5964 / 5964 | 0 / — | 0 / — | 10 / 0 | 11 / 0 | 35 / 0 | 0 | 0 |
| Insect War (UMC) (1995) | 8684 / 8851 | 1 / $06C7 | 1 / $06C7 | 331 / 216 | 231 / 216 | 187 / 4 | 11 | 57 |
| Jewelriss (Bit Corp) (1990) | 6022 / 6022 | 0 / — | 0 / — | 81 / 193 | 45 / 193 | 31 / 2 | 0 | 0 |
| Kiki Inland (World) | 4264 / 4290 | 0 / — | 0 / — | 237 / 435 | 124 / 435 | 74 / 1 | 4 | 40 |
| Kill Shot (Bit Corp) (1991) | 7176 / 7176 | 0 / — | 0 / — | 135 / 193 | 131 / 193 | 62 / 3 | 2 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 5683 / 5683 | 0 / — | 0 / — | 8 / 0 | 10 / 0 | 24 / 0 | 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 9178 / 9217 | 0 / — | 0 / — | 257 / 247 | 98 / 247 | 124 / 2 | 8 | 44 |
| Magic Jigsaw (Bit Corp) (1991) | 6804 / 6804 | 0 / — | 0 / — | 223 / 0 | 184 / 0 | 57 / 0 | 0 | 0 |
| Marauder (Bit Corp) (1991) | 4670 / 4670 | 0 / — | 0 / — | 122 / 193 | 95 / 193 | 54 / 3 | 0 | 0 |
| Mars Voyage (Bit Corp) (1991) | 10181 / 10209 | 1 / $11A9 | 1 / $0C4C | 529 / 231 | 435 / 231 | 60 / 1 | 0 | 61 |
| Mighty Boxer (World) | 8838 / 8988 | 3 / $0A3D | 3 / $0A3D | 164 / 719 | 73 / 719 | 80 / 1 | 0 | 69 |
| Mighty Tank (Bit Corp) (1990) | 8396 / 8397 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Mini Golf (Bit Corp) (1990) | 7717 / 7717 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | 0 | 0 |
| Money Maze (Bit Corp) (1990) | 6840 / 6840 | 0 / — | 0 / — | 198 / 17 | 153 / 17 | 33 / 0 | 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 4492 / 4492 | 0 / — | 0 / — | 67 / 0 | 21 / 0 | 32 / 0 | 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 5821 / 5821 | 0 / — | 0 / — | 50 / 0 | 17 / 0 | 41 / 0 | 6 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 5365 / 5365 | 0 / — | 0 / — | 218 / 0 | 178 / 0 | 44 / 0 | 0 | 0 |
| One Million Whys (UMC) (1993) | 13777 / 13881 | 0 / — | 0 / — | 209 / 424 | 81 / 424 | 208 / 8 | 3 | 50 |
| Pharaoh Revenger (Bit Corp) (1991) | 6505 / 6506 | 0 / — | 0 / — | 98 / 225 | 144 / 217 | 86 / 1 | 0 | 0 |
| Pipemania (Bit Corp) (1991) | 6785 / 6785 | 0 / — | 0 / — | 71 / 0 | 45 / 0 | 42 / 0 | 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 6361 / 6381 | 0 / — | 0 / — | 328 / 98 | 202 / 98 | 73 / 1 | 3 | 34 |
| QuizFighter (UMC) (1993) | 8593 / 8646 | 0 / — | 0 / — | 272 / 695 | 99 / 184 | 139 / 1 | 2 | 34 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 7956 / 8082 | 5 / $0C20, $0EAD, $1E8B | 2 / $1E8B | 239 / 91 | 96 / 91 | 149 / 2 | 5 | 55 |
| Robin Hood (Phinnex) (1994) | 17240 / 17357 | 1 / $06C7 | 1 / $06C7 | 503 / 467 | 164 / 206 | 207 / 8 | 3 | 36 |
| Snowman Legend (Bit Corp) (1991) | 7677 / 7677 | 0 / — | 0 / — | 210 / 232 | 106 / 232 | 54 / 2 | 0 | 0 |
| Tennis (Bit Corp) (1991) | 6631 / 6632 | 0 / — | 0 / — | 188 / 122 | 64 / 122 | 49 / 3 | 1 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 24501 / 24987 | 11 / $04AD, $0702, $070F, $0D0A, $0DAF, $0DED, $0ED6, $19A1, $1E8B | 6 / $0702, $070F, $0FA6, $1E8B | 670 / 1241 | 221 / 729 | 287 / 3 | 4 | 51 |
| Time Warrior (Bit Corp) (1990) | 6633 / 6633 | 0 / — | 0 / — | 8 / 0 | 8 / 0 | 23 / 0 | 0 | 0 |
| Tornado (Bit Corp) (1991) | 7158 / 7158 | 0 / — | 0 / — | 352 / 212 | 297 / 212 | 29 / 3 | 0 | 0 |
| Tough Guy (UMC) (1993) | 16625 / 16652 | 0 / — | 0 / — | 133 / 228 | 98 / 228 | 108 / 4 | 2 | 82 |
| Treasure Hunter (Bit Corp) (1990) | 4291 / 4291 | 0 / — | 0 / — | 204 / 0 | 106 / 0 | 42 / 0 | 0 | 0 |
| Vindicators (Bit Corp) (1990) | 8415 / 8416 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Volcano Panic (Bit Corp) (1991) | 11022 / 11046 | 0 / — | 0 / — | 27 / 0 | 21 / 0 | 60 / 0 | 0 | 124 |
| Witty Apee (Bit Corp) (1990) | 4634 / 4634 | 0 / — | 0 / — | 162 / 0 | 102 / 0 | 45 / 5 | 0 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 14282 / 14293 | 0 / — | 0 / — | 795 / 193 | 337 / 193 | 61 / 13 | 1 | 36 |

## Corpus union

- Direct read aliases observed: 21 / 7168: $04AD, $064C, $064E, $06C7, $0702, $070F, $092F, $0A3D, $0ABB, $0C20, $0D0A, $0DAF, $0DED, $0EAD, $0ED6, $0F00, $11A9, $12AC, $14B1, $19A1, $1E8B
- Direct write aliases observed: 14 / 7168: $0600, $06C7, $0702, $070F, $0885, $092F, $0A3D, $0ABB, $0C4C, $0F00, $0F95, $0FA6, $19B9, $1E8B
- Indexed read candidate aliases: 7168 / 7168.
- Indexed write candidate aliases: 7168 / 7168.

The indexed union still covers all aliases because edges entering selectable upper banks are
expanded across possible bank contents; this does not mean every game accesses every address.
These results still need runtime trace confirmation before any mirror can be considered
available for special use.
