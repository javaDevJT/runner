# Auth migration events

The original listener subscribes during command execution and unsubscribes after canceling the claims and telemetry sources. Both enabling migration and deferring it raise events. A subscribed event always appends a timestamped trace. Separate locks start the reporter and the claims checker if no task was assigned. A prior fault does not clear a task reference.

The release timer starts on the first enable. A deferral on its own cannot create a timer. The [host timer](../oauth/README.md) waits 60 seconds between checks and enables a disabled host only strictly after the recorded deadline. The test-build interval override is out of scope.

The event entry concatenates the round-trip UTC timestamp, a colon and space, then the trace. The reporter sends the entire entry under `updateTrace` with `currentState=RefreshConfig`. The [VSS operation](../locations/README.md) is a PUT with the pool and agent route values. The [client](../vss_client/README.md) uses the runner credential. The query proof uses the original [encoding rules](../query_fields/README.md). Its output precedes URI canonicalization. Trace inputs may contain private information. The proofs use symbolic data and do not transmit them.

The [config refresh helper](../updates/README.md) invokes the same operation as a one-shot attempt. It does not own the migration event queue. The two callers must be reviewed separately.

The [claims checker](../migration_probe/README.md) uses its own timer and a shared deadline for a pair of token exchanges. The first [baseline claim mismatch](../migration_claims/README.md) can raise another deferral event.
