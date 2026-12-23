# WhizLang name resolution

The first semantic pass resolves declarations and references in the parser's syntax tree:

```sh
python3 src/whizlang/semantic.py src/whizlang/lib/graphics.wl
```

The output is JSON with source locations, symbol identifiers on declarations and references, and
candidate symbol identifiers on calls. Names are case insensitive. The pass collects ordinary
variables globally, associates parameters with their function, and restricts loop iterators and
`temp` names to their blocks. Named bitfield members are resolved against their owner.
It reports duplicate declarations, duplicate function signatures (including type aliases), unknown
names and fields, and function calls with an unknown name or incompatible argument count.
In an array or string index, `len` denotes the prefix byte instead of a variable lookup.
Contextual accesses such as `lo`, `mid`, `hi`, `abs`, `sel`, `p0`, `p1`, `g0`, and `g1` are
resolved according to the indexed value's type; otherwise the same spelling can remain an
ordinary index-variable name.

This pass collects global declarations before resolving uses, including forward references. It
retains overloads with the requested argument count. The subsequent
[type checker](TYPE_ANALYSIS.md) ranks and selects candidates by argument type, including typed
literals. Name resolution does not analyze opaque assembly, allocate storage, or generate code.
Named bitfield members must be declared in the initializer; assigning an undeclared name is an
error rather than a declaration.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
