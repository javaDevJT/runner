# When the service cache reads its disk copy

The constructor can disable disk access before any lookup. When the
caller sees a stale, enabled cache, it waits for the write lock and
checks again. Even an early return from inside the helper marks that
local view fresh. An early return before taking the lock leaves it
unchanged.

A non-null [XML document](../cache_access/README.md) clears the
existing dictionaries before metadata extraction. The attempted read
disables caching and resets the revision if there are no mappings or
if the try block throws. A missing document alone leaves the revision
unchanged. These flags describe the instant after the helper sets local
freshness. A disposal error can still escape.

[Proof cases](proofs/Lib.antt) include a disabled inner recheck, a
partially parsed document and an exception during watcher setup.
Filesystem identity, scheduling, and the actual data read are inputs.
