# Token refresh and recovery on the poll path

The [control selector](../controller/README.md) compares
`ForceTokenRefresh` exactly. The legacy listener first refreshes
the queue connection at a requested 60 seconds. The best-effort
[replacement](../runner_channels/README.md) normally returns even
if establishment fails. It then reloads broker-capable credentials
and calls the force method. That method connects only if a broker
URI was recorded. The broker listener reloads and connects to its
configured V2 server directly.

The load allows the alternate authorization URL. The credential
manager still checks both the stored URL and migration state. This
decision says which URL to use after a successful load. It does
not assert that a token was issued or that it remains valid.

Once polling selects backoff, either listener first defers active
authentication migration for an hour. The legacy branch refreshes
the message connection. The broker branch reloads credentials and
connects to the configured broker. The delay follows whichever
refresh returned. A refresh exception that escaped the helper
prevents this wait. Recovery from such exceptions belongs to the
outer caller.

The Linux adapter has its own transport lifetimes. The source
ordering here does not imply shared client instances or a cached
connection pool in the replacement.
