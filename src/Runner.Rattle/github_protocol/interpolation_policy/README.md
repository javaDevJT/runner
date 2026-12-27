# Linking the worker's generated expression budget

The worker walks Unicode scalars. The SDK counts UTF-16 units. The
three escaped characters are ASCII, so none can coincide with a
surrogate. A supplementary scalar accounts for two ordinary units.
The checks connect both traversals to
[the same set of replacements](../interpolation_literal/README.md).

The runtime slot selector is checked against the independent
[argument and length bounds](../interpolation_slot/README.md) for all
native count values. `current` includes the outer syntax and preceding
literal text. A final literal is still charged after the last slot. One
remaining unit fits a regular ASCII letter but cannot fit an escaped
brace. The parser, UTF-16 counter and expression conversion are separate
operations.
