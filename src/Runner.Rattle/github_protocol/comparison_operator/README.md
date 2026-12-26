# Equality, strict order and inclusive order

The [token mapping](../lex_nodes/README.md) identifies which of the
six binary comparisons to use. A unary negation is a separate node.
Both inclusive operators first try equality.

| Relationship | == | != | < | <= | > | >= |
| --- | --- | --- | --- | --- | --- | --- |
| Unordered | false | true | false | false | false | false |
| Equal | true | false | false | true | false | true |
| Less | false | true | true | true | false | false |
| Greater | false | true | false | false | true | true |

Unordered includes a numeric NaN, distinct collections and incompatible
kinds left after coercion. The [reference proof](../comparison_identity/README.md)
passes equal collections to the second row. In particular,
`github <= github` is true. It would be wrong to implement `<=` as
the negation of `>` for two different objects.
