# Request connection during lease recovery

On an eligible pool retry the dispatcher chooses the delay, requests
a fresh job-request connection, then waits. A retry before the first
grant uses this path too. The SDK [connection factory](../runner_connect/README.md)
is asked for a 30-second timeout. A parsed timeout override can
change that value. The [refresh](../runner_channels/README.md) keeps
the old timeout if it cannot commit the replacement. A disposal
exception can prevent reaching the wait.

On the first successful renewal after errors, the dispatcher sets
the current request connection's send timeout directly to 60 seconds.
It bypasses the construction override. An ordinary grant keeps the
current setting. Both grants wait 60 seconds before the next renewal.
The renewal interval and the HTTP timeout serve different purposes.

The effect tuple gives the resulting timeout in seconds, whether
a new connection was published, whether a candidate was discarded
and whether execution can reach the chosen wait. A stopped or expired
renewal never refreshes the connection. A Run Service retry has no
pool refresh. The [lease decision](../leases/README.md) supplies
the strict cutoff and error counts. Delay cancellation and elapsed
wall time are observations outside this transition.
