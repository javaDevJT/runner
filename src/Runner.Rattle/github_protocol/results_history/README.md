# One Results service history

The [change order and failure rules](../results_delivery/README.md)
operate together. A progress event supplies two independent facts,
whether it has an external ID and whether the attempted operation would
succeed. A successful or failed file upload leaves the order alone.
A failed step submission uses its assigned order before the failure is
recorded. Success never resets the shared exception count.

In the two-step regression, a terminal 401 rejects step update 1.
The next eligible update still receives 2. A longer mixed history
reaches the fourth failure through both upload and progress events.
Further delivery is disabled for a dual-service job and continues for
a Results-only job. A job without a configured Results connection cannot
start sending merely because it is Results-only.

The loop invariant covers every finite sequence of these observations.
The returned active flag describes service availability. Even when it
is true, an unidentified step or a locally exhausted change counter can
skip the step while files remain eligible. Events are serialized at the
worker boundary. The proof makes no claim about simultaneous increments
on concurrent .NET queue threads or about the network response itself.
