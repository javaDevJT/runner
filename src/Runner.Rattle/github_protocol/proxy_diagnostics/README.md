# Connectivity checks through a proxy

The Node helpers receive target and proxy port strings. A default port is written as `443` only for HTTPS. The helpers check the host field to choose a direct request or CONNECT. The [header rule](../headers/README.md) receives both credentials only on CONNECT.

When the runner bypasses the proxy or finds no username, it writes two empty strings. Otherwise the [diagnostic selection](../proxy_credentials/README.md) can supply a null password. The JavaScript default maps a missing field to empty text. These models describe both sides of the process boundary and leave environment transfer to the host.

Git receives no proxy override after a bypass. With a proxy, it uses the absolute URI or passes the selected credential pair to the URI builder. The `edits` result describes the fields assigned before URI escaping. Both fields empty preserve the input. Password-only input sets a placeholder name. Supplying only a name leaves the base URI's password unassigned by this helper. URL serialization, process invocation and the remote response remain external observations.
