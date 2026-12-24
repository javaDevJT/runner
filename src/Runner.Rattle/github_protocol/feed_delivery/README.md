# After a live feed attempt

Actions increments one attempt per batch. A WebSocket exception
increments failures, tests the [signed counters](../reporting/README.md)
and either disables the client or reconnects after 100–499 milliseconds
if the client remains present. A failed or absent socket still falls
back to the timeline feed when the batch token is live. The fallback
uses every original line, even if some fragments were already sent.
`Some(None)` means the unnumbered REST overload. `None` means no REST
call.

Results shares the [three failures](../console/README.md) across
all fragments of one wrapper. The third failure also requests a new
connection, even though it exhausts the send budget. A missing client
inside the retry loop changes neither counter nor delivered flag. A
completed, unsuccessful batch clears the client. Only a previously
recorded connection failure older than ten minutes can start immediate
recovery there. There is no Results-to-Actions fallback.

The random input selects an offset, with no probability claim.
Elapsed time is measured in 100 ns ticks, treating a clock rollback as
zero. The model assumes representable dates, successful serialization,
and observed connection, cancellation and send outcomes. It does not
assume progress when a task stalls.
