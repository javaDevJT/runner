# Compact job tokens and mapping insertion

[Payload](../payload/README.md) specifies the upstream JSON converters.
Here the exported contracts use those same converter results to check
`syntax_rules` for every byte tag. Context tag 4 is a number. Template tag
4 is an insertion. Context tags 2 and 5 both reach an object in the worker.
The model retains the original tag to distinguish their comparison modes.
This does not establish the comparer used by every runtime dictionary.
The environment check only decides whether the **value type** is exportable.
[Capabilities](../capabilities/README.md) handles the key allowlist.

The insertion directive may expand only as a mapping key. Elsewhere C#
records a diagnostic and converts the token to its literal representation.
A deferred key remains unevaluated. A nested mapping or a basic expression
that yields a mapping contributes only its pairs. The parent consumes the
operand exactly once. A thrown expression and a non-mapping result are
distinct errors. `Splice(n)` counts pairs before duplicate rejection or
schema validation. `Empty` emits none.

`accept` takes one comparison per earlier key, in the destination map's
ordinal case-insensitive comparison domain. It checks the same duplicate
decision after insertion as before it. C# skips a duplicate's value.
The proof assumes normalized comparisons and expression results. It covers
the routing rules, leaving concrete JSON parsing, Unicode comparison,
expression interpretation, diagnostic rendering and recursive map traversal
to their own implementation checks.
