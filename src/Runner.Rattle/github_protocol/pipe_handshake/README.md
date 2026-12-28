# From a received frame to worker failure

The worker waits for the [whole frame](../pipe_frame/README.md) before
checking its tag. A rejected first request and an invalid second
message lead to exceptions for different reasons. When the job and
channel finish together, the worker inspects the job first. Receiving
a second job message while the first is still active is an error.

The model composes this order with [tag handling](../handoff/README.md)
and [worker exit conversion](../completion/README.md). On a caught
exception the original worker returns 1. The listener treats that as
an invalid task exit and obtains a failed result if the worker wins the
dispatcher race. The proof assumes exception diagnostics can return.
No exception message, job body or credentials are copied here.

The job's terminal result and the effects of shutdown are separate
decisions. A rejected input is projected only when the corresponding
receive path was actually reached.
