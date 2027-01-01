# Reachable-code candidates for mirrored RAM accesses

Selected CPU addresses: $0400-$1FFF.

Range selection and limitations are described in [ROM_ADDRESS_ACCESS_ANALYSIS.md](ROM_ADDRESS_ACCESS_ANALYSIS.md).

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

| Game | Decoded instruction states / visited abstract states | Direct read sites / addresses | Direct write sites / addresses | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Graphics BIOS call sites | Indirect JMPs | Bank-select sites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 28076 / 28076 | 0 / — | 0 / — | 83 / 0 | 59 / 17 | 23 / 0 | $F012×35, $F018×3, $F01B×2, $F01E×1, $F027×5 | 0 | 0 |
| Bao Qing Tian (Bit Corp) (1994) | 101070 / 101070 | 0 / — | 0 / — | 154 / 4 | 102 / 4 | 215 / 0 | $F015×1 | 2 | 59 |
| Baseball (Bit Corp) (1991) | 25799 / 25799 | 0 / — | 0 / — | 109 / 0 | 159 / 212 | 29 / 0 | $F012×30, $F015×10, $F018×4, $F01B×4, $F01E×2, $F021×2, $F027×8 | 0 | 33 |
| Basketball (Bit Corp) (199X) | 15775 / 15775 | 0 / — | 1 / $0600 | 352 / 81 | 135 / 81 | 142 / 8 | $F015×2, $F018×1, $F01B×1 | 11 | 72 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 8742 / 8742 | 0 / — | 0 / — | 168 / 161 | 105 / 193 | 37 / 2 | $F012×18, $F015×5, $F01E×1, $F021×1 | 0 | 0 |
| Bomb Blaster (Bit Corp) (1990) | 8742 / 8742 | 0 / — | 0 / — | 168 / 161 | 105 / 193 | 37 / 2 | $F012×18, $F015×5, $F01E×1, $F021×1 | 0 | 0 |
| Boom (Bit Corp) (1991) | 7334 / 7334 | 0 / — | 0 / — | 210 / 12 | 234 / 12 | 36 / 0 | $F012×28 | 3 | 0 |
| Box Forum (Bit Corp) (1991) | 6256 / 6256 | 0 / — | 0 / — | 156 / 0 | 102 / 0 | 47 / 0 | $F012×23, $F015×3, $F018×1, $F01B×1, $F027×24 | 0 | 0 |
| Brick Blaster (Bit Corp) (1990) | 6276 / 6276 | 0 / — | 0 / — | 72 / 65 | 73 / 65 | 15 / 0 | $F012×9, $F015×5, $F018×1, $F01B×1, $F021×1, $F027×12 | 0 | 0 |
| Cosmic Fighter (Bit Corp) (1990) | 17418 / 17418 | 0 / — | 0 / — | 11 / 0 | 18 / 0 | 17 / 0 | $F012×12, $F015×3, $F018×3, $F01B×8, $F027×3 | 0 | 0 |
| Cube Up (Bit Corp) (1990) | 27739 / 27739 | 0 / — | 0 / — | 82 / 0 | 56 / 0 | 23 / 0 | $F012×31, $F018×2, $F01B×2, $F01E×1, $F027×5 | 0 | 0 |
| Devil Castle (Bit Corp) (1991) | 11628 / 11628 | 0 / — | 0 / — | 211 / 200 | 162 / 200 | 62 / 0 | $F012×19, $F015×6, $F018×4, $F01B×4, $F01E×3, $F021×3, $F027×29 | 0 | 0 |
| Dino Ball (Bit Corp) (1991) | 20882 / 20882 | 0 / — | 0 / — | 26 / 0 | 21 / 0 | 35 / 0 | $F012×30, $F015×21, $F018×1, $F01B×1, $F027×2 | 0 | 0 |
| Dino Bibo (Bit Corp) (1991) | 13599 / 13599 | 0 / — | 0 / — | 374 / 41 | 229 / 113 | 31 / 2 | $F012×42, $F015×14, $F027×1 | 0 | 0 |
| Dinosaur Park (Phinnex) (1993) | 6740 / 6755 | 0 / — | 0 / — | 156 / 81 | 47 / 81 | 71 / 8 | $F015×10 | 0 | 29 |
| Enchanted Bricks (Bit Corp) (1990) | 6133 / 6133 | 0 / — | 0 / — | 68 / 65 | 70 / 65 | 15 / 0 | $F012×7, $F015×3, $F018×1, $F01B×1, $F027×16 | 0 | 0 |
| Famous 7 (UMC) (1993) | 27828 / 27843 | 2 / $0700, $12AC | 1 / $0700 | 255 / 56 | 214 / 56 | 98 / 2 | $F012×33, $F015×47, $F01E×1, $F021×1 | 0 | 58 |
| Fantasy Travel (UMC) (1993) | 27717 / 27717 | 0 / — | 0 / — | 461 / 209 | 425 / 243 | 97 / 2 | $F012×10, $F015×2, $F018×1, $F01B×4, $F021×2 | 2 | 150 |
| Fist of Thunder (Bit Corp) (1991) | 65951 / 65951 | 0 / — | 0 / — | 329 / 35 | 223 / 0 | 44 / 2 | $F012×17, $F015×8 | 0 | 19 |
| Flipuzzle (Bit Corp) (1991) | 40220 / 40220 | 0 / — | 0 / — | 84 / 0 | 46 / 113 | 42 / 7 | $F012×32, $F015×3, $F027×4 | 0 | 0 |
| Flying Goblin (Bit Corp) (1991) | 19993 / 19999 | 0 / — | 0 / — | 428 / 58 | 305 / 58 | 50 / 1 | $F012×34, $F015×50, $F018×5, $F01B×5 | 0 | 31 |
| Fortress of Fierceness (World) | 5929 / 5929 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | $F012×6, $F015×2 | 2 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 16515 / 16515 | 0 / — | 0 / — | 33 / 219 | 23 / 219 | 59 / 0 | $F012×36, $F015×27, $F01E×3, $F021×3, $F027×3 | 0 | 39 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 15789 / 15789 | 0 / — | 0 / — | 322 / 216 | 237 / 216 | 153 / 0 | $F012×5, $F01E×4, $F021×1 | 8 | 65 |
| Galaxy Invaders (Bit Corp) (1990) | 15467 / 15467 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | $F012×21, $F015×5, $F018×3, $F01B×3, $F01E×1, $F021×1, $F027×13 | 0 | 0 |
| GP Race (Bit Corp) (1992) | 21804 / 21811 | 0 / — | 0 / — | 205 / 168 | 100 / 168 | 73 / 2 | $F015×3, $F018×5, $F01E×6, $F021×1, $F027×1 | 0 | 73 |
| Hot Hero (Bit Corp) (199X) | 25947 / 26188 | 2 / $070E, $1E8B | 1 / $1E8B | 610 / 617 | 286 / 617 | 445 / 14 | $F015×2, $F01E×4 | 1 | 95 |
| Incantational Couple (World) | 14853 / 14853 | 0 / — | 0 / — | 32 / 0 | 44 / 0 | 35 / 0 | $F012×14, $F015×13, $F01B×2, $F021×4, $F027×5 | 0 | 0 |
| Insect War (UMC) (1995) | 14010 / 14010 | 0 / — | 0 / — | 304 / 216 | 233 / 216 | 153 / 0 | $F012×5, $F01E×4, $F021×1 | 8 | 57 |
| Jewelriss (Bit Corp) (1990) | 36107 / 36107 | 0 / — | 0 / — | 81 / 0 | 45 / 113 | 31 / 2 | $F012×15, $F015×22, $F018×2, $F01B×2, $F027×1 | 0 | 0 |
| Kiki Inland (World) | 6796 / 6796 | 0 / — | 0 / — | 182 / 179 | 94 / 179 | 65 / 0 | $F012×6, $F015×4 | 3 | 36 |
| Kill Shot (Bit Corp) (1991) | 11932 / 11932 | 0 / — | 0 / — | 138 / 161 | 149 / 193 | 62 / 3 | $F012×19, $F015×11, $F018×3, $F01B×3, $F027×45 | 2 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 13139 / 13139 | 0 / — | 0 / — | 14 / 0 | 14 / 0 | 24 / 0 | $F012×9, $F015×1, $F018×4, $F01B×4, $F027×5 | 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 18411 / 18411 | 0 / — | 0 / — | 312 / 247 | 163 / 247 | 113 / 2 | $F012×8, $F015×9, $F018×3, $F01B×3, $F01E×2, $F021×2, $F027×4 | 8 | 46 |
| Magic Jigsaw (Bit Corp) (1991) | 8189 / 8189 | 0 / — | 0 / — | 415 / 0 | 314 / 0 | 57 / 0 | $F012×44, $F015×8, $F018×1, $F01B×1, $F027×7 | 0 | 0 |
| Marauder (Bit Corp) (1991) | 6482 / 6482 | 0 / — | 0 / — | 159 / 161 | 126 / 193 | 54 / 3 | $F012×18, $F015×8, $F027×9 | 0 | 0 |
| Mars Voyage (Bit Corp) (1991) | 18931 / 18937 | 0 / — | 0 / — | 525 / 231 | 434 / 231 | 59 / 1 | $F012×12, $F015×14, $F018×1, $F01B×1, $F01E×2, $F021×2, $F027×12 | 0 | 62 |
| Mighty Boxer (World) | 13605 / 13615 | 0 / — | 0 / — | 139 / 207 | 68 / 207 | 51 / 1 | $F012×42, $F015×30, $F018×47, $F01B×1, $F01E×11, $F027×1 | 0 | 70 |
| Mighty Tank (Bit Corp) (1990) | 12166 / 12167 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | $F012×7, $F018×6, $F01B×5, $F027×16 | 0 | 0 |
| Mini Golf (Bit Corp) (1990) | 15073 / 15073 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | $F012×14, $F015×6, $F018×20, $F01B×20, $F01E×1, $F021×1, $F027×8 | 0 | 0 |
| Money Maze (Bit Corp) (1990) | 90182 / 90182 | 0 / — | 0 / — | 263 / 0 | 199 / 0 | 33 / 0 | $F012×4, $F015×2, $F01E×1, $F021×1, $F027×16 | 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 5816 / 5816 | 0 / — | 0 / — | 170 / 0 | 129 / 0 | 32 / 0 | $F012×9, $F015×2, $F018×1, $F01B×1, $F027×5 | 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 9721 / 9721 | 0 / — | 0 / — | 90 / 0 | 53 / 0 | 41 / 0 | $F012×39, $F015×3, $F027×3 | 6 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 7746 / 7746 | 0 / — | 0 / — | 282 / 0 | 258 / 0 | 44 / 0 | $F012×14, $F015×2, $F018×1, $F027×18 | 0 | 0 |
| One Million Whys (UMC) (1993) | 26114 / 26163 | 1 / $1004 | 1 / $1004 | 140 / 424 | 68 / 168 | 119 / 6 | $F015×11, $F018×15, $F01E×21, $F021×2 | 1 | 45 |
| Pharaoh Revenger (Bit Corp) (1991) | 8489 / 8490 | 0 / — | 0 / — | 120 / 225 | 169 / 217 | 86 / 1 | $F012×8, $F015×5, $F027×3 | 0 | 0 |
| Pipemania (Bit Corp) (1991) | 9541 / 9541 | 0 / — | 0 / — | 78 / 0 | 50 / 0 | 42 / 0 | $F012×25, $F015×2, $F018×1, $F01B×1, $F01E×3, $F021×3, $F027×16 | 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 12594 / 12594 | 0 / — | 0 / — | 318 / 98 | 205 / 98 | 64 / 0 | — | 3 | 34 |
| QuizFighter (UMC) (1993) | 15968 / 15992 | 0 / — | 0 / — | 290 / 440 | 107 / 184 | 134 / 1 | $F015×8, $F018×6, $F01B×7, $F01E×6, $F021×3 | 2 | 35 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 19849 / 19849 | 0 / — | 0 / — | 231 / 91 | 97 / 91 | 134 / 0 | $F015×24, $F018×2, $F01E×11 | 4 | 55 |
| Robin Hood (Phinnex) (1994) | 18005 / 18013 | 0 / — | 0 / — | 222 / 113 | 98 / 113 | 120 / 8 | $F015×15, $F01E×1 | 0 | 38 |
| Snowman Legend (Bit Corp) (1991) | 14140 / 14140 | 0 / — | 0 / — | 315 / 232 | 194 / 232 | 54 / 2 | $F012×7, $F015×6, $F027×24 | 0 | 0 |
| Tennis (Bit Corp) (1991) | 18660 / 18661 | 0 / — | 0 / — | 194 / 122 | 78 / 122 | 49 / 3 | $F012×2, $F018×1, $F01B×1 | 1 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 7497 / 7516 | 0 / — | 0 / — | 272 / 217 | 94 / 111 | 146 / 0 | — | 2 | 28 |
| Time Warrior (Bit Corp) (1990) | 12976 / 12976 | 0 / — | 0 / — | 28 / 0 | 35 / 0 | 23 / 0 | $F012×11, $F015×13, $F018×8, $F01B×1, $F01E×3, $F021×2, $F027×23 | 0 | 0 |
| Tornado (Bit Corp) (1991) | 10866 / 10866 | 0 / — | 0 / — | 357 / 212 | 306 / 212 | 29 / 3 | $F012×14, $F015×8, $F018×2, $F01B×1 | 0 | 0 |
| Tough Guy (UMC) (1993) | 25013 / 25013 | 0 / — | 0 / — | 212 / 228 | 222 / 228 | 95 / 2 | $F012×17, $F015×2, $F018×1, $F01B×1, $F01E×2, $F021×2, $F027×1 | 2 | 84 |
| Treasure Hunter (Bit Corp) (1990) | 8012 / 8012 | 0 / — | 0 / — | 238 / 0 | 124 / 0 | 42 / 0 | $F012×10, $F015×2, $F018×1, $F01B×1, $F027×7 | 0 | 0 |
| Vindicators (Bit Corp) (1990) | 12548 / 12549 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | $F012×7, $F015×1, $F018×6, $F01B×5, $F027×16 | 0 | 0 |
| Volcano Panic (Bit Corp) (1991) | 42440 / 42440 | 0 / — | 0 / — | 155 / 0 | 225 / 0 | 58 / 0 | $F012×10, $F015×8, $F01E×16, $F021×58, $F027×32 | 0 | 124 |
| Witty Apee (Bit Corp) (1990) | 9812 / 9812 | 0 / — | 0 / — | 190 / 0 | 118 / 0 | 45 / 5 | $F012×6, $F015×2, $F018×1, $F01B×1, $F027×12 | 0 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 30531 / 30552 | 0 / — | 0 / — | 823 / 0 | 368 / 113 | 59 / 13 | $F012×13, $F015×9, $F027×11 | 0 | 49 |

## Corpus union

- Direct read addresses observed: 5 / 7168: $0700, $070E, $1004, $12AC, $1E8B
- Direct write addresses observed: 4 / 7168: $0600, $0700, $1004, $1E8B
- Indexed read candidate addresses: 1144 / 7168.
- Indexed write candidate addresses: 632 / 7168.
- Addresses without a reached direct or indexed candidate: 6020 / 7168: $04F7-$0503, $0604-$06FF, $0701-$070D, $070F-$0F1D, $101E-$12AB, $12AD-$1C3E, $1D3F-$1E8A, $1E8C-$1F7E
  This excludes indirect targets, BIOS effects and paths the walk does not reach; it is not a safety result.
- Reachable graphics-service call sites: $F012=905, $F015=488, $F018=168, $F01B=99, $F01E=112, $F021=98, $F027=426
- Indirect data sites with a finite target set for every walked state: 263 / 4328. Resolution currently covers `($00),Y`
  with both pointer bytes known; unknown Y expands to all 256 offsets. Other targets remain unknown.
- Fully resolved indirect sites whose target sets include selected addresses: 0.

## Structural candidates from banked nested pointer tables

The analyzer recognized a bank table, a ROM pointer table and a subsequent pointer-table
dereference leading to an indirect read. It enumerated selector bytes, even table offsets
and all 256 final Y offsets, retaining correlated bank choices. These are structural candidates, not
proof that the selector, offset, bank, or complete call path occurs at runtime. Intervening
calls and other writes are not modeled, so this evidence does not close unknown targets.

Selected structural candidate addresses: 7168 / 7168: $0400-$1FFF.

| Game | Initializer PC | Caller PC | Pointer lookup PC | Read PC | Selected possible addresses | Example selector / bank / source / table / offset / base / Y / address |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Bao Qing Tian (Bit Corp) (1994) | $6DF4 | $6C97 | $6CB0 | $6CC7 | $0400-$1FFF | $60 / 6 / $A00C / $B780 / $018 / $0400 / $00 / $0400 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | $6F04 | $6DF1 | $6E0A | $6E21 | $0400-$1FFF | $A3 / 2 / $A004 / $A2B0 / $008 / $0400 / $00 / $0400 |
| Insect War (UMC) (1995) | $6D1F | $6C05 | $6C1E | $6C3A | $0400-$1FFF | $92 / 2 / $7860 / $A507 / $00A / $0400 / $00 / $0400 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | $6DFC | $6C8F | $6CA8 | $6CBF | $0400-$1FFF | $48 / 10 / $A040 / $CA13 / $028 / $0C01 / $00 / $0C01 |
| The Golden Pyramid (Bit Corp) (199X) | $7849 | $76C9 | $76E2 | $76F9 | $0400-$1FFF | $7F / 9 / $8C9D / $A978 / $176 / $0400 / $00 / $0400 |

## Runtime-observed accesses to selected addresses

These are supplied emulator observations, including dummy bus cycles where marked.
They establish accesses for the recorded runs; absence of an event does not rule out
other paths, inputs, BIOSes, pre-entry activity, or physical-hardware differences.
Cartridges are matched to listings by basename, not by a content fingerprint.

Observed read addresses: 28: $0C01-$0C1C.
Observed write addresses: 0: —.

Observed addresses absent from the direct/indexed candidate union: 28: $0C01-$0C1C.
These addresses have observed bus activity and should not be reclaimed without handling it.
Observed non-dummy reads also found by a structural chain at the same PC: 28: $0C01-$0C1C.
Addresses without a direct/indexed candidate or supplied observation: 5992 / 7168: $04F7-$0503, $0604-$06FF, $0701-$070D, $070F-$0C00, $0C1D-$0F1D, $101E-$12AB, $12AD-$1C3E, $1D3F-$1E8A, $1E8C-$1F7E.
Structural candidates, unresolved indirect accesses, BIOS effects, and unvisited paths still apply.

| Game | BIOS label | Post-entry frames | Inputs | First frame | CPU PC | Address | Access | Dummy | Count |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- | ---: | ---: |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C01 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C02 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C03 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C04 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C05 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C06 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C07 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C08 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C09 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0A | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0B | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0C | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0D | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0E | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0F | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C10 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C11 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C12 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C13 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C14 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C15 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C16 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C17 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C18 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C19 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1A | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1B | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1C | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C01 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C02 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C03 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C04 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C05 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C06 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C07 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C08 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C09 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0A | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0B | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0C | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0D | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0E | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0F | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C10 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C11 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C12 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C13 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C14 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C15 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C16 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C17 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C18 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C19 | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1A | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1B | read | 0 | 1 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1C | read | 0 | 1 |

## Indirect data target coverage

A resolved site has a finite target set for every visited state. An unresolved site may
still access selected addresses. These counts are per instruction site, not execution counts.

| Game | Read sites resolved / total | Write sites resolved / total | Resolved sites with selected targets |
| --- | ---: | ---: | ---: |
| 4-in-1 (Mini Golf, Cube-Up, Brick Blaster, and Vindicators) (Bit Corp) (1991) | 1 / 23 | 0 / 0 | 0 |
| Bao Qing Tian (Bit Corp) (1994) | 108 / 215 | 0 / 0 | 0 |
| Baseball (Bit Corp) (1991) | 0 / 29 | 0 / 0 | 0 |
| Basketball (Bit Corp) (199X) | 0 / 142 | 0 / 8 | 0 |
| Bomb Blaster (Alt) (Bit Corp) (1990) | 0 / 37 | 0 / 2 | 0 |
| Bomb Blaster (Bit Corp) (1990) | 0 / 37 | 0 / 2 | 0 |
| Boom (Bit Corp) (1991) | 0 / 36 | 0 / 0 | 0 |
| Box Forum (Bit Corp) (1991) | 4 / 47 | 0 / 0 | 0 |
| Brick Blaster (Bit Corp) (1990) | 0 / 15 | 0 / 0 | 0 |
| Cosmic Fighter (Bit Corp) (1990) | 1 / 17 | 0 / 0 | 0 |
| Cube Up (Bit Corp) (1990) | 1 / 23 | 0 / 0 | 0 |
| Devil Castle (Bit Corp) (1991) | 9 / 62 | 0 / 0 | 0 |
| Dino Ball (Bit Corp) (1991) | 0 / 35 | 0 / 0 | 0 |
| Dino Bibo (Bit Corp) (1991) | 5 / 31 | 0 / 2 | 0 |
| Dinosaur Park (Phinnex) (1993) | 0 / 71 | 0 / 8 | 0 |
| Enchanted Bricks (Bit Corp) (1990) | 0 / 15 | 0 / 0 | 0 |
| Famous 7 (UMC) (1993) | 1 / 98 | 0 / 2 | 0 |
| Fantasy Travel (UMC) (1993) | 0 / 97 | 0 / 2 | 0 |
| Fist of Thunder (Bit Corp) (1991) | 12 / 44 | 0 / 2 | 0 |
| Flipuzzle (Bit Corp) (1991) | 1 / 42 | 0 / 7 | 0 |
| Flying Goblin (Bit Corp) (1991) | 8 / 50 | 0 / 1 | 0 |
| Fortress of Fierceness (World) | 0 / 73 | 0 / 0 | 0 |
| Fortune 'n Luck (Bit Corp) (1992) | 0 / 59 | 0 / 0 | 0 |
| Further Adventures of Hannibal The Cat (Bit Corp) (1993) | 3 / 153 | 0 / 0 | 0 |
| Galaxy Invaders (Bit Corp) (1990) | 0 / 31 | 0 / 1 | 0 |
| GP Race (Bit Corp) (1992) | 1 / 73 | 0 / 2 | 0 |
| Hot Hero (Bit Corp) (199X) | 6 / 445 | 0 / 14 | 0 |
| Incantational Couple (World) | 0 / 35 | 0 / 0 | 0 |
| Insect War (UMC) (1995) | 3 / 153 | 0 / 0 | 0 |
| Jewelriss (Bit Corp) (1990) | 0 / 31 | 0 / 2 | 0 |
| Kiki Inland (World) | 0 / 65 | 0 / 0 | 0 |
| Kill Shot (Bit Corp) (1991) | 3 / 62 | 0 / 3 | 0 |
| Kung-Fu Fighter (Bit Corp) (1990) | 1 / 24 | 0 / 0 | 0 |
| Legend of Dragon Knight (Bit Corp) (1991) | 0 / 113 | 0 / 2 | 0 |
| Magic Jigsaw (Bit Corp) (1991) | 2 / 57 | 0 / 0 | 0 |
| Marauder (Bit Corp) (1991) | 0 / 54 | 0 / 3 | 0 |
| Mars Voyage (Bit Corp) (1991) | 8 / 59 | 0 / 1 | 0 |
| Mighty Boxer (World) | 8 / 51 | 0 / 1 | 0 |
| Mighty Tank (Bit Corp) (1990) | 1 / 19 | 0 / 2 | 0 |
| Mini Golf (Bit Corp) (1990) | 1 / 24 | 0 / 0 | 0 |
| Money Maze (Bit Corp) (1990) | 1 / 33 | 0 / 0 | 0 |
| Monster Pitfall (Bit Corp) (1990) | 1 / 32 | 0 / 0 | 0 |
| Myth of Asamia (Bit Corp) (1990) | 1 / 41 | 0 / 0 | 0 |
| Nightmare of Santa Claus (Bit Corp) (1991) | 0 / 44 | 0 / 0 | 0 |
| One Million Whys (UMC) (1993) | 0 / 119 | 0 / 6 | 0 |
| Pharaoh Revenger (Bit Corp) (1991) | 9 / 86 | 0 / 1 | 0 |
| Pipemania (Bit Corp) (1991) | 10 / 42 | 0 / 0 | 0 |
| Punk Boy (Bit Corp) (1992) | 0 / 64 | 0 / 0 | 0 |
| QuizFighter (UMC) (1993) | 1 / 134 | 0 / 1 | 0 |
| Riddle of the Ancient Tomb (Bit Corp) (1994) | 11 / 134 | 0 / 0 | 0 |
| Robin Hood (Phinnex) (1994) | 7 / 120 | 0 / 8 | 0 |
| Snowman Legend (Bit Corp) (1991) | 8 / 54 | 0 / 2 | 0 |
| Tennis (Bit Corp) (1991) | 0 / 49 | 0 / 3 | 0 |
| The Golden Pyramid (Bit Corp) (199X) | 14 / 146 | 0 / 0 | 0 |
| Time Warrior (Bit Corp) (1990) | 0 / 23 | 0 / 0 | 0 |
| Tornado (Bit Corp) (1991) | 0 / 29 | 0 / 3 | 0 |
| Tough Guy (UMC) (1993) | 0 / 95 | 0 / 2 | 0 |
| Treasure Hunter (Bit Corp) (1990) | 1 / 42 | 0 / 0 | 0 |
| Vindicators (Bit Corp) (1990) | 1 / 19 | 0 / 2 | 0 |
| Volcano Panic (Bit Corp) (1991) | 0 / 58 | 0 / 0 | 0 |
| Witty Apee (Bit Corp) (1990) | 1 / 45 | 0 / 5 | 0 |
| World Cup Soccer (Bit Corp) (199X) | 9 / 59 | 0 / 13 | 0 |

## Graphics service pointers

- Exact `$00-$01` graphics-service pointers resolved: 1587 call-site/pointer pairs
- Resolved `$00-$01` pointers targeting selected addresses: 0 pairs
  (requires exact immediate-byte flow into both `$00` and `$01`; unknown pointers are not counted).
- Resolved pointer targets by region: cartridge ROM=1421, mirrored RAM=0, canonical RAM=166, other=0
- `$F012` ROM descriptors resolved from their width byte: 642 call-site/pointer pairs
- Resolved `$F012` descriptor spans intersecting reachable code: 10

Indexed candidates cover 1144 read and 632 write addresses. Remaining uncertainty comes from unknown index
values, computed indirect targets, and mapper values that cannot be resolved statically.
These results still need runtime trace confirmation before any address can be considered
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

## Direct reference sites

The rows below record every reached instruction that directly names a selected address.
ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.

| Game | Access | Address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |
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
