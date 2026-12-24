# Debugger requests and state changes

A recognized command can receive a successful response even if it
leaves the session alone. The [request decoder](../dap_exchange/README.md)
uses exact command names. Continue and Next only wake a paused step.
Continue turns off the following pause, Next turns it on. A disconnect
request terminates the session and tries to release the command wait.

A transport disconnect has different consequences. A pending pause
survives it. A new client clears the welcome latch and can see a step
stopped event again when the session is paused with a current step.
Reinitializing or completing configuration writes the new state without
checking for a previous pause. The contract exposes this behavior
without assuming a client will follow any particular ordering.

`handle` records proposed signals. The callback and waiter acquire
the lock separately. `resume` takes the observed state and result of
the command wait. If a cancellation wins before the continued event,
the event is suppressed. Successful writes and the actual order of
concurrent callbacks remain outside this decision model.
