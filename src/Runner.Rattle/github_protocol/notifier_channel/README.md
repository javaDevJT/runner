# The notifier's two loops

The outer loop checks cancellation and waits for data. The inner loop
tries to read every available item. Each send observes the cancellation
token, but a canceled send is caught inside that loop. Another queued
item may therefore be dequeued before the outer cancellation check.

The [state transitions](src/lib.rt) distinguish a pending operation,
a record-local [send failure](../notifier_stream/README.md) and an outer
failure. Both outer termination paths complete the writer. The
[proofs](proofs/Lib.antt) cover cancellation between reading and sending
and show that a completed writer stays complete. An attempt does not
establish delivery.
