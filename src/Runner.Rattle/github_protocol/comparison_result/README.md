# Comparing two expression values

First determine the [coerced kinds](../comparison_coercion/README.md).
A mixed pair left over after this step is unordered. For two values of
the same resulting kind, select the corresponding comparison.

| Kind | Comparison |
| --- | --- |
| Null | Always equal |
| Boolean | False precedes true |
| Number | [Numeric comparison](../comparison_number/README.md) including NaN |
| String | Ordinal, ignoring case |
| Array or object | [Reference identity](../comparison_identity/README.md) |

The [operator](../comparison_operator/README.md) receives the resulting
relation. The proofs use arbitrary numeric observations to show that
objects only depend on their identity and that a pair of strings can
stay unequal even when both would represent the same numeric value.

The host supplies consistent ordinal-ignore-case equality and order
observations, the numeric observations described in the number proof,
and the identity attached to each collection. This contract concerns
the comparison path after both operands evaluate successfully.
