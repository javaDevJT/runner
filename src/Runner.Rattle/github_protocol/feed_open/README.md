# Live console connection

A unique SystemVssConnection supplies the access token. An empty token
prevents both initializations. The job's `system.github.results_endpoint`
controls the Results client separately from `Data.FeedStreamUrl`.

| Job with a token and a nonempty feed URL | Missing receiver | Configured receiver |
| --- | --- | --- |
| Actions | Actions socket | Actions socket and Results uploads |
| Results only | Neither | Results socket and Results uploads |

Each server uses the job bearer and appends host products after the
default REST [User-Agent](../identity/README.md). Only JobServer
[rewrites the URL](../feed_url/README.md) and checks the operator's
TLS override on this connection path. A socket connection waits its
assigned delay before creating a thirty-second timeout.

Only Results disposes the socket on a caught connection failure and
remembers the failure time. It retries up to three total attempts at
startup. Later connections do one attempt. Parsing the URI, host TLS
decisions and the success of headers, timers and I/O remain external
observations. The Rattle port retains its own trust checks and bounded
transport. The legacy interruption checkpoint has a separate purpose.
Writing that checkpoint does not establish a live connection.
