# Broker compatibility socket

A job can ask the worker to measure a WebSocket connection. The
[worker probes](../worker_probes/README.md) select the URL and job
credential. The broker HTTP client connects to its configured base
address. This is a separate connection from the listener session.

The [control flow](src/lib.rt) treats an event as an observation of
one call. A failed connect records a unique error, increments the
failure count and waits from 10,000 through 299,999 milliseconds.
Once a connection succeeds the worker marks the result connected
for the rest of the probe. A read or echo error can lead directly
to another connect. The `stopped` argument observes cancellation at
the next loop guard or during the reconnect delay.

One receive buffer holds 4,096 bytes. Each text fragment gets an
echo with its occupied bytes and original end-of-message flag.
A binary fragment also increments the ping count. A peer close
ends that receive loop and replies with the supplied status.
In `close`, the first two flags select the peer acknowledgement or
the missing-status exception. The third independently records
whether the socket remains open for a final normal close. The
latter uses an uncancelled token. Both use the same description.

The [history invariant](proofs/Invariants.antt) proves the three
counts for a finite trace that fits the C# counters. The host adds the
elapsed duration when the loop exits. Errors prefer the immediate inner message if present
and deduplicate by ordinal spelling. A peer close, a failed
connection, cancellation inside the read loop and a receive error
each replace the last reason. A successful reconnect leaves it
unchanged. Setup exceptions instead return a disconnected result
with one error before the loop. Elapsed time, socket states and
the observed events remain host inputs.
