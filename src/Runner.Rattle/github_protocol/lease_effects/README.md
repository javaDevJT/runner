# What the listener does between renewals

The request timeout and the time between requests have different
units and different sources. For example, after an eligible error a
successful connection refresh can apply a 300-second environment
override. The same attempt can still schedule a 9,001 ms delay.
When a later grant restores that connection's timeout, the write is
60 seconds and the next ordinary renewal is due 60,000 ms later.

Failure to open a replacement leaves the existing timeout in place.
A failure while disposing a rejected candidate escapes before the
wait in the reference implementation. A native adapter whose
disposal cannot throw can supply a successful disposal observation.

Only a first grant publishes a startup signal and considers the
reserved agent name. The signal still happens when the new name is
absent, unchanged, or cannot be persisted. See
[renewal name persistence](../renewal_policy/README.md) for the
separate disk and memory effects.

The [lease history](../lease_history/README.md) proves the release
bound. The [response decision](../lease_advance/README.md) decides
which grants and waits reach this stage.
