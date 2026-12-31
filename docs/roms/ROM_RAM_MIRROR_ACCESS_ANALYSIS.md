# Possible cartridge accesses to mirrored RAM

This is a first-pass static report from all 62 cartridge disassemblies. It scans the entire linear listings, including bytes that may be data, so counts are candidate operands rather than confirmed executed accesses.

## Reproduction


Static linear-sweep scan of the generated cartridge disassemblies. A row records operand-level
candidates; it does not establish code reachability, actual index values, or indirect pointer
targets. RAM is physically `$0000-$03FF`, mirrored through `$1FFF`; these are the seven
higher aliases `$0400-$1FFF`. Addresses in each row are CPU-visible alias addresses.

`Direct` reports memory-access instruction sites and distinct absolute alias addresses. `Indexed
candidate aliases` is the union of possible effective addresses for 8-bit X/Y over every absolute
indexed site. `Indirect` reports indexed-indirect/indirect-indexed accesses with runtime targets.

| Game | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidate aliases | Indexed write sites / candidate aliases | Indirect reads / writes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 60 / 39 | 33 / 25 | 1038 / 4581 | 834 / 3266 | 4317 / 145 |
| Bao Qing Tian (Bit Corp) (1994) | 1514 / 447 | 1121 / 321 | 14054 / 7168 | 9063 / 7168 | 16543 / 1168 |
| Baseball (Bit Corp) (1991) | 77 / 51 | 39 / 26 | 1175 / 7168 | 624 / 7168 | 1572 / 95 |
| Basketball (Bit Corp) (199X) | 781 / 270 | 353 / 165 | 7578 / 7168 | 3794 / 7168 | 8985 / 468 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 8 / 4 | 7 / 4 | 294 / 1730 | 222 / 1367 | 271 / 16 |
| Bomb Blaster (Bit Corp) (1990) | 8 / 4 | 7 / 4 | 296 / 1730 | 220 / 1111 | 265 / 16 |
| Boom (Bit Corp) (1991) | 41 / 20 | 27 / 12 | 693 / 4095 | 590 / 2794 | 970 / 30 |
| Box Forum (Bit Corp) (1991) | 35 / 23 | 16 / 13 | 558 / 4207 | 341 / 3709 | 1237 / 39 |
| Brick Blaster (Bit Corp) (1990) | 13 / 8 | 7 / 5 | 298 / 2076 | 241 / 1314 | 1446 / 43 |
| Cosmic Fighter (Bit Corp) (1990) | 17 / 17 | 13 / 13 | 270 / 7168 | 135 / 1471 | 945 / 57 |
| Cube Up (Bit Corp) (1990) | 4 / 3 | 4 / 2 | 209 / 1321 | 151 / 1249 | 335 / 18 |
| Devil Castle (Bit Corp) (1991) | 71 / 42 | 31 / 22 | 742 / 7168 | 440 / 4298 | 587 / 23 |
| Dino Ball (Bit Corp) (1991) | 27 / 23 | 13 / 11 | 406 / 7168 | 318 / 7168 | 1289 / 78 |
| Dino Bibo (Bit Corp) (1991) | 61 / 37 | 40 / 23 | 989 / 5135 | 639 / 2945 | 612 / 53 |
| Dinosaur Park (Phinnex) (1993) | 766 / 268 | 565 / 194 | 9077 / 7168 | 5015 / 7168 | 9027 / 832 |
| Enchanted Bricks (Bit Corp) (1990) | 34 / 21 | 21 / 13 | 296 / 7168 | 242 / 7168 | 1287 / 46 |
| Famous 7 (UMC) (1993) | 236 / 103 | 128 / 63 | 1731 / 6520 | 1245 / 5794 | 1821 / 103 |
| Fantasy Travel (UMC) (1993) | 262 / 137 | 160 / 94 | 2700 / 7168 | 1766 / 7168 | 12480 / 164 |
| Fist of Thunder (Bit Corp) (1991) | 154 / 107 | 109 / 70 | 1776 / 7052 | 1088 / 5961 | 1680 / 119 |
| Flipuzzle (Bit Corp) (1991) | 44 / 31 | 30 / 21 | 417 / 4334 | 282 / 3104 | 2265 / 32 |
| Flying Goblin (Bit Corp) (1991) | 124 / 65 | 82 / 43 | 1507 / 7168 | 907 / 7168 | 2223 / 146 |
| Fortress of Fierceness (World) | 134 / 70 | 90 / 43 | 1047 / 7168 | 546 / 7168 | 1643 / 53 |
| Fortune 'n Luck (Bit Corp) (1992) | 234 / 121 | 138 / 75 | 3181 / 7168 | 1531 / 7168 | 2906 / 266 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 1905 / 420 | 1358 / 304 | 15429 / 7168 | 8629 / 7168 | 13337 / 1192 |
| Galaxy Invaders (Bit Corp) (1990) | 43 / 33 | 22 / 19 | 300 / 5197 | 827 / 4602 | 481 / 31 |
| GP Race (Bit Corp) (1992) | 815 / 317 | 704 / 276 | 2699 / 7168 | 1557 / 7168 | 3456 / 257 |
| Hot Hero (Bit Corp) (199X) | 1007 / 277 | 669 / 197 | 12708 / 7168 | 6801 / 7168 | 10430 / 764 |
| Incantational Couple (World) | 86 / 29 | 40 / 14 | 401 / 7168 | 229 / 7168 | 610 / 31 |
| Insect War (UMC) (1995) | 2121 / 377 | 1691 / 238 | 13790 / 7168 | 9244 / 7168 | 15073 / 1307 |
| Jewelriss (Bit Corp) (1990) | 12 / 6 | 12 / 7 | 500 / 7168 | 360 / 7168 | 691 / 45 |
| Kiki Inland (World) | 129 / 85 | 85 / 60 | 1811 / 6044 | 1047 / 5384 | 1560 / 84 |
| Kill Shot (Bit Corp) (1991) | 28 / 20 | 20 / 17 | 586 / 7168 | 462 / 7168 | 2104 / 22 |
| Kung-Fu Fighter (Bit Corp) (1990) | 39 / 19 | 14 / 8 | 387 / 3796 | 340 / 3243 | 1319 / 31 |
| Legend of Dragon Knight (Bit Corp) (1991) | 304 / 92 | 136 / 51 | 1563 / 7168 | 1023 / 5132 | 1440 / 96 |
| Magic Jigsaw (Bit Corp) (1991) | 24 / 20 | 8 / 7 | 880 / 4483 | 524 / 2582 | 889 / 86 |
| Marauder (Bit Corp) (1991) | 18 / 13 | 8 / 5 | 577 / 4748 | 416 / 3596 | 2541 / 19 |
| Mars Voyage (Bit Corp) (1991) | 192 / 91 | 129 / 57 | 1954 / 7168 | 1343 / 6472 | 1660 / 138 |
| Mighty Boxer (World) | 446 / 116 | 339 / 77 | 3878 / 7168 | 2399 / 7168 | 6342 / 376 |
| Mighty Tank (Bit Corp) (1990) | 33 / 24 | 17 / 14 | 251 / 2874 | 194 / 2032 | 1170 / 49 |
| Mini Golf (Bit Corp) (1990) | 10 / 10 | 6 / 6 | 267 / 2030 | 260 / 1260 | 1322 / 33 |
| Money Maze (Bit Corp) (1990) | 47 / 11 | 13 / 6 | 499 / 2842 | 456 / 1826 | 927 / 14 |
| Monster Pitfall (Bit Corp) (1990) | 100 / 48 | 41 / 30 | 507 / 7168 | 280 / 7168 | 1921 / 27 |
| Myth of Asamia (Bit Corp) (1990) | 36 / 26 | 28 / 20 | 488 / 6003 | 313 / 4611 | 1075 / 130 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 24 / 15 | 10 / 7 | 554 / 4564 | 350 / 3161 | 3675 / 30 |
| One Million Whys (UMC) (1993) | 1735 / 448 | 1088 / 296 | 15062 / 7168 | 7183 / 7168 | 19183 / 1072 |
| Pharaoh Revenger (Bit Corp) (1991) | 129 / 55 | 86 / 24 | 537 / 7168 | 477 / 7168 | 2364 / 80 |
| Pipemania (Bit Corp) (1991) | 40 / 27 | 31 / 21 | 681 / 7168 | 356 / 2887 | 658 / 106 |
| Punk Boy (Bit Corp) (1992) | 98 / 56 | 46 / 26 | 1699 / 7168 | 914 / 7168 | 1317 / 92 |
| QuizFighter (UMC) (1993) | 959 / 319 | 671 / 211 | 8266 / 7168 | 4697 / 7168 | 8434 / 659 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 1254 / 517 | 826 / 346 | 15495 / 7168 | 7662 / 7168 | 15322 / 1431 |
| Robin Hood (Phinnex) (1994) | 1489 / 321 | 1300 / 215 | 12232 / 7168 | 7767 / 7168 | 14776 / 1368 |
| Snowman Legend (Bit Corp) (1991) | 47 / 29 | 14 / 13 | 706 / 4727 | 397 / 2566 | 593 / 53 |
| Tennis (Bit Corp) (1991) | 64 / 35 | 60 / 35 | 613 / 5415 | 354 / 3585 | 672 / 40 |
| The Golden Pyramid (Bit Corp) (199X) | 983 / 409 | 513 / 239 | 15427 / 7168 | 8052 / 7168 | 15239 / 1381 |
| Time Warrior (Bit Corp) (1990) | 25 / 22 | 15 / 13 | 387 / 7168 | 279 / 7168 | 1639 / 42 |
| Tornado (Bit Corp) (1991) | 74 / 44 | 40 / 20 | 827 / 7168 | 667 / 7168 | 1019 / 40 |
| Tough Guy (UMC) (1993) | 298 / 177 | 162 / 99 | 3213 / 7168 | 1585 / 7168 | 3114 / 195 |
| Treasure Hunter (Bit Corp) (1990) | 26 / 21 | 17 / 15 | 412 / 2360 | 239 / 2434 | 6129 / 2 |
| Vindicators (Bit Corp) (1990) | 33 / 24 | 16 / 13 | 252 / 2601 | 175 / 1948 | 1115 / 51 |
| Volcano Panic (Bit Corp) (1991) | 286 / 77 | 187 / 48 | 3057 / 7168 | 1571 / 7168 | 2604 / 129 |
| Witty Apee (Bit Corp) (1990) | 67 / 30 | 46 / 26 | 1153 / 3814 | 210 / 1590 | 2413 / 18 |
| World Cup Soccer (Bit Corp) (199X) | 152 / 47 | 116 / 30 | 1661 / 7168 | 975 / 7168 | 1627 / 175 |

## Corpus union

- Direct absolute read aliases: 2510 of 7168.
- Direct absolute write aliases: 1850 of 7168.
- Indexed read candidate aliases: 7168 of 7168.
- Indexed write candidate aliases: 7168 of 7168.
- Aliases with no direct or indexed operand candidate in these listings: 0.

These counts are useful for prioritizing trace checks, not for declaring addresses safe to
reclaim. Data bytes can decode as instructions in a linear sweep, indirect targets are unknown,
and unexecuted or dynamically constructed accesses remain possible.

A control-flow-filtered follow-up is in [ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md).
