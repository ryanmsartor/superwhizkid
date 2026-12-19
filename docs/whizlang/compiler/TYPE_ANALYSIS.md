# WhizLang type analysis

Run the initial type analysis with:

```sh
python3 src/whizlang/typecheck.py src/whizlang/lib/bios_calls.wl
```

The command parses and resolves names, prints an annotated syntax tree as JSON, and reports
warnings on standard error. It checks declaration initializers, assignments, return values,
function argument types, indexing, and basic arithmetic. Function calls select the best matching
same-arity overload; equal-ranked candidates produce an ambiguity error. String and character
literals select `str` and `c8` overloads respectively.

After overload selection, the analyzer rejects direct and indirect recursive call cycles, even in
unreachable code. Calls inside opaque assembly blocks cannot be checked by this pass.

The language reference does not yet define a complete conversion and overload ranking policy.
For this initial pass, exact types rank ahead of numeric conversions; numeric literals prefer the
smallest matching type that represents them, and incompatible compound types are errors. Matching
types of equal size can still be ambiguous. An 8-bit numeric value assigned to a 16-bit numeric
destination produces a warning and zero-extends the high byte, including for signed sources; the
syntax tree records this conversion. Assigning a 16-bit numeric value to an 8-bit destination is
an error. Same-width conversions such as `c8` to `u8`, and arithmetic combining different numeric
types, generate warnings. These are not a complete specification of conversion rules.

The analyzer rejects direct assignments and updates to constants, including their fields and
collection elements. It also tracks writes through collection, tile, and glyph parameters across WhizLang function
calls and rejects passing a constant or string literal to a function that may write through that
parameter. Calls hidden in assembly, numeric addresses, and other aliases are opaque to this check.

A non-void function must not have a path that falls through its end. The analysis recognizes
returns, exhaustive conditional branches, literal conditions, and `while true`; other loops are
conservatively assumed to be capable of exiting. It does not generally prove conditions or loop
iteration counts, so some valid programs may require an explicit return after a loop.

This pass does not perform general constant folding, validate all operators and conditions, check
selector encoding or string capacities, or generate code. Assembly remains opaque. The BIOS library currently produces a numeric conversion warning when assigning a `c8`
selector to the `u8` descriptor array.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
