# Function arity and error order

The parser checks argument counts when closing the call. It checks the minimum, then the maximum, and only then checks whether `case` has an even argument count. For example, 2 and 256 fail for different range reasons. A count of 254 reaches the parity check. The [production selector](../../syntax_rules/src/lib.rt) groups the two range errors. The proof recovers which one applies.

| Function in an ordinary step | Permitted argument count |
| --- | --- |
| `always`, `cancelled`, `failure`, `success` | 0 |
| `case` | Odd, 3 through 255 |
| `contains`, `startsWith`, `endsWith` | 2 |
| `format`, `hashFiles` | 1 through 255 |
| `join` | 1 or 2 |
| `fromJson`, `toJson` | 1 |

`check` also includes the [syntax-only and missing-extension paths](../expression_calls/README.md). Known SDK functions still have their limits in syntax-only mode. In ordinary parsing an unknown identifier fails at lookup before arguments can be attached.

`ordered` takes checks in parser event order. Known calls close from the inside out. A failure at an earlier event wins. `phase` uses those ordinary step events to place length, parameter and depth checks ahead of evaluation, even for skipped operands. The event list abstracts lexical and operator errors. The proof does not derive it from expression text.
