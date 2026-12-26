# Hook replies and production decisions

The [production predicates](../../container_rules/src/lib.rt) select accepted replies, retained state and publishable service rows. Their contracts here use the independent [hook lifecycle](../hook_execution/README.md) and [ordered side effects](../hook_context/README.md) as the reference.

The reply check begins after handler success, decoding and any required file deletion. Missing and null replies have the same acceptance outcome. Prepare requires a reply even for services alone. A job container also requires an `isAlpine` value, which can be false. Cleanup ignores a supplied replacement state.

After a valid prepare response, a saved state remains available to cleanup even when context projection fails. A null context suppresses all assignments. Each service binds to its declared alias at the same index. The loop proves both the length of the assignable prefix and whether all returned rows succeed. The first bad row ends publication. Unused trailing declarations are legal.

An observation such as “ports present” assumes a successfully decoded dictionary. The model separates a missing dictionary from a decoding failure. It describes the C# assignment prefix before a failure. The Linux caller can discard a partially built result when it reports an error. JSON conversion, external commands, filesystem ordering and the caller's eventual use of cleanup state remain integration obligations.
