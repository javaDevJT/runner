# SDK connection disposal

Both connection families test the disposed flag again under the
disposal lock and set it before visiting cached objects. A subsequent
call skips the body even after an exception. The observed enumeration
is an input. The split law holds for any prefix and suffix of that order.

| Last stage | Cache cleared | Provider reset | Parent |
| --- | --- | --- | --- |
| 0, already disposed | No new action | No | Unchanged |
| 1, cached object threw | No | No | Unchanged |
| 2, raw success | Yes | No | Unchanged |
| 3, sign out threw | Yes | Yes | Unchanged |
| 4, parent threw | Yes | Yes | Called and retained |
| 5, VSS success | Yes | Yes | Cleared if present |

An authenticated VSS connection attempts credential sign out before
clearing the provider's connected flag and both identity references.
The reset runs even if sign out fails. This is independent of deleting
a runner session on the server. The model assumes the pinned provider's
nonthrowing disconnect body and normal dictionary, lock and enumeration
operations. It does not assert an enumeration order or a result for
a race with new [client requests](../client_loading/README.md).
