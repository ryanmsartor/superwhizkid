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
| Bao Qing Tian (Bit Corp) (1994) | 5694 / 5764 | 2 / $0ABB, $14B1 | 1 / $0ABB | 170 / 4 | 104 / 4 | 227 / 0 | 3 | 59 |
| Baseball (Bit Corp) (1991) | 9602 / 9622 | 0 / — | 0 / — | 13 / 0 | 10 / 212 | 32 / 0 | 0 | 33 |
| Basketball (Bit Corp) (199X) | 13252 / 13348 | 2 / $1E8B | 3 / $0600, $1E8B | 366 / 81 | 139 / 81 | 155 / 9 | 11 | 64 |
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
| Dinosaur Park (Phinnex) (1993) | 30236 / 30525 | 0 / — | 0 / — | 678 / 593 | 62 / 337 | 105 / 11 | 0 | 29 |
| Enchanted Bricks (Bit Corp) (1990) | 4883 / 4883 | 0 / — | 0 / — | 68 / 65 | 68 / 65 | 15 / 0 | 0 | 0 |
| Famous 7 (UMC) (1993) | 10396 / 10419 | 1 / $12AC | 0 / — | 133 / 56 | 126 / 56 | 99 / 2 | 0 | 56 |
| Fantasy Travel (UMC) (1993) | 17275 / 17369 | 0 / — | 1 / $0885 | 203 / 1019 | 162 / 763 | 127 / 2 | 3 | 148 |
| Fist of Thunder (Bit Corp) (1991) | 9335 / 9363 | 1 / $0A3D | 1 / $0A3D | 337 / 209 | 223 / 209 | 46 / 2 | 0 | 17 |
| Flipuzzle (Bit Corp) (1991) | 7566 / 7566 | 0 / — | 0 / — | 84 / 193 | 46 / 193 | 42 / 7 | 0 | 0 |
| Flying Goblin (Bit Corp) (1991) | 10846 / 10863 | 0 / — | 0 / — | 427 / 58 | 305 / 58 | 50 / 1 | 0 | 30 |
| Fortress of Fierceness (World) | 3565 / 3565 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | 2 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 7581 / 7596 | 0 / — | 0 / — | 28 / 219 | 13 / 219 | 59 / 0 | 0 | 39 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 9368 / 9587 | 2 / $064C, $064E | 1 / $19B9 | 343 / 216 | 238 / 216 | 198 / 0 | 8 | 65 |
| Galaxy Invaders (Bit Corp) (1990) | 8099 / 8099 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | 0 | 0 |
| GP Race (Bit Corp) (1992) | 7855 / 7905 | 1 / $0F00 | 1 / $0F00 | 212 / 7168 | 102 / 7168 | 76 / 2 | 0 | 71 |
| Hot Hero (Bit Corp) (199X) | 15718 / 15991 | 1 / $092F | 2 / $092F, $0F95 | 606 / 1000 | 272 / 744 | 429 / 12 | 1 | 80 |
| Incantational Couple (World) | 5964 / 5964 | 0 / — | 0 / — | 10 / 0 | 11 / 0 | 35 / 0 | 0 | 0 |
| Insect War (UMC) (1995) | 8669 / 8842 | 1 / $06C7 | 1 / $06C7 | 331 / 216 | 231 / 216 | 186 / 4 | 11 | 57 |
| Jewelriss (Bit Corp) (1990) | 6022 / 6022 | 0 / — | 0 / — | 81 / 193 | 45 / 193 | 31 / 2 | 0 | 0 |
| Kiki Inland (World) | 4255 / 4286 | 0 / — | 0 / — | 237 / 435 | 124 / 435 | 73 / 1 | 4 | 40 |
| Kill Shot (Bit Corp) (1991) | 7176 / 7176 | 0 / — | 0 / — | 135 / 193 | 131 / 193 | 62 / 3 | 2 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 5683 / 5683 | 0 / — | 0 / — | 8 / 0 | 10 / 0 | 24 / 0 | 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 9171 / 9214 | 0 / — | 0 / — | 257 / 247 | 98 / 247 | 124 / 2 | 8 | 44 |
| Magic Jigsaw (Bit Corp) (1991) | 6804 / 6804 | 0 / — | 0 / — | 223 / 0 | 184 / 0 | 57 / 0 | 0 | 0 |
| Marauder (Bit Corp) (1991) | 4670 / 4670 | 0 / — | 0 / — | 122 / 193 | 95 / 193 | 54 / 3 | 0 | 0 |
| Mars Voyage (Bit Corp) (1991) | 10169 / 10202 | 1 / $11A9 | 0 / — | 529 / 231 | 435 / 231 | 59 / 1 | 0 | 61 |
| Mighty Boxer (World) | 8824 / 8981 | 3 / $0A3D | 3 / $0A3D | 164 / 719 | 73 / 719 | 80 / 1 | 0 | 69 |
| Mighty Tank (Bit Corp) (1990) | 8396 / 8397 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Mini Golf (Bit Corp) (1990) | 7717 / 7717 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | 0 | 0 |
| Money Maze (Bit Corp) (1990) | 6840 / 6840 | 0 / — | 0 / — | 198 / 17 | 153 / 17 | 33 / 0 | 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 4492 / 4492 | 0 / — | 0 / — | 67 / 0 | 21 / 0 | 32 / 0 | 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 5821 / 5821 | 0 / — | 0 / — | 50 / 0 | 17 / 0 | 41 / 0 | 6 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 5365 / 5365 | 0 / — | 0 / — | 218 / 0 | 178 / 0 | 44 / 0 | 0 | 0 |
| One Million Whys (UMC) (1993) | 13775 / 13880 | 0 / — | 0 / — | 209 / 424 | 81 / 424 | 208 / 8 | 3 | 50 |
| Pharaoh Revenger (Bit Corp) (1991) | 6505 / 6506 | 0 / — | 0 / — | 98 / 225 | 144 / 217 | 86 / 1 | 0 | 0 |
| Pipemania (Bit Corp) (1991) | 6785 / 6785 | 0 / — | 0 / — | 71 / 0 | 45 / 0 | 42 / 0 | 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 6350 / 6376 | 0 / — | 0 / — | 328 / 98 | 202 / 98 | 71 / 1 | 3 | 34 |
| QuizFighter (UMC) (1993) | 8585 / 8641 | 0 / — | 0 / — | 271 / 695 | 98 / 184 | 138 / 1 | 2 | 34 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 7951 / 8079 | 5 / $0C20, $0EAD, $1E8B | 2 / $1E8B | 239 / 91 | 96 / 91 | 148 / 2 | 5 | 55 |
| Robin Hood (Phinnex) (1994) | 17223 / 17342 | 1 / $06C7 | 1 / $06C7 | 502 / 467 | 163 / 206 | 204 / 8 | 3 | 36 |
| Snowman Legend (Bit Corp) (1991) | 7677 / 7677 | 0 / — | 0 / — | 210 / 232 | 106 / 232 | 54 / 2 | 0 | 0 |
| Tennis (Bit Corp) (1991) | 6631 / 6632 | 0 / — | 0 / — | 188 / 122 | 64 / 122 | 49 / 3 | 1 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 24489 / 24982 | 11 / $04AD, $0702, $070F, $0D0A, $0DAF, $0DED, $0ED6, $19A1, $1E8B | 6 / $0702, $070F, $0FA6, $1E8B | 670 / 1241 | 221 / 729 | 286 / 3 | 4 | 51 |
| Time Warrior (Bit Corp) (1990) | 6633 / 6633 | 0 / — | 0 / — | 8 / 0 | 8 / 0 | 23 / 0 | 0 | 0 |
| Tornado (Bit Corp) (1991) | 7158 / 7158 | 0 / — | 0 / — | 352 / 212 | 297 / 212 | 29 / 3 | 0 | 0 |
| Tough Guy (UMC) (1993) | 16608 / 16643 | 0 / — | 0 / — | 133 / 228 | 98 / 228 | 107 / 3 | 2 | 82 |
| Treasure Hunter (Bit Corp) (1990) | 4291 / 4291 | 0 / — | 0 / — | 204 / 0 | 106 / 0 | 42 / 0 | 0 | 0 |
| Vindicators (Bit Corp) (1990) | 8415 / 8416 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Volcano Panic (Bit Corp) (1991) | 11013 / 11043 | 0 / — | 0 / — | 26 / 0 | 20 / 0 | 60 / 0 | 0 | 124 |
| Witty Apee (Bit Corp) (1990) | 4634 / 4634 | 0 / — | 0 / — | 162 / 0 | 102 / 0 | 45 / 5 | 0 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 14270 / 14287 | 0 / — | 0 / — | 795 / 193 | 337 / 193 | 59 / 13 | 0 | 36 |

## Corpus union

- Direct read aliases observed: 21 / 7168: $04AD, $064C, $064E, $06C7, $0702, $070F, $092F, $0A3D, $0ABB, $0C20, $0D0A, $0DAF, $0DED, $0EAD, $0ED6, $0F00, $11A9, $12AC, $14B1, $19A1, $1E8B
- Direct write aliases observed: 13 / 7168: $0600, $06C7, $0702, $070F, $0885, $092F, $0A3D, $0ABB, $0F00, $0F95, $0FA6, $19B9, $1E8B
- Indexed read candidate aliases: 7168 / 7168.
- Indexed write candidate aliases: 7168 / 7168.

The indexed union still covers all aliases because edges entering selectable upper banks are
expanded across possible bank contents; this does not mean every game accesses every address.
These results still need runtime trace confirmation before any mirror can be considered
available for special use.

## Direct absolute reference sites

The rows below record every reached instruction that directly names a mirror address.
ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path. The
incoming edge is the first edge recorded by the traversal, not a complete path proof.

| Game | Access | Mirror address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Bao Qing Tian (Bit Corp) (1994) | read | $14B1 | 24 | $060006 | $A006 | $2C | `BIT $14B1` | $641A (JSR target) |
| Bao Qing Tian (Bit Corp) (1994) | read | $0ABB | 0 | $003FC3 | $9FC3 | $CE | `DEC $0ABB` | $A008 (conditional branch) |
| Bao Qing Tian (Bit Corp) (1994) | write | $0ABB | 0 | $003FC3 | $9FC3 | $CE | `DEC $0ABB` | $A008 (conditional branch) |
| Basketball (Bit Corp) (199X) | read | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FC4 (fall-through) |
| Basketball (Bit Corp) (199X) | read | $1E8B | 0 | $003FA5 | $9FA5 | $CE | `DEC $1E8B` | $9FA3 (fall-through) |
| Basketball (Bit Corp) (199X) | write | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FC4 (fall-through) |
| Basketball (Bit Corp) (199X) | write | $1E8B | 0 | $003FA5 | $9FA5 | $CE | `DEC $1E8B` | $9FA3 (fall-through) |
| Basketball (Bit Corp) (199X) | write | $0600 | 7 | $01C1EE | $A1EE | $8D | `STA $0600` | $A1EB (fall-through) |
| Famous 7 (UMC) (1993) | read | $12AC | 3 | $00C046 | $A046 | $2D | `AND $12AC` | $A043 (fall-through) |
| Fantasy Travel (UMC) (1993) | write | $0885 | 7 | $01C03F | $A03F | $8C | `STY $0885` | $68C1 (JSR target) |
| Fist of Thunder (Bit Corp) (1991) | read | $0A3D | 1 | $00400B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Fist of Thunder (Bit Corp) (1991) | write | $0A3D | 1 | $00400B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $064C | 22 | $05800F | $A00F | $AD | `LDA $064C` | $68C3 (JSR target) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | read | $064E | 21 | $05400C | $A00C | $2C | `BIT $064E` | $645D (JSR target) |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | write | $19B9 | 15 | $03C005 | $A005 | $8C | `STY $19B9` | $A003 (fall-through) |
| GP Race (Bit Corp) (1992) | read | $0F00 | 6 | $018027 | $A027 | $0E | `ASL $0F00` | $69BD (JSR target) |
| GP Race (Bit Corp) (1992) | write | $0F00 | 6 | $018027 | $A027 | $0E | `ASL $0F00` | $69BD (JSR target) |
| Hot Hero (Bit Corp) (199X) | read | $092F | 6 | $01801A | $A01A | $2E | `ROL $092F` | $70FD (JSR target) |
| Hot Hero (Bit Corp) (199X) | write | $092F | 6 | $01801A | $A01A | $2E | `ROL $092F` | $70FD (JSR target) |
| Hot Hero (Bit Corp) (199X) | write | $0F95 | 12 | $030020 | $A020 | $8C | `STY $0F95` | $7103 (JSR target) |
| Insect War (UMC) (1995) | read | $06C7 | 0 | $003FDD | $9FDD | $CE | `DEC $06C7` | $A00C (conditional branch) |
| Insect War (UMC) (1995) | write | $06C7 | 0 | $003FDD | $9FDD | $CE | `DEC $06C7` | $A00C (conditional branch) |
| Mars Voyage (Bit Corp) (1991) | read | $11A9 | 2 | $008070 | $A070 | $0D | `ORA $11A9` | $A06E (fall-through) |
| Mighty Boxer (World) | read | $0A3D | 4 | $01000B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Mighty Boxer (World) | read | $0A3D | 5 | $01400B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Mighty Boxer (World) | read | $0A3D | 7 | $01C00B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Mighty Boxer (World) | write | $0A3D | 4 | $01000B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Mighty Boxer (World) | write | $0A3D | 5 | $01400B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Mighty Boxer (World) | write | $0A3D | 7 | $01C00B | $A00B | $CE | `DEC $0A3D` | $A009 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $0C20 | 30 | $078006 | $A006 | $2C | `BIT $0C20` | $6459 (JSR target) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $1E8B | 0 | $003FF3 | $9FF3 | $CE | `DEC $1E8B` | $9FF1 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FF6 (conditional branch) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $0EAD | 20 | $05000C | $A00C | $2C | `BIT $0EAD` | $6447 (JSR target) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | read | $0EAD | 19 | $04C009 | $A009 | $2C | `BIT $0EAD` | $6971 (JSR target) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $1E8B | 0 | $003FF3 | $9FF3 | $CE | `DEC $1E8B` | $9FF1 (fall-through) |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | write | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FF6 (conditional branch) |
| Robin Hood (Phinnex) (1994) | read | $06C7 | 0 | $003FDD | $9FDD | $CE | `DEC $06C7` | $A00C (conditional branch) |
| Robin Hood (Phinnex) (1994) | write | $06C7 | 0 | $003FDD | $9FDD | $CE | `DEC $06C7` | $A00C (conditional branch) |
| The Golden Pyramid (Bit Corp) (199X) | read | $19A1 | 17 | $044004 | $A004 | $6D | `ADC $19A1` | $64E9 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $1E8B | 0 | $003FF3 | $9FF3 | $CE | `DEC $1E8B` | $9FF1 (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | read | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FF6 (conditional branch) |
| The Golden Pyramid (Bit Corp) (199X) | read | $0DAF | 13 | $034020 | $A020 | $4D | `EOR $0DAF` | $8CC3 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $1E8B | 0 | $003FA5 | $9FA5 | $CE | `DEC $1E8B` | $A015 (conditional branch) |
| The Golden Pyramid (Bit Corp) (199X) | read | $0D0A | 4 | $01003F | $A03F | $0D | `ORA $0D0A` | $69F7 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $0DED | 27 | $06C018 | $A018 | $0D | `ORA $0DED` | $6563 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $04AD | 30 | $078048 | $A048 | $AD | `LDA $04AD` | $A045 (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | read | $0702 | 30 | $07A504 | $C504 | $4E | `LSR $0702` | $65E6 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $0ED6 | 19 | $04C012 | $A012 | $AE | `LDX $0ED6` | $65F6 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | read | $070F | 2 | $008056 | $A056 | $0E | `ASL $070F` | $A054 (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | write | $1E8B | 0 | $003FF3 | $9FF3 | $CE | `DEC $1E8B` | $9FF1 (fall-through) |
| The Golden Pyramid (Bit Corp) (199X) | write | $1E8B | 0 | $003FC6 | $9FC6 | $CE | `DEC $1E8B` | $9FF6 (conditional branch) |
| The Golden Pyramid (Bit Corp) (199X) | write | $1E8B | 0 | $003FA5 | $9FA5 | $CE | `DEC $1E8B` | $A015 (conditional branch) |
| The Golden Pyramid (Bit Corp) (199X) | write | $0FA6 | 30 | $078022 | $A022 | $8E | `STX $0FA6` | $706A (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | write | $0702 | 30 | $07A504 | $C504 | $4E | `LSR $0702` | $65E6 (JSR target) |
| The Golden Pyramid (Bit Corp) (199X) | write | $070F | 2 | $008056 | $A056 | $0E | `ASL $070F` | $A054 (fall-through) |

## Triage notes

The aligned-header rule removed one false write candidate: Mars Voyage's `$STA $0C4C` at ROM offset
`$000022` was the overlapping decode of bytes inside the start/NMI stubs, not an independently
reachable instruction. The remaining direct candidates have explicit incoming control-flow edges,
but their bank state and full predecessor paths are not proven.

Basketball's `$STA $0600` at ROM offset `$01C1EE` is in a coherent instruction sequence and is a
high-priority trace target. Several other candidates enter selectable banks through calls, where
this pass explores every possible bank. The repeated `$DEC $1E8B` sites near fixed-bank offsets
`$3FA5-$3FF3` are especially worth checking: their local windows contain several bytes rendered as
`.byte`, so the static path may have followed data or an unsupported instruction.

The site list is therefore an audit queue. It does not establish executed accesses or safe
addresses. A next static improvement is to retain complete predecessor chains and recover indirect
dispatch targets; runtime access traces are needed to validate the remaining sites.
