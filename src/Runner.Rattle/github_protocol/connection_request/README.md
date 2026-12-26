# Getting the connection document

The [connection decisions](../exchange/README.md) supply the cache state
and the protocol fields. The [request](src/lib.rt) joins the original path
with `_apis/connectionData`, preserves the original query before new
fields, then sends GET with `Accept: application/json`. This call can
run before resource discovery.

The caller reads a signed 32-bit last-change ID. The client emits the
decimal value twice, first as an Int32 and then as an Int64. The
[equality proof](proofs/Lib.antt) includes revision `-1` and a prior query.
A full refresh of `https://h/x/?a` targets the following URL.

```text
https://h/x/_apis/connectionData?a&connectOptions=1&lastChangeId=-1&lastChangeId64=-1
```

A cache hit does not send this request. The refresh branch uses the
original path and prior query even if the first request had a positive
revision. URI parsing and canonicalization by System.Uri, the cache reads
and the actual HTTP exchange are host observations.
