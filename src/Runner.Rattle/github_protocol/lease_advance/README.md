# One completed pool renewal

The decision starts with the saved expiry and consecutive failure
count. A status, headers, typed VSS exception, decoder result and
candidate expiry enter through the [response reader](../lease_reader/README.md).
The independent specification dispatches by the outcome of the await.
The checked Rattle path instead composes the production selectors.

| Decision | Observable effect |
| --- | --- |
| Grant | Save the new time, release startup on the first grant and wait 60 seconds |
| Retry | Refresh the request connection, retain the previous time and wait the sampled delay |
| Abandoned | Stop renewal normally |
| Faulted | Stop renewal with an exception that propagates at the join |

The recovery timeout is restored on the first successful grant after
errors, including errors before startup. A zero tick is an actual time.
A null time cannot grant. Neither a stale candidate on a failed
request nor a typed stop can release the worker.

See the [fault rule](../lease_fault/README.md) for the order of
operations inside the catch. The elapsed budget applies to the old
expiry only when the failed call preserved it. A lost or faulted lease
never schedules a wait.
