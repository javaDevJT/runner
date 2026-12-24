# Enterprise server, API and GraphQL URLs

The [selection rule](../enterprise_gate/README.md) decides whether to
construct URLs. Only the scheme, host and a nondefault port enter the
base. The same [authority calculation](../checkout_remote/README.md)
is used by the v1.0 built-in checkout. The job URL suffixes are
`/api/v3` and `/api/graphql`. A nondefault port appears in all three.
The inputs are already parsed URI observations. They include the
normalized scheme and host and invariant decimal rendering of the port.
No original path, user information, query or fragment is copied.

The outer option is empty if setup failed. The inner option is empty if
the caller keeps all server-supplied values. On success the order proof
uses opaque value IDs for the three computed strings in the same order.
It extends the [context row IDs](../github_seed/README.md) with 4 for
`server_url`, 5 for `api_url` and 6 for `graphql_url`. An existing row
keeps its position and spelling. Only new keys append to the dictionary.
A failure returns no completed setup view. Earlier writes are not rolled
back. The job environment is evaluated after this point.
