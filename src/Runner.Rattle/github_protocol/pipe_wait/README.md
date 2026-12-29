# Cancellation at a pipe await

The cancellation helper races an operation against a token registration.
When the registration wins it throws cancellation without joining the
original operation. When the operation wins, awaiting it can still throw
cancellation or a different exception. The model takes the selected task
as an observation and imposes no tie-breaking rule on the scheduler.

The [send trace](../pipe_sender/README.md) distinguishes a direct size
error, an explicit cancellation and a fault in an awaited operation.
The [startup handler](../dispatch_start/README.md) joins a canceled
worker only on the cancellation branch. In that branch a normal process
exit and a canceled join both permit renewal cleanup.

The size theorem assumes every reached write and flush succeeds. A
cancellation signal observed by the tag or length write can terminate
the operation earlier, which the separate race model covers.
