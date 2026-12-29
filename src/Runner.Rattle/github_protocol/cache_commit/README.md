# When a disk failure changes service discovery

A completed server update enables the location cache before writing.
Adding a previously unknown miss does not reset the flag. The writer
builds its XML document before resetting the stream and saving. A
failure through disposal disables disk caching. A failed write can
leave the file truncated. There is no assumption of atomic replacement.

The [paired examples](proofs/Lib.antt) hold time, deadline and an already
valid connection constant. A successful save allows expiry to force the
next lookup. A failed save clears availability, so the deadline alone
cannot force that lookup. A disconnected client can still reconnect.

The [writer](src/lib.rt) observes the stream, XML construction, reset and
completion results. It models the getter and the subsequent
[connection decision](../exchange/README.md) without a concurrent reload.
The mapping and revision getters in the connection path may run at
different times. Only the IncludeServices option is modeled.
