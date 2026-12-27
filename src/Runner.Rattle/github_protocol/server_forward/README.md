# Runner service forwarding

Configuration calls the single-argument lookup and deletion methods.
Each forwards through the generic connection with **pool zero** even
when a different pool is configured. The [dispatch proof](proofs/Lib.antt)
preserves the optional name or unsigned agent ID. It distinguishes
an absent name from an empty name and explicitly requests no capabilities.
A disconnected call stops before the SDK send. The proof composes the
[connection selection](../runner_channels/README.md) with the
[pool argument](../vss_client/README.md). It does not prohibit other
pool IDs on the two-argument methods themselves.

The separate location wrapper has **no runner call site at the pin**.
Its [source](sources.tsv) still specifies how a call would authenticate
and read connection data. An already authenticated connection skips the
loop. Failed attempts one through four wait 100 ms each. A fifth failure
propagates. A successfully initialized client issues the
[SDK query](../exchange/README.md) with all three numeric arguments zero.
The inputs describe observed connection and client state. The model
does not conflate the unused wrapper with discovery inside the SDK.
