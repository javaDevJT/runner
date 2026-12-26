# When a job becomes visible

A successful lease or completion response says little about the intermediate
records a user can see. This model follows one fresh job from
`JobRunner.RunAsync` into `JobServerQueue` and the Results step endpoint.
[Each decision](sources.tsv) cites the pinned C# lines that govern it.

## Startup and completion

1. Validate the request and connect. On the first queue start, the plan and
   timeline must exist. The root record uses the job ID on the main timeline.
   Its pending and in-progress snapshots precede the work-directory check.
2. Failure to create or execute in the work directory records a job error and
   completes the job as failed. No setup child exists yet.
3. Once initialization reaches `JobExtension`, the runner creates **Set up job**
   with a fresh task ID, a job parent and telemetry type `runner`, action
   `setup_job`. A caught setup exception is cancellation only when both its
   type and the job cancellation token agree. The setup finally block
   completes the task before control returns to the job.
4. A setup failure bypasses finalization. With normal step execution
   **Complete job** runs before job completion. When the steps runner throws,
   the catch awaits job completion before its finally block calls finalization.

The input flags describe checkpoints reached by the original caller. The model
assumes intervening local operations returned normally. It does not infer a
filesystem outcome, a network response or successful serialization from them.

## Notification and delivery

The job-state notification tests for a pending update whose ID is the job ID
and whose state has a value. Actions timeline failure buffers the batch for
retry. A Results failure is caught separately and still permits the signal.
Results-only dispatch can therefore signal even without a ready Results
client. If `GenerateIdTokenUrl` is nonempty, the worker waits for that signal
or one second, whichever arrives first.

The model calls [reporting](../reporting/README.md) for transport selection and
numeric status normalization and [completion](../completion/README.md) for
step and job publication. Embedded initialization suppresses the pending
snapshot. Explicit start and completion still enqueue records. An embedded
task contributes a final step result.

## Results requests

Only exact `Task` records participate. LINQ groups them by nullable parent ID in
first occurrence order. Each request carries the plan ID and that parent ID.
An absent parent produces an empty job identifier. The signed 32-bit change
counter starts at one and increments once per enumerated group, before the
send is awaited. Failure can leave the remaining groups unenumerated.

GUIDs are supplied in their canonical string representation. Group membership
and notification inputs are evaluated on the merged records. The model
covers ordering, omission and the request projections. Collection allocation,
scheduling and server acceptance remain outside these pure functions.
