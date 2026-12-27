# Worker queue shutdown

The worker holds a queue reference. Its wrapper tests that reference,
then clears it in a finally block. A second cleanup from the outer
finally therefore cannot repeat an attempted shutdown. Inside the
queue, a false processing flag produces a trace message saying the
operation is a no-op. The method still signals the queue and attempts
the join.

The ordered trace ends at the first observed exception. The join
waits for all four consumer tasks. After the join, the processing flag
clears before the worker drains the live console, Actions file queue,
Results file queue and timelines. It disposes the job client first
and the Results client second. A client failure can prevent later
cleanup. Server-side and swallowed per-item failures are represented
only when an exception escapes a stage.

The [main timeline history](../timeline_trace/README.md) determines
whether disposal may start. An incomplete history leaves the result
open. A terminal failed update with pending output variables can
suppress both disposals. The legacy caller propagates a shutdown
failure to its job result handler. Run Service completion and the
worker's outer finally suppress it. A failed wait or drain contributes
no queue telemetry to either worker packet.

These are C# worker expectations. Queue operations, failure observations
and successful handoff of the resulting telemetry collection are the
boundary. This model does not assume that native reporting uses the
same asynchronous queues.
