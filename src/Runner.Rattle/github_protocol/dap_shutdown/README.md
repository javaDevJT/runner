# Debugger teardown

The worker sets the shutdown latch and disposes any job cancellation
registration before entering its cleanup try block. This ordering
prevents an ordinary relay shutdown from being reported as an
[unexpected disconnect](../dap_disconnect/README.md).

| Attempt | Wait | If the delay finishes first |
| --- | --- | --- |
| Unsubscribe and dispose the relay | 10 seconds | Log a warning |
| Shut down the bridge | 5 seconds | Warn and observe a later fault |
| Wait for the debugger listener loop | 5 seconds | Continue cleanup |

These deadlines apply only to those races. The send lock protecting
stream and client closure has no corresponding timeout. A completed
task can already be faulted. The outer worker waits for the race and
does not await the winning task a second time.

The four flags from `reached` identify relay disposal, bridge shutdown,
connection cleanup and the final listener wait. A timeout allows the
next stage. An exception escaping one of the first three stages reaches
the outer catch. Canceling the listener token and stopping its socket
are separately guarded. The final reset clears the current connection
and job source. The bridge separately awaits its accept loop and
catches cancellation. The contract assumes the job cancellation
registration was disposed successfully and observes synchronous faults,
task outcomes and timer choices at their respective boundaries.
