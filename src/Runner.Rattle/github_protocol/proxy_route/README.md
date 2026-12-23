# Proxy choice for runner requests

The URI parser supplies a normalized scheme, host, rendered port and loopback flag. The runner accepts proxy addresses separately for HTTP and HTTPS. The constructor processes the [bypass list](../proxy_entries/README.md) before it receives any URI. Pass an empty list after the early return with both addresses empty. A malformed active list can prevent even a local request.

| Scheme | Address used | Missing address after a bypass miss |
| --- | --- | --- |
| HTTP, WS | HTTP | Direct |
| HTTPS, WSS | HTTPS | Direct |
| Other | HTTP | URI construction fault |

Loopback and [matching hosts](../proxy_match/README.md) go direct. A plain HTTP address cannot stand in for missing HTTPS configuration. The proofs check both decisions for every availability pair and check that loopback and a matching rule always bypass a configured proxy.

The direct client factory sets the runner proxy. VSS and Raw handlers assign their default proxy after a successful transport cast. Plugin setup writes the VSS default only. The assignment proofs cover these branches, leaving proxy wrappers, platform credentials, actual connections and cross-process state to transport integration. The local Linux HTTP client has its own proxy and loopback constraints.
