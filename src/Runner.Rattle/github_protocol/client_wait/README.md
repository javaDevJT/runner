# Lock delivery on a client cache miss

The SDK waits on the semaphore without a cancellation token. If that
wait is already complete at the check, the caller gets the releaser
directly. Only the queued continuation takes the token. The external
observation here is whether that continuation actually delivers a
releaser. A cancellation request alone does not settle that race.

[Publication](../client_loading/README.md) uses the observed outcome.
A constructor exception after delivery still leaves through the
`using` block. A canceled continuation returns no releaser to this
caller, even if the semaphore later grants the uncanceled wait.
That case precludes inferring unconditional progress from mutual
exclusion. No fairness, eventual acquisition, or permanent stall is
assumed. The port need not reproduce a lost permit.
