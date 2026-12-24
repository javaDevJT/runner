# Update notice text and trace lifetime

State strings come from the pinned listeners. The legacy client writes
them to the terminal and sends them as the first query field. The broker
client writes them to the terminal. The legacy version argument is the
selected package's version. The broker version is the update target.

Each call drains the current queue before attempting the VSS request.
`join` preserves every field even when the first or last entry is empty.
`keep` describes a single entry observed either in the drained set or in
the queue before the success clear. Entries arriving after a clear belong
to the next observation. Caught request faults cannot put a drained row
back, retry this call or modify the surrounding result.

`reply` reports whether the SDK exception results in an error-level trace
and preserves the attempt result. It assumes the logging itself succeeds.
