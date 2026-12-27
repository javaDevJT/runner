# Precedence and fixed operand counts

The logical reader distinguishes the single `!` from the prefix of
`!=`. The former associates right to left and takes one operand.
The latter is a left-associative comparison with equality precedence.
Malformed logical spellings receive neither a rank nor an operand count.

The kind codes come from [token adjacency](../lex_order/README.md).
The lead character supplied to the binary rank table must come from
a recognized spelling. The composed logical decision obtains that
spelling from [the operator reader](../lex_operator/README.md) itself.
Group and argument delimiters stay on the operator stack according to
their own rules. A function's arity is checked on the closing call.
