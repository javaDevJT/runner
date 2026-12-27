# Starting a dispatch

The listener waits for the first renewal signal, the renewal task or cancellation. It then rechecks whether the renewal task has stopped, even when another task originally woke the wait. That check wins over cancellation and returns Abandoned. Cancellation in the remaining branch stops and awaits renewal and calls the completion helper with Canceled. The helper only issues a legacy finish request on plans predating the job-completed event.

The initial frame uses the listener channel timeout. A canceled send requests process termination, waits for the process, catches only cancellation from that join and stops renewal before returning Failed. It does not call the completion helper or send a started notification. A non-cancellation exception from the send bypasses that recovery. `Launch` means the initial write completed. The worker can still reject the frame and startup notification can itself fail.

The optional run-once wrapper sets its completion source in a finally block. If the dispatch throws before the assignment, the wrapper signals its initial Succeeded value and the task itself still faults. The signaling rule models the attempted write to that source, assuming this is its first writer.

These are control decisions. The inputs observe successful process creation, task and channel outcomes and successful cleanup where the result depends on it. A pending task remains pending. A call to a completion helper does not establish delivery.
