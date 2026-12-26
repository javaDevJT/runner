# Reserved expression words and property lookup

Names are ASCII letters or underscores followed by ASCII letters,
underscores, digits or hyphens. This check scans the whole candidate
using the [single-byte predicate](../expression_calls/README.md).
An empty name or a non-ASCII code point cannot pass that predicate.

The reader checks for a preceding dot before reserved words.
`github.true` therefore contains a property named `true`. At the
start of an expression, `true` is a literal, while `True` enters name
resolution. The next non-whitespace character is an observation. It
does not form part of the name or consume a call delimiter.

The returned [token tag](../lex_order/README.md) precedes predecessor,
nesting, context and arity checks.
