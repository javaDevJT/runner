# Debugger client lifetime

The [bridge](sources.tsv) binds to loopback and awaits one client
handler at a time. The handshake has a linked ten-second timeout.
Either successful [entry path](../dap_reply/README.md) starts a server
WebSocket with no subprotocol and a 30-second keepalive, then connects
to the debugger's loopback port. Both sides have TCP NoDelay set.

The action list starts with the accepted client. `Any` waits for
either message pump. Once it returns, the bridge cancels both, attempts
a normal close for Open or CloseReceived, and joins the pair. A canceled
five-second close aborts the socket. A WebSocket exception during close
is ignored. A connection failure or a rejected handshake disposes the
client without starting the pumps. `Dispose` represents disposal in the
finally block, independent of any earlier best-effort disposal.

The separate inner TCP listener accepts another client immediately
after orderly completion. A caught exception with a still-bound
listener first waits 500 ms. The contract assumes observed stream and
cancellation outcomes. A pending header or pump remains pending in the
trace, without a guarantee of progress or successful cleanup.
