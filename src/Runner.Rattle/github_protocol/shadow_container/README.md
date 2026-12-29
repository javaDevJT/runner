# Job container result comparisons

The comparison stops at the first differing field.

1. Container presence
2. Image, options, entrypoint and command, in order
3. [Environment](../shadow_dictionary/README.md)
4. [Volumes and ports](../shadow_list/README.md), in that order
5. [Credentials](../shadow_scalar/README.md)

The header uses exact identities of optional strings. Later stages take
the three collection comparison results and credential presence and
equality bits. This separates the field order from the cost of checking
each collection. No environment or credential text is required.
An absent container has no observable fields.
