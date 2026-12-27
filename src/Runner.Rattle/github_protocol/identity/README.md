# User-Agent construction

The initial host list carries the runner package and version. For a configured
listener with a decoded hosted credential, the first `orch_id` claim takes
precedence over `orchid`. Both lookups are case insensitive. An empty first
choice falls back to the other spelling. The claim goes at the beginning.
Only that identifier enters the product list. An HTTP or HTTPS proxy adds the
fixed `HttpProxyConfigured/True` marker. The saved client ID and runner/group
IDs, commit, optional extra product, PID, escaped creation timestamp and host
type follow in their original order.

Immediately before initializing VSS settings the worker can prepend
`OrchestrationId/<value>` from `system.orchestrationId`. A nonempty value
is required. Any existing product of that name, ignoring case, wins.
The model takes the name lookup as an observation and assumes that the
header library accepts the version string (JobRunner.cs:51-61).

The optional environment product splits on `/` while dropping empty entries.
The code logs a format error for a count other than two, then indexes the
first two entries. Fewer entries cannot produce a product. For more entries,
it still takes the first pair. Further token validation belongs to the .NET
header constructor.

VSS and raw defaults receive the host list and sanitized OS description,
followed by missing previous defaults. The plugin uses its own product and
OS comment, then appends all previous defaults. Both feed sockets put REST
defaults before host products. The two Node helpers send the fixed check
product instead. The proof takes previously formatted IDs, versions and
dates, individual claim lookup results, collection membership and trimmed OS
text as inputs. It covers ASCII punctuation replacement independently.
