# SDK exception names

The [normalizer](src/lib.rt) models the non-null `WrappedException.TypeName`
setter on UTF-8 input. It examines the whole value, including the assembly
suffix. The first family with a match wins in this order.

1. `Microsoft.VisualStudio`
2. `Microsoft.Azure.DevOps`
3. `Microsoft.TeamFoundation`

For the winning family, each nonoverlapping occurrence becomes `GitHub`.
The setter keeps only the text before the first comma and appends `, Sdk`.
A winning name without a comma fails during decoding. An input containing
none of the spellings stays unchanged, even when unqualified. The
[examples](proofs/Lib.antt) include two matches, a family found only in the
assembly suffix and repeated occurrences. Missing properties and JSON null
handling belong to the formatter. An explicit null passed to this setter
would fail before substring processing.

The SDK unwraps the inner error first. An exact [dictionary hit](../exception_keys/README.md)
sets the cached type even if the first constructor invocation fails.
Otherwise, a nonempty type name enables the initial case-insensitive CLR
lookup, then an exact legacy attribute lookup and finally the second CLR
lookup using the compatibility resolver. The cache stores the resulting
type when one is found.

A missing assembly version or major version through 14 permits the
resolver's first load attempt without specifying the assembly version.
A miss can fall through to a file beside the executing assembly. A newer
major goes straight to the latter check. These are ordering contracts on
observed lookup outcomes. They neither load code nor prescribe assembly
loading for the Rattle runner.
