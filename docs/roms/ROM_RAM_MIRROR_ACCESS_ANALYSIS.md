# Possible cartridge accesses to mirrored RAM

Range selection and limitations are described in [ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).

Static linear-sweep scan of the generated cartridge disassemblies. A row records operand-level
candidates; it does not establish code reachability, actual index values, or indirect pointer
targets. Selected CPU addresses: $0400-$1FFF.

`Direct` reports memory-access instruction sites and distinct selected addresses. `Indexed
candidates` is the union of possible effective addresses for 8-bit X/Y over absolute and
zero-page indexed sites. `Indirect` reports pointer accesses whose targets are not resolved.

| Game | Direct read sites / aliases | Direct write sites / aliases | Indexed read sites / candidate aliases | Indexed write sites / candidate aliases | Indirect reads / writes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 60 / 39 | 33 / 25 | 1466 / 4581 | 899 / 3266 | 4312 / 145 |
| Bao Qing Tian (Bit Corp) (1994) | 1514 / 447 | 1121 / 321 | 19508 / 7168 | 10540 / 7168 | 16543 / 1168 |
| Baseball (Bit Corp) (1991) | 77 / 51 | 39 / 26 | 1582 / 6762 | 889 / 5515 | 1572 / 95 |
| Basketball (Bit Corp) (199X) | 781 / 270 | 353 / 165 | 9329 / 7168 | 4385 / 7153 | 8985 / 468 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 8 / 4 | 7 / 4 | 391 / 1730 | 265 / 1367 | 271 / 16 |
| Bomb Blaster (Bit Corp) (1990) | 8 / 4 | 7 / 4 | 393 / 1730 | 263 / 1111 | 265 / 16 |
| Boom (Bit Corp) (1991) | 41 / 20 | 27 / 12 | 815 / 4095 | 600 / 2794 | 970 / 30 |
| Box Forum (Bit Corp) (1991) | 35 / 23 | 16 / 13 | 787 / 4207 | 537 / 3709 | 1237 / 39 |
| Brick Blaster (Bit Corp) (1990) | 13 / 8 | 7 / 5 | 444 / 2076 | 268 / 1314 | 1446 / 43 |
| Cosmic Fighter (Bit Corp) (1990) | 17 / 17 | 13 / 13 | 400 / 3023 | 158 / 1471 | 945 / 57 |
| Cube Up (Bit Corp) (1990) | 4 / 3 | 4 / 2 | 305 / 1321 | 164 / 1249 | 335 / 18 |
| Devil Castle (Bit Corp) (1991) | 71 / 42 | 31 / 22 | 1201 / 5620 | 588 / 4298 | 587 / 23 |
| Dino Ball (Bit Corp) (1991) | 27 / 23 | 13 / 11 | 453 / 4600 | 336 / 3863 | 1289 / 78 |
| Dino Bibo (Bit Corp) (1991) | 61 / 37 | 40 / 23 | 1081 / 5135 | 697 / 2945 | 612 / 53 |
| Dinosaur Park (Phinnex) (1993) | 766 / 268 | 565 / 194 | 11426 / 7168 | 5796 / 7161 | 9027 / 832 |
| Enchanted Bricks (Bit Corp) (1990) | 34 / 21 | 21 / 13 | 343 / 3100 | 268 / 2586 | 1287 / 46 |
| Famous 7 (UMC) (1993) | 236 / 103 | 128 / 63 | 2206 / 6520 | 1406 / 5794 | 1821 / 103 |
| Fantasy Travel (UMC) (1993) | 262 / 137 | 160 / 94 | 3750 / 7168 | 2244 / 7030 | 12480 / 164 |
| Fist of Thunder (Bit Corp) (1991) | 154 / 107 | 109 / 70 | 2119 / 7052 | 1257 / 5961 | 1680 / 119 |
| Flipuzzle (Bit Corp) (1991) | 44 / 31 | 30 / 21 | 504 / 4334 | 322 / 3104 | 2265 / 32 |
| Flying Goblin (Bit Corp) (1991) | 124 / 65 | 82 / 43 | 2038 / 6611 | 1056 / 5668 | 2223 / 146 |
| Fortress of Fierceness (World) | 134 / 70 | 90 / 43 | 1243 / 6814 | 616 / 5902 | 1643 / 53 |
| Fortune 'n Luck (Bit Corp) (1992) | 234 / 121 | 138 / 75 | 4253 / 7098 | 1866 / 6423 | 2906 / 266 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 1905 / 420 | 1358 / 304 | 19033 / 7168 | 9705 / 7168 | 13337 / 1192 |
| Galaxy Invaders (Bit Corp) (1990) | 43 / 33 | 22 / 19 | 428 / 5197 | 854 / 4602 | 481 / 31 |
| GP Race (Bit Corp) (1992) | 815 / 317 | 704 / 276 | 3806 / 6619 | 1857 / 5759 | 3456 / 257 |
| Hot Hero (Bit Corp) (199X) | 1007 / 277 | 669 / 197 | 16766 / 7168 | 7762 / 7168 | 10430 / 764 |
| Incantational Couple (World) | 86 / 29 | 40 / 14 | 546 / 5521 | 286 / 3435 | 610 / 31 |
| Insect War (UMC) (1995) | 2121 / 377 | 1691 / 238 | 19858 / 7168 | 11004 / 7168 | 15073 / 1307 |
| Jewelriss (Bit Corp) (1990) | 12 / 6 | 12 / 7 | 530 / 3519 | 378 / 2377 | 691 / 45 |
| Kiki Inland (World) | 129 / 85 | 85 / 60 | 2219 / 6044 | 1165 / 5384 | 1560 / 84 |
| Kill Shot (Bit Corp) (1991) | 28 / 20 | 20 / 17 | 692 / 3222 | 497 / 2517 | 2104 / 22 |
| Kung-Fu Fighter (Bit Corp) (1990) | 39 / 19 | 14 / 8 | 461 / 3796 | 352 / 3243 | 1319 / 31 |
| Legend of Dragon Knight (Bit Corp) (1991) | 304 / 92 | 136 / 51 | 1983 / 6090 | 1265 / 5132 | 1440 / 96 |
| Magic Jigsaw (Bit Corp) (1991) | 24 / 20 | 8 / 7 | 1130 / 4483 | 678 / 2582 | 889 / 86 |
| Marauder (Bit Corp) (1991) | 18 / 13 | 8 / 5 | 838 / 4748 | 462 / 3596 | 2541 / 19 |
| Mars Voyage (Bit Corp) (1991) | 192 / 91 | 129 / 57 | 2525 / 7168 | 1538 / 6472 | 1660 / 138 |
| Mighty Boxer (World) | 446 / 116 | 339 / 77 | 5070 / 7117 | 2742 / 6792 | 6342 / 376 |
| Mighty Tank (Bit Corp) (1990) | 33 / 24 | 17 / 14 | 377 / 2874 | 202 / 2032 | 1170 / 49 |
| Mini Golf (Bit Corp) (1990) | 10 / 10 | 6 / 6 | 306 / 2030 | 274 / 1260 | 1322 / 33 |
| Money Maze (Bit Corp) (1990) | 47 / 11 | 13 / 6 | 684 / 2842 | 531 / 1826 | 927 / 14 |
| Monster Pitfall (Bit Corp) (1990) | 100 / 48 | 41 / 30 | 776 / 5946 | 430 / 4862 | 1921 / 27 |
| Myth of Asamia (Bit Corp) (1990) | 36 / 26 | 28 / 20 | 647 / 6003 | 419 / 4611 | 1075 / 130 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 24 / 15 | 10 / 7 | 680 / 4564 | 442 / 3161 | 3675 / 30 |
| One Million Whys (UMC) (1993) | 1735 / 448 | 1088 / 296 | 20200 / 7168 | 8793 / 7168 | 19183 / 1072 |
| Pharaoh Revenger (Bit Corp) (1991) | 129 / 55 | 86 / 24 | 648 / 5677 | 561 / 5538 | 2364 / 80 |
| Pipemania (Bit Corp) (1991) | 40 / 27 | 31 / 21 | 832 / 4907 | 484 / 2887 | 658 / 106 |
| Punk Boy (Bit Corp) (1992) | 98 / 56 | 46 / 26 | 2058 / 6236 | 995 / 5359 | 1317 / 92 |
| QuizFighter (UMC) (1993) | 959 / 319 | 671 / 211 | 11443 / 7168 | 5569 / 7142 | 8434 / 659 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 1254 / 517 | 826 / 346 | 19468 / 7168 | 9113 / 7168 | 15322 / 1431 |
| Robin Hood (Phinnex) (1994) | 1489 / 321 | 1300 / 215 | 16964 / 7168 | 9106 / 7161 | 14776 / 1368 |
| Snowman Legend (Bit Corp) (1991) | 47 / 29 | 14 / 13 | 954 / 4727 | 530 / 2566 | 593 / 53 |
| Tennis (Bit Corp) (1991) | 64 / 35 | 60 / 35 | 749 / 5415 | 394 / 3585 | 672 / 40 |
| The Golden Pyramid (Bit Corp) (199X) | 983 / 409 | 513 / 239 | 23151 / 7168 | 9470 / 7168 | 15239 / 1381 |
| Time Warrior (Bit Corp) (1990) | 25 / 22 | 15 / 13 | 468 / 5502 | 318 / 3754 | 1639 / 42 |
| Tornado (Bit Corp) (1991) | 74 / 44 | 40 / 20 | 998 / 5055 | 725 / 4499 | 1019 / 40 |
| Tough Guy (UMC) (1993) | 298 / 177 | 162 / 99 | 3975 / 7129 | 1969 / 7107 | 3114 / 195 |
| Treasure Hunter (Bit Corp) (1990) | 26 / 21 | 17 / 15 | 639 / 2360 | 268 / 2434 | 6129 / 2 |
| Vindicators (Bit Corp) (1990) | 33 / 24 | 16 / 13 | 393 / 2601 | 184 / 1948 | 1115 / 51 |
| Volcano Panic (Bit Corp) (1991) | 286 / 77 | 187 / 48 | 5676 / 6943 | 1984 / 5437 | 2604 / 129 |
| Witty Apee (Bit Corp) (1990) | 67 / 30 | 46 / 26 | 1252 / 3814 | 232 / 1590 | 2413 / 18 |
| World Cup Soccer (Bit Corp) (199X) | 152 / 47 | 116 / 30 | 2281 / 5113 | 1154 / 3958 | 1627 / 175 |

## Corpus union

- Direct read addresses: 2510 of 7168.
- Direct write addresses: 1850 of 7168.
- Indexed read candidate addresses: 7168 of 7168.
- Indexed write candidate addresses: 7168 of 7168.
- Addresses with no direct or indexed operand candidate in these listings: 0.

These counts are useful for prioritizing trace checks, not for declaring addresses safe to
reclaim. Data bytes can decode as instructions in a linear sweep, indirect targets are unknown,
and unexecuted or dynamically constructed accesses remain possible.

A reachable-code follow-up, including caller-specific BIOS pointer and `$F012` descriptor
analysis, is in [ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md](ROM_RAM_MIRROR_REACHABILITY_ANALYSIS.md).
