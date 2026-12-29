# When the local notifier runs

A Linux worker can subscribe to new mask events before loading the job
masks. An unavailable optional notifier leaves the normal order intact.
This is an operator opt-in host connection. It is separate from every
HTTP service used by the listener.

[Disposal](src/lib.rt) requires both the socket and the background task.
The worker requests cancellation, waits, records a failed join if needed,
and releases the token source before the socket. The
[repeat theorem](proofs/Lib.antt) proves a second disposal has no effects
assuming the first returned normally, even if the first join faulted.
Failures of cancellation, logging and the disposal operations themselves
are outside that premise.
