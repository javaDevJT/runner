# Completed step publication

The production [step context selector](../../outcome_rules/src/lib.rt) is checked against the [C# setter and flush rules](../step_scope/README.md). An ordinary step creates an `outputs` dictionary even if it wrote nothing. The status updates add `outcome` and then `conclusion`. Reusing an existing step updates its output table without changing the spelling of existing keys.

| Context name | Direct completion | Deferred flush with outputs | Deferred flush without outputs |
| --- | --- | --- | --- |
| Nonempty and outside the generated prefix | All three fields | All three fields | All three fields |
| Empty or beginning with `__` | No write | Only outputs | No write |

The [composition](src/lib.rt) connects the production decision to [ordered assignments](../step_dictionary/README.md) and [normalized results](../step_results/README.md). The result models cumulative writes on successful completion. It assumes the correct buffer, flush phase, supported result and non-null name. The empty byte slice stands for an empty name. It does not turn a null dictionary key into an empty string. A hidden status means no status write, preserving any previous fields.

Immediate commands can write before completion. This model imposes no global ordering between independent writers. The caller must supply their actual observed order.
