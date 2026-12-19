# WhizLang name resolution

The first semantic pass resolves declarations and references in the parser's syntax tree:

```sh
python3 src/whizlang/semantic.py src/whizlang/lib/bios_calls.wl
```

The output is JSON with source locations, symbol identifiers on declarations and references, and
candidate symbol identifiers on calls. Names are case insensitive. The pass collects ordinary
variables globally, associates parameters with their function, and restricts loop iterators and
`temp` names to their blocks. Named bitfield members are resolved against their owner.
It reports duplicate declarations, duplicate function signatures (including type aliases), unknown
names and fields, and function calls with an unknown name or incompatible argument count.
In an array or string index, `len` denotes the prefix byte instead of a variable lookup. The
contextual indexes `lo` and `hi` select bytes on 16-bit values; on arrays they remain ordinary
index-variable names.

This pass collects global declarations before resolving uses, including forward references. It
retains all overloads with the requested argument count; selecting an overload by argument type is
future work. It does not analyze names inside opaque assembly, determine types, check storage
allocation, or generate code. Named bitfield members must currently be declared in the initializer;
the documented operation that introduces a new bit through assignment is not yet resolved.

Copyright (c) 2026 Ry. SPDX-License-Identifier: GPL-2.0-or-later.
