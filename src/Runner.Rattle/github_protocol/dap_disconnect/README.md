# A Dev Tunnel failure and its job result

The synchronous sample after subscription and later callbacks compete
for one [report flag](sources.tsv). Each history row gives a settled
Disconnected observation and the shutdown flag as seen by that
observer. The order is the actual order of the atomic claims, starting
at a session reset. The loop counts successes. Its inductive invariant
proves at most one success for any finite input.

A report with a live job writes an infrastructure issue, assigns
`debugger_tunnel_failure` only to a missing or empty category and
merges Failed into the job result. A prior cancellation wins. When
the job status object exists it gets the new action status. The
optional telemetry list receives a TunnelDisconnected message.
A failure while [setup](../dap_startup/README.md) is waiting can
also produce TunnelFailed from that separate catch.

The reporter tries to fault readiness, terminates the session and
tries to release a pending command as a disconnect. Losing a single
TCP client leaves the command pending, allowing reconnection. A
successful claim permits these effects. It cannot ensure that a host
exception will never interrupt them. The proof assumes the atomic
ordering, observations of pending tasks and successful host calls.
