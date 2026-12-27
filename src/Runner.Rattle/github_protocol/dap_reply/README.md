# Debugger transport replies

The [worker](sources.tsv) has two paths to the TCP port. A valid raw
[frame prefix](../dap_route/README.md) goes straight to a server
WebSocket with no HTTP bytes sent. An HTTP upgrade uses the replayed
stream and the [validation result](../dap_upgrade/README.md). The
response starts with `HTTP/1.1 101 Switching Protocols`, then Connection
set to Upgrade, Upgrade set to websocket and Sec-WebSocket-Accept set
to the computed value. All lines end with CRLF and a blank line ends
the headers. Only after the flush and socket setup can this path connect.

Every HTTP rejection writes a status line with the numeric status and
its host enum spelling, Connection set to close, a text/plain UTF-8
content type, the decimal body length in bytes and Sec-WebSocket-Version
set to 13. The five fixed messages distinguish four causes of 400 and
one cause of 426. The body has no extra line break.

The dispatch proof relates observed request properties to the header
reader state and the transport prefix. The examples check precedence
over all supplied observations, including combinations a real parser
could never produce. String encoding, stream operations, cancellation,
WebSocket construction and the accept value remain host effects.
