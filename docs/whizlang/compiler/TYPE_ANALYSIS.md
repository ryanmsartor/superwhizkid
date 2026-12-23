# WhizLang type checking

Run the integrated type checker with:

```sh
python3 src/whizlang/typecheck.py src/whizlang/lib/graphics.wl
```

The command parses and resolves names, prints an annotated syntax tree as JSON, and reports
warnings on standard error. It checks declaration initializers, assignments, return values,
function argument types, indexing, and basic arithmetic. Function calls select the best matching
same-arity overload; equal-ranked candidates produce an ambiguity error. String and character
literals select `str` and `c8` overloads respectively.

After overload selection, the analyzer rejects direct and indirect recursive call cycles, even in
unreachable code. Calls inside opaque assembly blocks cannot be checked by this pass.

Exact types rank ahead of numeric conversions. Untyped numeric literals prefer the smallest
matching type that represents them, while typed literals retain their declared type. Matching
types of equal size can still be ambiguous. Incompatible compound types are errors. The
[type-conversion reference](../reference/TYPE_CONVERSIONS.md) is the maintained conversion
specification.

The analyzer rejects direct assignments and updates to constants, including their fields and
collection elements. It also tracks writes through collection, tile, and glyph parameters across WhizLang function
calls and rejects passing a constant or string literal to a function that may write through that
parameter. Calls hidden in assembly, numeric addresses, and other aliases are opaque to this check.

A non-void function must not have a path that falls through its end. The analysis recognizes
returns, exhaustive conditional branches, literal conditions, and `while true`; other loops are
conservatively assumed to be capable of exiting. It does not generally prove conditions or loop
iteration counts, so some valid programs may require an explicit return after a loop.

The checker validates operators, conditions, collection bounds that can be proven at compile time,
selector encoding, declared capacities, interrupt restrictions, and supported code-generation
shapes. It does not interpret inline assembly or prove arbitrary runtime bounds. Constant folding
and generated-code optimization occur in later compiler stages.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
