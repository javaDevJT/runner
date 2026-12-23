# Shutdown at a root worker step

There are two distinct observations. The root step callback publishes a job result and decides whether to cancel the running step. The dispatcher in its cancellation branch chooses a separate result for request completion. A failure in the callback's job context does not force the dispatcher to send a failure.

| Delivered frame while a callback is armed | Root job assignment | Condition retest | Step cancellation |
| --- | --- | --- | --- |
| Cancel request | Canceled | Yes | When false or throwing |
| Runner shutdown | Failed | No | Yes |
| Operating-system shutdown | Failed | No | Yes |
| Job already finished | Unchanged | No | No |

When cancellation precedes step setup, there is no callback. The original preserves a previously canceled result in that branch. Shutdown bypasses even an otherwise true initial condition. A failed retest logs the exception before requesting cancellation. The retest rule matches the [composite handler](../composite_cancellation/README.md). Root and composite status assignments differ.

The [frame delivery](../shutdown_delivery/README.md) and worker callback in `split` are assumed to have happened before the worker exits. The [dispatcher](../dispatch_watchdog/README.md) uses Canceled (3) or, when renewal was lost, Abandoned (5) if its cancellation branch reaches the completion call. A worker winning the race first, a failed join, later job result merges and actual service dispatch are outside this branch.
