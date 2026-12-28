# Which reads need a connection?

An instance ID or owner lookup uses memory when the provider is
connected and its cache has not expired. Otherwise the SDK checks
that field in the [server map](../server_map/README.md). A nonempty
field wins. On a miss the SDK ensures a connection and reads memory
again. Ensuring a connection may itself do no network I/O. It rechecks
the requirement after the [lock](../client_wait/README.md) arrives.

An empty or self area takes the local provider without either read.
Every other area waits for both, even when the first one matches.
The second read can observe state filled by the first. Read counts
describe successful calls to the provider, not network request counts.

For access mappings, a nonnull client or default mapping bypasses
the service requirement. Configured mappings always check it. Named
mappings reject a null moniker first. Observations include the cache
state at each read, allowing another request to refresh it between
checks. URI canonicalization, cache expiry timing and lock delivery
remain external.
