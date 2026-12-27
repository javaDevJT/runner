# Renewal, cancellation and dispatch

The [contract map](sources.tsv) uses the pinned `JobDispatcher.cs`. A decoded
job determines which lease is renewed. The worker receives the job only after
the first successful renewal, subject to the separate cancellation and lost-lease
checks. The [loop invariant](proofs/Invariants.antt) relates each suffix to the
initial trace. [Induction](proofs/Lib.antt) proves a positive answer implies a
grant in the input, for all finite lengths and both protocols.

| Renewal | Binding |
| --- | --- |
| Run Service | Use the job's system connection and credential. POST `renewjob` with `planId` and `jobId`. |
| Pool | PATCH the request location with pool, request ID and `lockToken` equal to Guid.Empty. Body carries RequestId and nullable LockedUntil. Send `X-VSS-OrchestrationId` only for a nonempty claim. Prefer `orch_id`, then `orchid`. |

A grant resets the error count and schedules the next renewal in 60 seconds.
On the first pool grant the dispatcher [checks for a changed reserved-agent
name](../renew_name/README.md). A pool grant after errors restores its
60-second connection timeout. A missing job,
explicit cancellation or legacy token expiration stops the loop. These events
occur **after** the inner request retry filter in [jobs](../jobs/README.md).

Before the first grant there are five extra attempts with jitter in [1, 10)
seconds. After a grant VSS may schedule a retry until five minutes after
`LockedUntil`. The first five consecutive delays are in [5, 15) seconds and
subsequent delays in [15, 30). Refresh the VSS request connection at a
30-second timeout before each retry. Do not clip a chosen delay to the
remaining time. Observe cancellation separately.

**Baseline fault.** In the pinned Run Service overload, line 750 initializes
`request` to null and line 760 stores the reply only in `renewResponse`.
The post-grant generic exception handler at line 810 dereferences
`request.LockedUntil.Value`. The transition records `NoLockTime`, keeping
this behavior distinct from a known expired lease or a scheduled retry.
A total model can describe the fault without dereferencing a null value.
Changing that policy requires an explicit review of the expected behavior.

## Handoff

Dispatcher status becomes busy before waiting for a previous dispatch. A new
Run Service job or shutdown cancels and joins an unfinished worker. VSS first
gets the prior agent request. Missing, final, still-running and lookup-failed
states have separate outcomes. The 45-second bound applies only to cancellation
of a request already carrying a server result. During normal cancellation
the worker gets at least 45 seconds before forced termination, reserving the
last 15 seconds. The channel timeout defaults to 30 seconds and caps at 300.

After startup a lost renewal abandons the job, while a cancellation request
cancels it. Host and OS shutdown use distinct worker messages. The listener
stops renewal, joins or kills the worker, attempts recovery of unfinished VSS
logs on forced termination and calls the selected completion path. Channel
send timeout during startup stops both worker and renewal and returns failure.
`JobCompleted` notification and idle status are cleanup actions. The proof
models decision inputs, so host process scheduling and actual IPC remain
outside it.
