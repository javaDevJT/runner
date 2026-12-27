# Completing a template mapping

Use `finish` with the root definition, the fresh literal property names in encounter order, and the expression flag from [mapping dispatch](../template_mapping/README.md). A root can narrow to a single candidate even if the first definition was a union. The original route is fixed before the first property. Only the set of surviving candidates changes.

For a named map with several surviving definitions, the one-of error takes priority even if an expression key was present. `suggest` identifies names that occur in exactly one surviving definition. The SDK sorts those names when building a localized message. Message collation and formatting are host behavior.

With one surviving definition and no expression key, visit [each declared property](../template_properties/README.md) in order and apply `missing` to comparisons against the literal names. The five required declarations under these roots cover composite run and shell, composite uses, and the snapshot image name in both workflow schemas. For instance, a composite step with only `name` is ambiguous, while one containing `run` and no `shell` selects the run arm and reports the missing shell. A key expression suppresses this last check.
