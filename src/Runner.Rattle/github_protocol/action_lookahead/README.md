# Batched action lookups before recursion

For a batch-enabled job, the current level enters `ResolveNewActionsAsync` only if it has repository actions. The preview before descending to the child groups uses a different condition. Any child is enough, even when the filtered repository list is empty. Calling the helper does not by itself generate an HTTP request or a resolution telemetry event. The [ordinary batch planner](../resolution_policy/README.md) then decides whether anything needs resolving.

The preview and every subsequent group share an ordinal dictionary. Each returned key replaces the value under that spelling. The [merge proof](proofs/Lib.antt) shows that reading two successive sequences has the same effect on a chosen key as reading their concatenation.

For a single well-formed child, a key already in the shared map avoids a lookup. An omitted key can prompt another lookup in the child group. If the key is still absent after that operation succeeds, preparation fails before checking any local watermark. A known key still goes through the [download decision](../resolution_events/README.md). The model takes filtered records after parent repository substitution, successful service returns, exact key equality observations and the watermark observation. It cannot promise that GitHub supplies each requested key.
