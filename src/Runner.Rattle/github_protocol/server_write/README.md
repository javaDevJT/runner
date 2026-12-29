# Which server-map changes trigger a refresh?

The server map is process-wide. A lookup uses the absolute URL
with ordinal case-insensitive comparison. A matching server ID alone
does not make a row current. Its owner must match too.

The write helper replaces the in-memory row before it tries to persist
it. An unavailable cache or a caught write exception returns false.
The in-memory update remains. A file save can also report success
without updating a node if an existing document no longer contains the
row that the process remembered. The caller branches on the reported
save, not on an independent check of durable storage.

The outer option in `field` indicates a node edit. The inner option
uses the [owner encoding](../server_map/README.md) for that edit. A
loader exception disables later file work even though the finally
block marks the cache fresh. The load decision assumes a stable
availability flag between the initial check and the lock, with another
thread allowed to complete a successful refresh. The model excludes
I/O exceptions from cleanup itself and makes no durability claim.
