# Which operands can affect a call

The production selectors run after name recognition. Their contract concerns calls with valid argument counts. A false `second` for `case` or `format` means the general argument loop leaves that argument to a specialized evaluator. A later decision can still demand it.

| Function | Condition for evaluating a supplied second operand |
| --- | --- |
| `contains` | The first value is primitive or a nonempty array |
| `startsWith` and `endsWith` | The first value is primitive |
| `join` | The first value is an array with at least two elements |
| `case` | The first predicate is Boolean true |
| `format` | The first placeholder for index zero is reached after the template has been validated |

Numbers, strings, Boolean values and null are primitive here. The array length is zero for anything other than an array. These selectors concern successful first argument evaluation. Additional host checks can fail before later arguments, including a workspace or option error in `hashFiles`.

`choose` follows pairs of observed predicate results and opaque value references. Only Boolean predicates are valid. A true result chooses its companion, and an exhausted sequence of false results chooses the default. An earlier selection or error survives any suffix. The proof covers all finite lists and any split between pairs. It does not execute the arguments or prove that the host has avoided side effects while collecting them.
