# Main timeline retries across shutdown

This trace follows the main timeline across successive calls to the [per-pass decisions](../timeline_pass/README.md). The input supplies whether any other timeline caused a new detail registration. Each observation covers one scan of the registered IDs.

`fresh` and `buffered` each have three states. Absence means no records, false means records without variables, and true means at least one variable. Merging records overlays variables without deletion, so a retry with an earlier variable and a later record without variables still contains that variable. A successful update removes the entire saved batch.

| Earlier pass | Shutdown pass | Outcome |
| --- | --- | --- |
| Failed with a variable | No fresh main records | Finish with the unsent buffer. |
| Failed with a variable | Fresh records, second failure | Raise even if the fresh records had no variables. |
| Failed with a variable | Fresh records, success | Clear the buffer and finish. |
| Failed with a variable during shutdown and created a detail | No fresh main records on the rescan | Finish because the error list is local to the scan. |

A successful detail creation makes the next pass a shutdown rescan even if the next observation does not request shutdown again. Once the trace reaches a terminal outcome it consumes no further updates. The composition theorem allows any split of this pass history.

The inputs describe the outer try block after a successful queue scan and merge. `visit` connects that observation to the Actions and Results outcomes, including a failed warning callback. Exceptions in the merge itself and races in the shared Results counter are not derived here.
