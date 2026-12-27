# End of an expression and literal lookup

Unexpected symbols are rejected while scanning. All-whitespace input
leaves no last token and returns a null expression. If reductions are
pending, the parser rejects a trailing function, an incomplete operator
or any unclosed delimiter. A closing index, call or group can be the
last token. A wildcard is an operand.

The lookup proof composes [keyword classification](../lex_words/README.md)
with the [adjacency check](../lex_order/README.md). For isolated literals
and named values the derived test is independent of whether the suffix
uses a dot or a bracket. A completed group permits either. The expression
`True.foo` reaches name resolution while `true.foo` fails the lexical
check. Name resolution can still reject the first expression.

The trace theorems compose [delimiter tracking](../lex_nesting/README.md)
with the final check. A failed prefix such as a direct literal lookup
remains invalid for every suffix, including on the right of a short-circuit
operator. An open delimiter keeps the parser operator stack nonempty.
The other pending reductions are an input. Function availability and
arity, operand conversion and evaluation occur separately. For example
the tokens of an empty argument list satisfy this check even for a
function that requires arguments.
