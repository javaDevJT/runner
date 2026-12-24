# Completion retries after a worker result

The C# worker has separate outer loops for Run Service completion and
the legacy JobCompleted event. The legacy listener finishes a request
on older plans. Each loop has five sends. There is a five-second wait
after a generic failure, **including after the fifth failure**. That last
wait precedes the aggregate exception. It never permits a sixth send.

The service stops immediately on an unauthorized exception or missing
job. The event returns Failed for a missing, inaccessible or terminated
plan. The listener returns normally on a missing job or expired job
token. These are typed exception observations at the outer boundary,
after the individual client's retry and exception handling. No sample
can change the length of this outer wait.

The [native service retry decision](../flow/README.md) returns a wait
only for a permitted resend. With the same typed error and no stop
request, it agrees on the first four waits and returns no wait on
exhaustion. This is a timing difference. The old plan and legacy event
contracts state the reference behavior. Their outer loops are separate
from native HTTP retries.
