# Location service cache

[Search](src/lib.rt) distinguishes a recorded absence from an unknown
answer. Only an unknown answer causes the caller to check for server
updates and query the cache again. A service pointer absent after both
reads triggers a direct `GetServiceDefinition` when the instance is the
root and the requested area is neither root nor application. Other
unresolved lookups can record a new miss under the original generation.

A cache entry can expire only with both an available cache and a fresh
local view. At the deadline it has already expired. Refresh checks
whether connection data includes services before and after acquiring
the lock. The revision `-1` forces an explicit service request if
neither check resulted in a connection. See [connection requests](../exchange/README.md)
for the corresponding options and force-full retry.

`update` covers invalidation, revision adoption and the local TTL override.
The host supplies snapshots from the cache, generations read under
locks, a UTC clock and typed resource IDs. The write flag means a new
miss was inserted and the persistence routine was called. Disk
availability, write success and reloading after a local change remain
external observations. A lookup result contains the opaque definition
identity or the named [SDK request](../locations/README.md).

The [examples](proofs/Lib.antt) exercise a concurrent update under the
lock, simultaneous positive and negative entries, a valid zero revision,
an expired view and an application-area miss.
