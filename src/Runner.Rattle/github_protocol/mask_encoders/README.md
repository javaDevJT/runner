# Derived secret forms

The [host](sources.tsv) registers eleven encoders. The store runs each
on the original input and keeps nonempty results. The slot table records
registration order only. A set of encoders does not specify evaluation
order. [Replacement](../redaction/README.md) uses their registered
values along with the originals and regex matches.

The [production registration rule](../../command_rules/src/lib.rt) uses
two observations from the reference sets. A new nonempty spelling takes
one slot in the literal scan. A spelling first seen as an encoded form
keeps its slot when it becomes an original, and runs the encoders once.
Repeated originals add no work. The proof assumes exact membership and
a fixed set of encoders. The [runtime tests](../../src/action_commands.rt)
check the index, slot order and late registrations.

The [selection rules](src/lib.rt) keep UTF-8 byte positions distinct
from UTF-16 string positions. A Base64 shift consumes one or two bytes
only if a nonempty suffix would remain. Command-line and expression
escaping replace double and single quotes respectively. The JSON encoder
removes the serializer's surrounding quotes. Trimming a secret's own
double quotes requires more than eight UTF-16 units. Long URI inputs
are split at 65,519 units, shortening a segment if its final unit is
a high surrogate and more than one unit is available.

PowerShell can display fragments. If `&+` occurs, the first occurrence
wins. The prefix includes both characters. The suffix starts one unit
after those characters. Otherwise the **last** `&` ends the prefix
and the suffix starts immediately after it. The six-unit threshold
applies independently to each result.

| Original | Additional prefix | Additional suffix |
| --- | --- | --- |
| `abcd&+x123456` | `abcd&+` | `123456` |
| `a&bcd&123456` | `a&bcd&` | `123456` |
| `abc&+x12345` | None | None |

For `abcd&+😀12345` the first unit after `&+` is the high surrogate.
The C# suffix starts with the low surrogate, followed by five digits.
It qualifies at exactly six UTF-16 units. The [local adaptation](src/lib.rt)
includes the whole emoji for valid UTF-8. This widens the selected span
by one unit only when needed. With one digit fewer the original cutoff
rejects the suffix before this adjustment.

Positions use the observed .NET string searches. JSON rendering, XML
escaping, URI escaping, Base64 conversion and Unicode encoding remain
library operations. The interval and substitution contracts specify
their inputs or how their decoded results are used.
