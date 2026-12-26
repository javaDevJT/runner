# Cancellation after the worker starts

The first wait selects the worker, renewal task or cancellation. A worker win takes its [translated return code and crash route](../crash_capture/README.md). A renewal win fixes Abandoned. Cancellation fixes Canceled. A later process exit cannot replace either of those two results.

The stop frame has an empty body. The listener selects ordinary cancellation, user shutdown or operating system shutdown. A worker that sees its job task already complete discards the frame. If sending the stop frame fails, the listener requests a process kill immediately and awaits the worker. It catches an operation cancellation from that await. Other faults propagate. After a successful send or successful recovery from a failed send it still observes a second race.

| Observed race | Listener behavior |
| --- | --- |
| Still pending | Keep waiting. Direct cancellation does not install a deadline. |
| Process first | Continue without another await of the worker. |
| Watchdog first | Request a kill, await the worker and attempt recovery of paged logs. |

Only the last branch enters paging recovery. It requires existing files and an initialized legacy job server to read the timeline. Independently, a pre-event legacy plan uses the listener's finish PATCH. A fault leaving the protected region still attempts the local job-completed notification. A wait in progress has not reached that finally block.

The trace takes a translated worker code only for an initial worker win with a completed await. For the other two triggers, `sent` covers the stop frame and `joined` describes the task when it is explicitly awaited. The second race is an observation if reached. Its order, any tie resolution and whether the timer was armed must come from the observed execution. The total functions admit arbitrary combinations of these inputs, including combinations no real trace may exhibit. The cancellation count tracks calls, even if both sites cancel the same token.

The final projection assumes that the renewal join, file enumeration,
server initialization and local cleanup succeed. Its legacy result
is the intended request, independent of transport retries. See the
[renewal join](../lease_join/README.md) for exceptions after log recovery
and [completion](../completion/README.md) for recovery after the first
timeline read.
