# Workflow step batch forwarding

The Results server checks its client before it copies the pending records.
The synchronous catch converts failure during materialization or task
creation into the same exception used for a missing client, with an
additional trace. A fault of the returned task reaches the queue.
The copies preserve the list order and element identities. The plan GUID
travels to the SDK. Scope, hub name and timeline ID stop at the server
interface.

The SDK prepares the timestamp and endpoint before enumerating
[step groups](../results_groups/README.md). The individual record
conversions are lazy. The first group receives change order 1. An
attempt consumes its number before conversion, sending or response
decoding can fail. A failed group leaves the remaining groups untouched.
The next batch starts from the advanced counter.

The [counter](../publication/README.md) is modeled as the raw bits of
the SDK's signed 32-bit field. The sequence proof checks the entire
prefix through the first failure, including wrap. An invalid endpoint
or failure while constructing the lookup happens before that prefix.
The queue may independently stop future Results attempts.
