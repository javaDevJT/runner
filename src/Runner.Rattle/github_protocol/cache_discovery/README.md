# From cache state to the next discovery GET

The provider checks whether a connection is needed before and after
acquiring its lock. Reaching the deadline clears the old connection
flags on either check. A successful concurrent refresh can then prevent
a second request. The model takes both observations explicitly.

The mapping getter can see an expired cache even after a successful
second check. Its empty result enables IncludeServices independently
of the later revision read. The [request](src/lib.rt) uses the
[connection renderer](../connection_request/README.md) for the original
query, both revision names and the Accept header.

The [proofs](proofs/Lib.antt) also cover a caught
[write failure](../cache_commit/README.md) that disables expiry.
They assume successful lock acquisition and the Linux caller’s two
option sets. Alternate callers that invoke ConnectAsync directly skip
the two checks.
