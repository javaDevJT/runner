# Broker and Run Service HTTP results

The [reader](src/lib.rt) connects response metadata, the raw
[credential challenge](../poll_failures/README.md), body decoding and
[error classification](../jobs/README.md). It covers exactly the seven
operations that use the SDK's result-returning helpers.

| Operation | On success | On HTTP error |
| --- | --- | --- |
| OpenSession | Return session, possibly null | Check status only |
| Poll | Return message, possibly null | Read error body |
| Ack | Read object, discard value | Read error body |
| CloseSession | Read object, discard value | Throw generic exception without reading the error body |
| Acquire, Renew | Return job or renewal, possibly null | Read error body |
| Complete | Skip body | Read error body |

`SendAsync<T>` maps successful HTTP responses to a result with status 200.
`Send2Async` preserves the actual status. An ignored object can still
trigger a decoder exception. A caught JSON reader error produces the
default reference. An unrelated decoder exception propagates. Run Service
object reads use text with automatic date parsing disabled and doubles for
floating point. The host supplies the decoded outcome.

Failed calls retain the HTTP status. Reading an error body bypasses the
success media gate. If that read throws, the fallback diagnostic cannot
supply a recognized broker or Run Service error. In `broker`, `None`
means no failed broker result and `Some(0)` means a generic throw.
Creation uses only the status. DELETE does not map even a 403 to access
denied or a 404 to an ignored deletion. A pending authorization retry has
no deletion result yet. The [outer cleanup](../session_request/README.md)
can suppress a raised deletion exception for a one-job run.

These functions operate on HTTP results after handler processing. A
terminal 401 denied by authentication never reaches caller-side decoding.
Launch and Results use a lower-level send and direct JSON reads. Neither
receives the typed helper's status normalization.
