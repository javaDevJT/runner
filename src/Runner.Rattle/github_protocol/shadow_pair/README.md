# Concrete spelling collisions in compact context pairs

A proof using [expression comparison keys](../json_member/README.md)
connects spelling to the [lookup model](../shadow_probe/README.md)
for a two-entry dictionary. The table shows a query for the second name.

| Names in order | Context kind | First read | Repeated read on that object |
| --- | --- | --- | --- |
| `x`, `X` | Ordinary | Construction error | First value |
| `x`, `X` | Exact | Second value | Second value |
| `x`, `x` | Either | Construction error | First value |

A repeat after failure assumes the exception was caught and no one
modified the object. Empty strings are valid keys. A null key is a
different case in [index construction](../shadow_index/README.md).
Exact names use encoded byte equality for valid strings. The ordinary
bridge uses ASCII case folding. The abstract model
accepts independently resolved .NET equivalence classes for other names.
