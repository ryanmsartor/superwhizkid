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

The language reference does not yet define a complete conversion and overload ranking policy.
For this initial pass, exact types rank ahead of numeric conversions; integer literals may match
any numeric type in range, and incompatible compound types are errors. Conversions between
numeric types and arithmetic combining different numeric types generate warnings. Integer
literals matching multiple overloads equally are ambiguous. These are provisional compiler
policies, not a complete specification of WhizLang's conversion rules.

This pass does not prove that every control path returns a value, validate fixed-point literal
ranges, perform constant folding, validate all operators and conditions, enforce constant
immutability, check selector encoding or string capacities, or generate code. Assembly remains
opaque. The BIOS library currently produces a numeric conversion warning when assigning a `c8`
selector to the `u8` descriptor array.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
