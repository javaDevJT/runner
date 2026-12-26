# Three task-agent connections

The listener supplies the same server URL and runner credentials to
the generic, message and request connections. Their requested send
timeouts are 100, 60 and 60 seconds. A retry refresh of the request
connection asks for 30. The [factory](../transport/README.md) applies
a parsed HTTP timeout override at construction, clamping it to 100
through 1,200 seconds. This can replace the shorter retry budget.

The factory runs before the connection attempt's try block. Only
the call to ConnectAsync is retried. Up to five attempts are made
with four waits of 100 milliseconds. A failure on the fifth attempt
escapes. Every retry constructs a new connection.

The three asynchronous tasks are started before waiting on all of
them. A failed task does not make another pending task complete. The
client tuple records whether each GetClient was reached and whether
all clients became available on a fresh server. The join and ordered
calls are distinct. Reconnection of an already published client is a
different transition.
