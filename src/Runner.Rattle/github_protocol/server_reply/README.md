# First and second connection-data responses

Identity continuity is checked before assigning the new identities.
The SDK then updates the [server map](../server_write/README.md).
The following cases assume the identity check succeeded.

| Reported save | Include services | Service data on first response | Next action |
| --- | --- | --- | --- |
| No | Either | Any | Continue with the existing cache manager |
| Yes | No | Any | Replace manager |
| Yes | Yes | Missing or null | Fault on member access |
| Yes | Yes | Object with missing or empty definitions | Request all services with revision −1 |
| Yes | Yes | Object with definitions | Replace manager |

A missing service object and a missing service list are different
shapes. The first faults in this branch before the second GET. The
second triggers a [full request](../connection_request/README.md).
If that request fails, identity assignment has already occurred but
cache replacement has not. When it succeeds, the SDK takes the
service data from the second response and still uses the first
response's directory, identities, instance and owner.

These are reference semantics of the pinned SDK. The model stops
at the fault and never issues network requests. The native adapter
need not dereference a null object. The final-state decision assumes
successful manager construction and cache operations and uses the
write result associated with the classified response.
