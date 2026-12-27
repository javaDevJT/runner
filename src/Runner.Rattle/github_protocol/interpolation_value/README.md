# String defaults with and without literal text

Given a mapping in `github.event`, an action's string default
`${{ github.event }}` hands the mapping to a scalar schema and fails.
In `x=${{ github.event }}` the loader generates a format call. The
formatter converts the mapping to the kind label `Object`, producing
`x=Object`. No property values go into that label. An array produces
`Array` by the same rule.

On a successful scalar path the caller supplies the rendered number
or original string and its matching UTF-16 width. Numeric token
formatting and the newer evaluator differ for
[negative zero](../expression_decimal/README.md). The byte-list
specification checks the returned UTF-8 spelling, while the width
model supplies UTF-16 lengths to [format](../format_render/README.md).

The budget example charges 30 bytes for the literal `x=`, then 38 for
`Object`. A null evaluates to empty and adds nothing. A failed argument
evaluation still fails. Job fields accepting actual collections have
different schemas and do not use this string-only decision.
