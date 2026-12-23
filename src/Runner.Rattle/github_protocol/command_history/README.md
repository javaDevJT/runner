# Job-wide deprecation notices

`set-output` and `save-state` each add **at most one** action-command
record to a job. The [original extensions](sources.tsv) update two flags
on the global context. Child contexts point at the same flags. Within
the serialized sequence of invocations, the first observed command
decides the order, even when it fails validation.

The [binding](src/lib.rt) checks the production name and notice decision
against the [C# command model](../telemetry_inputs/README.md) with both
warning settings. An absent name is passed as the empty string. A whitespace
name is nonempty. The [history proofs](proofs/Lib.antt) cover any finite
sequence in the observed order. Changing a name at any position, including
removing it, cannot change either raw message. Command data is never
needed. Two occupied slots are stable for every continuation.

The order here is a projection of the deprecation events, before masking.
Other [job messages](../job_telemetry/README.md) can occur between them.
Dispatch, stop-command filtering and concurrent access to a C# list remain
separate concerns.
