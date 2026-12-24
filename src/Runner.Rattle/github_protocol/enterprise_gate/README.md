# Enterprise URL fallback

The handler reads `github.server_url` first. A missing key and an empty
string both permit fallback. A space, a string containing a broken URL
and any successful non-string JSON rendering suppress it. An explicit
null is different. The call to the instance method `ToJToken()`
fails on a null receiver. Both kinds of dictionary implement that method
and map nested nulls to JSON nulls. An empty dictionary therefore yields
`{}` and suppresses fallback. The separate assertion in the
[input path walk](../input_paths/README.md) only accepts ordinary
dictionaries.

The decision needs a non-hosted runner and a nonempty settings GitHub
URL. Neither an absent `api_url` nor an absent `graphql_url` triggers an
independent repair. A blank server with existing API or GraphQL entries
causes all three values to be replaced on eligible servers.

The [hosted decision](../hosting/README.md) receives completed host
observations. The Web option means the URL was configured. A stored
classification can let setup reach an invalid URI, so actual parsing is
an independent observation. The pure settings calculation models the
selected value, without scheduling any configuration lookup on a path
that short-circuits. See [the three writes](../enterprise_urls/README.md).
