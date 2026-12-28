# Two reads protect one client publication

VSS and raw connections first read the client table without holding a
per-key lock. A miss gets or adds a lock. A waiter that acquires that
lock reads the table again before deciding to construct a client.

| Path | Lock requested | Lock acquired | Construct | Publish and try to remove lock entry |
| --- | --- | --- | --- | --- |
| Fast hit | No | No | No | No |
| Lock failure | Yes | No | No | No |
| Hit on recheck | Yes | Yes | No | No |
| Factory failure | Yes | Yes | Yes | No |
| Successful creation | Yes | Yes | Yes | Yes |

Leaving the lock's scope releases ownership, including after a
constructor throws. Removing the entry in the loading table is a
different operation. A later request can retry after a failure.
A fast hit has no wait at which to observe cancellation here.

The retention theorem applies to one [client key](../client_types/README.md)
in one live connection. It reasons over a serialization of the second
reads and publications. It proves that splitting the history leaves
the winner unchanged and that any successful prefix keeps its reference.
Atomic dictionary operations, mutual exclusion, an accurate second read
and absence of concurrent disposal are assumptions. Cancellation and
factory errors remain distinct in the per-request decision.
