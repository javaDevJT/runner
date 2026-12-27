# Runner server channels

The same [operation selector](../vss_client/README.md) that binds
credentials also picks the availability flag. The independent
method table checks all 32 operations. Sixteen pass through the
task-agent server. A missing channel flag on those methods throws
before issuing the request. Other SDK calls use a separate client.

| Channel | Calls |
| --- | --- |
| Generic | Pools, agent writes and lookup, packages, update state and configuration refresh |
| Messages | Session creation and deletion, message receipt and deletion |
| Requests | Request lookup, lease renewal and finish |

A refresh lowers one flag. The candidate uses the selected
connection's URL and credentials. On success both connection and
client are replaced. There is no explicit disposal of the old
connection in this method. If establishment fails, no candidate
has been assigned to the local variable. If acquiring the client
fails, the method disposes the candidate. Either failure leaves the
previous pair in place. The finally block raises the selected flag
even if disposal throws.

The proof describes method order and the resulting flags. It
assumes ordinary field writes and tracing succeed. It makes no
claim about other threads observing an atomic swap or the lifetime
of sockets after the SDK releases them.
