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

Scratch values were conservatively widened to unknown for 16 game(s) after the
per-game abstract-state budget was reached; these games retain broader index candidates.

The BIOS pointer summary follows exact values stored in `$00-$01` at reached
calls to pointer-taking graphics services. It does not model secondary pointers such as the
second `$F015` source at `$02-$03`. A resolved pointer identifies only an input start;
service-readable envelopes are never treated as exclusive data blocks. Optional annotated
listings label modeled `$F012` descriptors and `$F015` first-plane source starts.

| Game | Decoded instruction states / visited abstract states | Direct read sites / addresses | Direct write sites / addresses | Indexed read sites / candidates | Indexed write sites / candidates | Indirect reads / writes | Indirect JMPs | Bank-select sites |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4-in-1 | 28076 / 28076 | 0 / — | 0 / — | 83 / 0 | 59 / 17 | 23 / 0 | 0 | 0 |
| Bao Qing Tian | 101070 / 101070 | 0 / — | 0 / — | 154 / 4 | 102 / 4 | 215 / 0 | 2 | 59 |
| Baseball | 25799 / 25799 | 0 / — | 0 / — | 109 / 0 | 159 / 212 | 29 / 0 | 0 | 33 |
| Basketball | 15775 / 15775 | 0 / — | 1 / $0600 | 352 / 81 | 135 / 81 | 142 / 8 | 11 | 72 |
| Bomb Blaster (Alt) | 8809 / 8809 | 0 / — | 0 / — | 168 / 161 | 105 / 193 | 37 / 2 | 0 | 0 |
| Bomb Blaster | 8809 / 8809 | 0 / — | 0 / — | 168 / 161 | 105 / 193 | 37 / 2 | 0 | 0 |
| Boom | 7334 / 7334 | 0 / — | 0 / — | 210 / 12 | 234 / 12 | 36 / 0 | 3 | 0 |
| Box Forum | 6256 / 6256 | 0 / — | 0 / — | 156 / 0 | 102 / 0 | 47 / 0 | 0 | 0 |
| Brick Blaster | 6276 / 6276 | 0 / — | 0 / — | 72 / 65 | 73 / 65 | 15 / 0 | 0 | 0 |
| Cosmic Fighter | 17418 / 17418 | 0 / — | 0 / — | 11 / 0 | 18 / 0 | 17 / 0 | 0 | 0 |
| Cube Up | 27739 / 27739 | 0 / — | 0 / — | 82 / 0 | 56 / 0 | 23 / 0 | 0 | 0 |
| Devil Castle | 11628 / 11628 | 0 / — | 0 / — | 211 / 200 | 162 / 200 | 62 / 0 | 0 | 0 |
| Dino Ball | 20882 / 20882 | 0 / — | 0 / — | 26 / 0 | 21 / 0 | 35 / 0 | 0 | 0 |
| Dino Bibo | 13599 / 13599 | 0 / — | 0 / — | 374 / 41 | 229 / 113 | 31 / 2 | 0 | 0 |
| Dinosaur Park | 6740 / 6755 | 0 / — | 0 / — | 156 / 81 | 47 / 81 | 71 / 8 | 0 | 29 |
| Enchanted Bricks | 6133 / 6133 | 0 / — | 0 / — | 68 / 65 | 70 / 65 | 15 / 0 | 0 | 0 |
| Famous 7 | 27818 / 27829 | 2 / $0700, $12AC | 1 / $0700 | 255 / 56 | 214 / 56 | 98 / 2 | 0 | 57 |
| Fantasy Travel | 27885 / 27885 | 0 / — | 0 / — | 461 / 209 | 425 / 243 | 97 / 2 | 2 | 150 |
| Fist of Thunder | 64475 / 64475 | 0 / — | 0 / — | 329 / 35 | 223 / 0 | 44 / 2 | 0 | 19 |
| Flipuzzle | 40220 / 40220 | 0 / — | 0 / — | 84 / 0 | 46 / 113 | 42 / 7 | 0 | 0 |
| Flying Goblin | 19993 / 19999 | 0 / — | 0 / — | 428 / 58 | 305 / 58 | 50 / 1 | 0 | 31 |
| Fortress of Fierceness | 5929 / 5929 | 0 / — | 0 / — | 201 / 124 | 90 / 124 | 73 / 0 | 2 | 0 |
| Fortune 'n Luck | 16515 / 16515 | 0 / — | 0 / — | 33 / 219 | 23 / 219 | 59 / 0 | 0 | 39 |
| Further Adventures of Hannibal The Cat | 15757 / 15757 | 0 / — | 0 / — | 322 / 216 | 237 / 216 | 153 / 0 | 8 | 65 |
| Galaxy Invaders | 15467 / 15467 | 0 / — | 0 / — | 8 / 0 | 34 / 0 | 31 / 1 | 0 | 0 |
| GP Race | 21840 / 21847 | 0 / — | 0 / — | 205 / 168 | 100 / 168 | 73 / 2 | 0 | 72 |
| Hot Hero | 25996 / 26207 | 2 / $070E, $1E8B | 1 / $1E8B | 610 / 617 | 286 / 617 | 445 / 14 | 1 | 94 |
| Incantational Couple | 14853 / 14853 | 0 / — | 0 / — | 32 / 0 | 44 / 0 | 35 / 0 | 0 | 0 |
| Insect War | 13978 / 13978 | 0 / — | 0 / — | 304 / 216 | 233 / 216 | 153 / 0 | 8 | 57 |
| Jewelriss | 36107 / 36107 | 0 / — | 0 / — | 81 / 0 | 45 / 113 | 31 / 2 | 0 | 0 |
| Kiki Inland | 6796 / 6796 | 0 / — | 0 / — | 182 / 179 | 94 / 179 | 65 / 0 | 3 | 36 |
| Kill Shot | 12074 / 12074 | 0 / — | 0 / — | 138 / 161 | 149 / 193 | 62 / 3 | 2 | 0 |
| Kung-Fu Fighter | 13139 / 13139 | 0 / — | 0 / — | 14 / 0 | 14 / 0 | 24 / 0 | 0 | 0 |
| Legend of Dragon Knight | 18411 / 18411 | 0 / — | 0 / — | 312 / 247 | 163 / 247 | 113 / 2 | 8 | 46 |
| Magic Jigsaw | 8189 / 8189 | 0 / — | 0 / — | 415 / 0 | 314 / 0 | 57 / 0 | 0 | 0 |
| Marauder | 6497 / 6497 | 0 / — | 0 / — | 159 / 161 | 126 / 193 | 54 / 3 | 0 | 0 |
| Mars Voyage | 18931 / 18937 | 0 / — | 0 / — | 525 / 231 | 434 / 231 | 59 / 1 | 0 | 62 |
| Mighty Boxer | 13605 / 13615 | 0 / — | 0 / — | 139 / 207 | 68 / 207 | 51 / 1 | 0 | 70 |
| Mighty Tank | 12166 / 12167 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Mini Golf | 15073 / 15073 | 0 / — | 0 / — | 8 / 0 | 20 / 0 | 24 / 0 | 0 | 0 |
| Money Maze | 90182 / 90182 | 0 / — | 0 / — | 263 / 0 | 199 / 0 | 33 / 0 | 0 | 0 |
| Monster Pitfall | 5816 / 5816 | 0 / — | 0 / — | 170 / 0 | 129 / 0 | 32 / 0 | 0 | 0 |
| Myth of Asamia | 9721 / 9721 | 0 / — | 0 / — | 90 / 0 | 53 / 0 | 41 / 0 | 6 | 0 |
| Nightmare of Santa Claus | 7746 / 7746 | 0 / — | 0 / — | 282 / 0 | 258 / 0 | 44 / 0 | 0 | 0 |
| One Million Whys | 23087 / 23087 | 0 / — | 0 / — | 130 / 168 | 63 / 168 | 98 / 6 | 1 | 39 |
| Pharaoh Revenger | 8339 / 8340 | 0 / — | 0 / — | 120 / 225 | 169 / 217 | 86 / 1 | 0 | 0 |
| Pipemania | 9541 / 9541 | 0 / — | 0 / — | 78 / 0 | 50 / 0 | 42 / 0 | 0 | 0 |
| Punk Boy | 12594 / 12594 | 0 / — | 0 / — | 318 / 98 | 205 / 98 | 64 / 0 | 3 | 34 |
| QuizFighter | 15973 / 15973 | 0 / — | 0 / — | 285 / 184 | 104 / 184 | 132 / 1 | 2 | 34 |
| Riddle of the Ancient Tomb | 126526 / 126526 | 0 / — | 0 / — | 231 / 91 | 97 / 91 | 134 / 0 | 4 | 55 |
| Robin Hood | 18005 / 18013 | 0 / — | 0 / — | 222 / 113 | 98 / 113 | 120 / 8 | 0 | 38 |
| Snowman Legend | 14140 / 14140 | 0 / — | 0 / — | 315 / 232 | 194 / 232 | 54 / 2 | 0 | 0 |
| Tennis | 18686 / 18687 | 0 / — | 0 / — | 194 / 122 | 78 / 122 | 49 / 3 | 1 | 0 |
| The Golden Pyramid | 7497 / 7516 | 0 / — | 0 / — | 272 / 217 | 94 / 111 | 146 / 0 | 2 | 28 |
| Time Warrior | 12976 / 12976 | 0 / — | 0 / — | 28 / 0 | 35 / 0 | 23 / 0 | 0 | 0 |
| Tornado | 10993 / 10993 | 0 / — | 0 / — | 357 / 212 | 306 / 212 | 29 / 3 | 0 | 0 |
| Tough Guy | 25193 / 25193 | 0 / — | 0 / — | 212 / 228 | 222 / 228 | 95 / 2 | 2 | 84 |
| Treasure Hunter | 8012 / 8012 | 0 / — | 0 / — | 238 / 0 | 124 / 0 | 42 / 0 | 0 | 0 |
| Vindicators | 12548 / 12549 | 0 / — | 0 / — | 32 / 0 | 18 / 0 | 19 / 2 | 0 | 0 |
| Volcano Panic | 42440 / 42440 | 0 / — | 0 / — | 155 / 0 | 225 / 0 | 58 / 0 | 0 | 124 |
| Witty Apee | 9812 / 9812 | 0 / — | 0 / — | 190 / 0 | 118 / 0 | 45 / 5 | 0 | 0 |
| World Cup Soccer | 30531 / 30552 | 0 / — | 0 / — | 823 / 0 | 368 / 113 | 59 / 13 | 0 | 49 |

## Conditional mapper-loop exclusions

These recognized loops cannot write a mapper register under their reached entry states,
even if the stores modify the pointer through RAM mirrors. The walk is repeated without
those forks. This assumes the modeled loop entries and uninterrupted execution; missed
indirect control flow, interrupts, and other unmodeled effects remain limitations.

| Game | Bank | Entry | Store | Iterations | Entry pointers |
| --- | ---: | ---: | ---: | ---: | --- |
| Famous 7 | 2 | $D506 | $D50E | 8 | $0308, $0330 |
| GP Race | 0 | $963A | $9642 | 8 | $0368, $03A8 |
| One Million Whys | 7 | $A43A | $A442 | 8 | $0368, $03A0 |
| QuizFighter | 11 | $A431 | $A439 | 8 | $0378, $03B0 |

## Corpus union

- Direct read addresses observed: 4 / 7168: $0700, $070E, $12AC, $1E8B
- Direct write addresses observed: 3 / 7168: $0600, $0700, $1E8B
- Indexed read candidate addresses: 632 / 7168.
- Indexed write candidate addresses: 632 / 7168.
- Addresses without a reached direct or indexed candidate: 6531 / 7168: $04F7-$05FF, $0601-$06FF, $0701-$070D, $070F-$0F1D, $101E-$12AB, $12AD-$1E8A, $1E8C-$1F7E
  This excludes indirect targets, BIOS effects and paths the walk does not reach; it is not a safety result.
- Indirect data sites with a finite target set for every walked state: 260 / 4305. Resolution covers known `($00),Y` pointers
  and certified copy loops, including pointer changes through mirrors. Other targets remain unknown.
- Fully resolved indirect sites whose target sets include selected addresses: 4.

## Structural candidates from banked nested pointer tables

The analyzer recognized a bank table, a ROM pointer table and a subsequent pointer-table
dereference leading to an indirect read. It enumerated selector bytes, even table offsets
and all 256 final Y offsets, retaining correlated bank choices. These are structural candidates, not
proof that the selector, offset, bank, or complete call path occurs at runtime. Intervening
calls and other writes are not modeled, so this evidence does not close unknown targets.

Selected structural candidate addresses: 7168 / 7168: $0400-$1FFF.

| Game | Initializer PC | Caller PC | Pointer lookup PC | Read PC | Selected possible addresses | Example selector / bank / source / table / offset / base / Y / address |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Bao Qing Tian | $6DF4 | $6C97 | $6CB0 | $6CC7 | $0400-$1FFF | $60 / 6 / $A00C / $B780 / $018 / $0400 / $00 / $0400 |
| Further Adventures of Hannibal The Cat | $6F04 | $6DF1 | $6E0A | $6E21 | $0400-$1FFF | $A3 / 2 / $A004 / $A2B0 / $008 / $0400 / $00 / $0400 |
| Insect War | $6D1F | $6C05 | $6C1E | $6C3A | $0400-$1FFF | $92 / 2 / $7860 / $A507 / $00A / $0400 / $00 / $0400 |
| Riddle of the Ancient Tomb | $6DFC | $6C8F | $6CA8 | $6CBF | $0400-$1FFF | $48 / 10 / $A040 / $CA13 / $028 / $0C01 / $00 / $0C01 |
| The Golden Pyramid | $7849 | $76C9 | $76E2 | $76F9 | $0400-$1FFF | $7F / 9 / $8C9D / $A978 / $176 / $0400 / $00 / $0400 |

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
Addresses without a direct/indexed candidate or supplied observation: 6503 / 7168: $04F7-$05FF, $0601-$06FF, $0701-$070D, $070F-$0C00, $0C1D-$0F1D, $101E-$12AB, $12AD-$1E8A, $1E8C-$1F7E.
Structural candidates, unresolved indirect accesses, BIOS effects, and unvisited paths still apply.

| Game | BIOS label | Post-entry frames | Inputs | First frame | CPU PC | Address | Access | Dummy | Count |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- | ---: | ---: |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C01 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C02 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C03 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C04 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C05 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C06 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C07 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C08 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C09 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0A | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0B | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0C | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0D | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0E | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0F | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C10 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C11 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C12 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C13 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C14 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C15 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C16 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C17 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C18 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C19 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1A | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1B | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_umc.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1C | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C01 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C02 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C03 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C04 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C05 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C06 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C07 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C08 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C09 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0A | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0B | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0C | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 133 | $6CBF | $0C0D | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0E | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C0F | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C10 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C11 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C12 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C13 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C14 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C15 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C16 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C17 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C18 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C19 | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1A | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1B | read | 0 | 1 |
| Riddle of the Ancient Tomb | gamate_bios_bit.bin | 1000 | 120:16:10,300:16:10,500:16:10 | 134 | $6CBF | $0C1C | read | 0 | 1 |

## Indirect data target coverage

A resolved site has a finite target set for every visited state. An unresolved site may
still access selected addresses. These counts are per instruction site, not execution counts.

| Game | Read sites resolved / total | Write sites resolved / total | Resolved sites with selected targets |
| --- | ---: | ---: | ---: |
| 4-in-1 | 1 / 23 | 0 / 0 | 0 |
| Bao Qing Tian | 108 / 215 | 0 / 0 | 0 |
| Baseball | 0 / 29 | 0 / 0 | 0 |
| Basketball | 0 / 142 | 0 / 8 | 0 |
| Bomb Blaster (Alt) | 0 / 37 | 0 / 2 | 0 |
| Bomb Blaster | 0 / 37 | 0 / 2 | 0 |
| Boom | 0 / 36 | 0 / 0 | 0 |
| Box Forum | 4 / 47 | 0 / 0 | 0 |
| Brick Blaster | 0 / 15 | 0 / 0 | 0 |
| Cosmic Fighter | 1 / 17 | 0 / 0 | 0 |
| Cube Up | 1 / 23 | 0 / 0 | 0 |
| Devil Castle | 9 / 62 | 0 / 0 | 0 |
| Dino Ball | 0 / 35 | 0 / 0 | 0 |
| Dino Bibo | 5 / 31 | 0 / 2 | 0 |
| Dinosaur Park | 0 / 71 | 0 / 8 | 0 |
| Enchanted Bricks | 0 / 15 | 0 / 0 | 0 |
| Famous 7 | 1 / 98 | 1 / 2 | 1 |
| Fantasy Travel | 0 / 97 | 0 / 2 | 0 |
| Fist of Thunder | 12 / 44 | 0 / 2 | 0 |
| Flipuzzle | 1 / 42 | 0 / 7 | 0 |
| Flying Goblin | 8 / 50 | 0 / 1 | 0 |
| Fortress of Fierceness | 0 / 73 | 0 / 0 | 0 |
| Fortune 'n Luck | 0 / 59 | 0 / 0 | 0 |
| Further Adventures of Hannibal The Cat | 2 / 153 | 0 / 0 | 0 |
| Galaxy Invaders | 0 / 31 | 0 / 1 | 0 |
| GP Race | 1 / 73 | 1 / 2 | 1 |
| Hot Hero | 6 / 445 | 1 / 14 | 0 |
| Incantational Couple | 0 / 35 | 0 / 0 | 0 |
| Insect War | 2 / 153 | 0 / 0 | 0 |
| Jewelriss | 0 / 31 | 0 / 2 | 0 |
| Kiki Inland | 0 / 65 | 0 / 0 | 0 |
| Kill Shot | 3 / 62 | 0 / 3 | 0 |
| Kung-Fu Fighter | 1 / 24 | 0 / 0 | 0 |
| Legend of Dragon Knight | 0 / 113 | 0 / 2 | 0 |
| Magic Jigsaw | 2 / 57 | 0 / 0 | 0 |
| Marauder | 0 / 54 | 0 / 3 | 0 |
| Mars Voyage | 8 / 59 | 0 / 1 | 0 |
| Mighty Boxer | 8 / 51 | 0 / 1 | 0 |
| Mighty Tank | 1 / 19 | 0 / 2 | 0 |
| Mini Golf | 1 / 24 | 0 / 0 | 0 |
| Money Maze | 1 / 33 | 0 / 0 | 0 |
| Monster Pitfall | 1 / 32 | 0 / 0 | 0 |
| Myth of Asamia | 1 / 41 | 0 / 0 | 0 |
| Nightmare of Santa Claus | 0 / 44 | 0 / 0 | 0 |
| One Million Whys | 0 / 98 | 1 / 6 | 1 |
| Pharaoh Revenger | 3 / 86 | 0 / 1 | 0 |
| Pipemania | 10 / 42 | 0 / 0 | 0 |
| Punk Boy | 0 / 64 | 0 / 0 | 0 |
| QuizFighter | 1 / 132 | 1 / 1 | 1 |
| Riddle of the Ancient Tomb | 11 / 134 | 0 / 0 | 0 |
| Robin Hood | 7 / 120 | 0 / 8 | 0 |
| Snowman Legend | 8 / 54 | 0 / 2 | 0 |
| Tennis | 0 / 49 | 0 / 3 | 0 |
| The Golden Pyramid | 14 / 146 | 0 / 0 | 0 |
| Time Warrior | 0 / 23 | 0 / 0 | 0 |
| Tornado | 0 / 29 | 0 / 3 | 0 |
| Tough Guy | 0 / 95 | 0 / 2 | 0 |
| Treasure Hunter | 1 / 42 | 0 / 0 | 0 |
| Vindicators | 1 / 19 | 0 / 2 | 0 |
| Volcano Panic | 0 / 58 | 0 / 0 | 0 |
| Witty Apee | 1 / 45 | 0 / 5 | 0 |
| World Cup Soccer | 9 / 59 | 0 / 13 | 0 |

### Resolved indirect sites with selected possible targets

These are conservative possible targets, not confirmed executions. Loop-derived ranges
include arbitrary starting Y and written bytes and assume the modeled uninterrupted entry.

| Game | Bank | CPU PC | Access | Possible selected addresses |
| --- | ---: | ---: | --- | --- |
| Famous 7 | 2 | $D50E | write | $0400-$04FE; pages $05-$1F: offsets $02-$08 |
| GP Race | 0 | $9642 | write | $0400-$04A7; pages $05-$1F: offsets $02-$08 |
| One Million Whys | 7 | $A442 | write | $0400-$049F; pages $05-$1F: offsets $02-$08 |
| QuizFighter | 11 | $A439 | write | $0400-$04AF; pages $05-$1F: offsets $02-$08 |

## Graphics service pointers

- Exact `$00-$01` graphics-service pointers resolved: 1587 call-site/pointer pairs
- Resolved `$00-$01` pointers targeting selected addresses: 0 pairs
  (requires exact immediate-byte flow into both `$00` and `$01`; unknown pointers are not counted).
- Resolved pointer targets by region: cartridge ROM=1421, mirrored RAM=0, canonical RAM=166, other=0
- `$F012` ROM descriptors resolved from their width byte: 642 call-site/pointer pairs
- Resolved `$F012` descriptor spans intersecting reachable code: 2

Indexed candidates cover 632 read and 632 write addresses. Remaining uncertainty comes from unknown index
values, computed indirect targets, and mapper values that cannot be resolved statically.
These results still need runtime trace confirmation before any address can be considered
available for special use.

## `$F012` descriptor spans that also contain reachable code

For each resolved ROM pointer, the first byte gives the tile count. Selector offsets are
eight-bit values added to the full pointer, so the address can cross a page or mapping window.
Width zero reads 256 selectors and rereads the width byte. The table shows only spans with
at least one byte also decoded
on a reached code path; it demonstrates why a service-readable span cannot be blanket-ruled
out as data. It does not prove runtime execution order or exclude other kinds of overlap.

| Game | Call ROM bank | Call CPU PC | Descriptor ROM bank | Pointer | Width | Reached code bytes in descriptor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Pharaoh Revenger | 1 | $B3DD | 1 | $B804 | 5 | 3 |
| Pharaoh Revenger | 1 | $B81B | 1 | $B804 | 5 | 3 |

## Direct reference sites

The rows below record every reached instruction that directly names a selected address.
ROM offsets are physical offsets in the dump; CPU PCs are the address used by the walked path.

| Game | Access | Address | ROM bank | ROM offset | CPU PC | Opcode | Decoded instruction | First incoming edge |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Basketball | write | $0600 | 7 | $01C1EE | $A1EE | $8D | `STA $0600` | $A1EB (fall-through) |
| Famous 7 | read | $12AC | 3 | $00C046 | $A046 | $2D | `AND $12AC` | $A043 (fall-through) |
| Famous 7 | read | $0700 | 2 | $0082E5 | $A2E5 | $0E | `ASL $0700` | $A2E3 (bank-select write) |
| Famous 7 | write | $0700 | 2 | $0082E5 | $A2E5 | $0E | `ASL $0700` | $A2E3 (bank-select write) |
| Hot Hero | read | $070E | 2 | $00833C | $A33C | $0D | `ORA $070E` | $A33A (bank-select write) |
| Hot Hero | read | $1E8B | 14 | $03B52A | $D52A | $CE | `DEC $1E8B` | $D528 (fall-through) |
| Hot Hero | write | $1E8B | 14 | $03B52A | $D52A | $CE | `DEC $1E8B` | $D528 (fall-through) |
