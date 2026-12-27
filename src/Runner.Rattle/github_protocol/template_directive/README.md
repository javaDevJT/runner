# The insert directive

This model starts with a trimmed template expression. Supply its first
six characters (or the shorter whole), the following UTF-16 unit if any,
and the parameter count reported by the reader. All six characters in
the directive are ASCII, so any earlier non-ASCII character suffices to
disqualify this prefix. A Unicode space counts as a boundary.

The parser admits only lowercase `insert` without parameters. A recognized
directive with parameters fails immediately. Ordinary identifiers such as
`inserted` go through ordinary expression validation. A directive must
occupy the entire scalar, including the positions of the delimiters.
The end index is just after the closing pair and cannot exceed size in
the source. The original test for trailing text is a strict less-than.

`Some(true)` selects a directive, `Some(false)` a basic expression and
`None` a validation error. The error path may retain the original token
for further diagnostics. This is distinct from the later evaluation of
a [mapping insertion](../template_expansion/README.md).
