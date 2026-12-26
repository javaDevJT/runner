# Which setup errors reach normal job completion

The location of a failure determines whether `JobRunner` calls `CompleteJobAsync` at all. The reference distinguishes path resolution, the work-directory try block, tool and temporary setup, and initialization of the job extension.

| Failure | Worker path | End-of-job temporary cleanup |
| --- | --- | --- |
| Resolve the work path | Propagate through the outer finally | No |
| Create or validate the work directory | Complete as failed without a setup child | No manager yet |
| Create the tool cache or recreate the temporary root | Propagate through the outer finally | No |
| Delete old temporary contents, then successfully recreate | Continue to the job extension | On completion |
| Initialize the extension | Complete as failed or canceled according to the catch filter | Yes |
| Execute steps | Complete as failed before extension finalization | Yes |

The [access test](../work_access/README.md), [temporary-directory phases](../scratch_lifecycle/README.md), [step closing order](../publication/README.md) and [job result](../job_telemetry/README.md) are joined here. A canceled job needs an actual cancellation exception in the extension catch. An unrelated exception still requests failure.

A missing worker completion is distinct from an old plan that suppresses its event despite a completed worker result. The listener may still perform crash repair. The proof describes paths inside the worker assuming successful earlier setup, normal returns from the completion and finalization helpers, and the observed results of filesystem operations. It makes no claim that a remote completion was accepted.
