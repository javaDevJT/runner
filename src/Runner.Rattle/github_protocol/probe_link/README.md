# Broker probe connection

The optional probe makes a broker client with the job credential and
the probe URL. The HTTP client and its base address are passed to
WebSocket connection. A connection failure disposes an allocated
socket. The helper returns the exception to the loop, which records
a failure before a canceled delay can end the probe.

Cancellation during a read has different semantics. It ends the job
normally only when the operation threw a cancellation exception and
the probe token was canceled. Other read or reply exceptions record
an error. The next connection can start immediately unless stopped.
[Frame handling](../broker_probe/README.md) determines the echo,
counter and close decisions.

A peer close with no status throws inside the receive block. Closing
a still-open socket afterward uses NormalClosure and no
cancellation token. Failure of that final close can escape the loop
and discard earlier statistics. The worker catches the exception
and constructs a disconnected result with just its message.
The models describe completed observations, so a pending receive or
close does not imply eventual progress. The helpers do not open a
connection or collect credentials.
