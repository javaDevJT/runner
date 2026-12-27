# VSS access mappings

The [provider](../providers/README.md) asks for the current connection's
location. The `LocationService2` self reference returns the absolute
base URI immediately. A missing service definition returns null.
Otherwise try the client zone, then the default zone and finally the
first location mapping. Only a null result advances the chain. Empty
text and exceptions both end it. If the first mapping is absent the
definition is invalid. If it exists its own location can be null.

The SDK also exposes a named lookup. Its null moniker defaults to
`PublicAccessMapping` and the empty string is rejected. A missing
named mapping falls back to the client mapping. A missing service
definition throws on this path. The [source map](sources.tsv)
keeps this helper separate from the runner's current-connection calls.

| Lookup | Decision |
| --- | --- |
| Client zone | Keep the last matching URL prefix whose virtual directory is absent or matches. A missing default mapping fails even when a client match exists. |
| No client zone | Synthesize one from the connection base. Split off the trimmed relative directory only on a matching nonempty suffix source. |
| Fully qualified | Return the first matching moniker's location. Skip URI construction. |
| Context | Join the absolute access URI, selected directory and relative path. A non-null virtual directory overrides the web directory even if empty. |
| Web application | Validate the access URI, then join the original access point and relative path. |
| Unknown setting | Validate the access URI, then use an empty root. |

The [proofs](proofs/Lib.antt) use [service-path combination](../uri_edges/README.md)
on observed bytes. The host provides URI parsing, the absolute spelling,
enumeration order, case comparisons, and the results or exceptions from
individual lookups. In particular, the self reference uses
current-culture case-insensitive comparison for the service type.
Access monikers, server URL prefixes and URL paths use ordinal
case-insensitive comparison.
