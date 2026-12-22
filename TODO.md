# To-do

- Further bios accuracy work
- Compact bios calls to make way for title artwork
- investigate crash (towards end of?) level 1 of bao qing tian w/ UMC bios - occurred while testing on RG Cube XX
- Explore hard clipping instead of soft clipping for audio output
- Explore adjustable audio distortion
- Finish auto flicker and auto palette mappings
- standalone emulator / debugger / dev tool - needs a UI next
- explore "widescreen hacks":
```
ratio   smallest    integer
-----------------------------
native  160x150
1:1     160x160     180x180
4:3     200x150     213x160
3:2     225x150     240x160
16:9    256x144     
```
- follow up on group1 absolute addressing mode optimization if I ever want to chase 0.2% speedup

## WhizLang ideas to revisit

- Explore transparent pooling of eligible standalone `b8` variables into compiler-owned bitfields.
  Keep byte-backed storage for parameters, returns, arrays, escaped/assembly-visible values, and
  interrupt-domain boundaries; otherwise reuse direct b1 load/store and combined-mask code generation.
- Extend automatic ROM banking beyond its conservative MVP: broaden safe inline-assembly and
  pointer-bearing BIOS proofs, increase the set of data eligible for bank-local placement, and
  refine smallest-size selection and overflow diagnostics for those new candidates. See
  [code generation](docs/whizlang/compiler/CODE_GENERATION.md) for the supported boundary and
  [banked ROM validation](docs/whizlang/compiler/BANKED_ROM_VALIDATION.md) for current coverage.
- Explore an explicit opt-in for optimizing inline assembly. Define which transformations and
  timing or layout changes the author accepts, while keeping inline assembly opaque by default.
- Investigate reserving selector `$00` as an all-zero tile in graphics banks. Consider F027's
  default background behavior, F018's transparent selector, and the ROM and RAM cost of reserving
  a slot; VRAM maps would still need initialization.
- Consider sharing ROM storage for identical address-taken constants, and possibly reusing matching
  byte sequences within other ROM data. Decide whether constant addresses may compare equal and
  preserve explicit font placements.
- Consider allowing new named bitfield members to be declared after the initial declaration.
- Revisit explicit conversions of literals, function results, and other expressions if useful.
- Consider supporting whole-collection initialization and assignment from parameters when their
  capacity can be established safely.
- Refine the conservative banked-build stack budget with measured service-specific and BIOS-specific
  maxima as they become available. The initial compiler estimate already covers foreground calls,
  handlers, a BIOS budget, and an NMI interrupting an IRQ.

