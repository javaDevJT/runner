# Action metadata on the two completion routes

A task appends a Run Service step result independently of the legacy telemetry publication flag. It copies action, ref and type separately. An already published or untyped metric still allows the task result. Only null omits a property. A concrete empty string survives. There is no additional check against the conclusion in the worker's copy operation. A skipped step may have no metadata simply because its handlers never ran.

The plan event carries those values inside newly appended step telemetry rows. The action key is `action` there and `action_name` on the Run Service step result. The two remaining names are `ref` and `type` on both paths. A later publication call does not append another metric. The contract selects a **new** contribution and makes no claim that a previously published object was removed or copied.

[Base handler](../step_origin/README.md) values can remain after an early failure. A prepared script, for example, has type `run` before its command becomes available. [Specialized handlers](../step_handlers/README.md) can later overwrite individual fields. The gate applies to the final observed tuple. The specification describes upstream strings. Masking, nullable object construction and transport remain distinct runtime responsibilities.
