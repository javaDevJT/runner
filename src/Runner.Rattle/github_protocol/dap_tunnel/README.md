# Debugger tunnel and authority

The worker builds its debugger configuration from the [job fields](../incoming/README.md).
The setup step tests the enable flag before validation. A disabled
debugger needs no tunnel. An enabled one requires a tunnel, both IDs,
the host token and a port from 1,024 to 65,535 inclusive. The string
checks test emptiness, so a single space counts as present.

In the ordinary configuration the worker binds an ephemeral loopback
debugger port and the [bridge](../dap_session/README.md) listens on the
configured loopback port. That same configured port is the relay's
only advertised port. Test switches can skip the bridge, the relay or
both. The SDK receives the job's tunnel ID and cluster ID. Its management
client receives the host user agents, the default service URI and the
host's HTTP handler with redirects disabled.

`authority` uses an opaque ID to show the management header and
host-scoped access token share the tunnel host credential. The
management scheme is `tunnel`. The model never needs an actual secret.
After connecting the runner subscribes to changes and then samples
the current status to catch an early disconnect. A terminated session
must stay terminated through the startup check. The SDK's transport,
the scheduler and the observed result of that check are external.
