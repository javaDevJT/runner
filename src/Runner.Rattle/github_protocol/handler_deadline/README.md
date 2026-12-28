# Lifetime of one transport send

A new VSS or Raw handler invocation creates a linked token source.
Only a strictly positive SendTimeout requests a timer. A retry inside
the handler's authentication loop keeps the same source and deadline.
A new outer retry is another invocation.

After an OperationCanceledException, the test is whether the caller's
token is canceled when the catch block runs. Timer presence provides
no evidence of the cause. The [cancellation decision](../transport/README.md)
therefore distinguishes propagation from timeout even for a source
with no timer. A separate bit records the finally block's disposal.

The model describes requests to schedule and dispose, with timeouts
in 100-nanosecond ticks. It abstracts timer range errors, races, elapsed
wall time and the exception's message.
