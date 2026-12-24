# Legacy lease decisions in the Linux runner

This proof links all three production choices to the dispatch loop.
An awaited call can throw, return a null reference, return an object
without a time or return an object with a time. The
[reader](../renewal_reply/README.md) distinguishes those four
observations. A typed stop takes priority over all of them.

| Input after the catch | Result |
| --- | --- |
| First through fifth generic failure before a grant | Retry after 1,000 through 9,999 ms |
| Sixth generic failure before a grant | Stop |
| Previously granted, with less than five minutes since expiry | Retry using the consecutive error count |
| At least five minutes since expiry, or no recoverable expiry | Stop |

After a grant, the first five consecutive errors draw from 5,000
through 14,999 ms. Later errors use 15,000 through 29,999 ms. The
strict cutoff is checked against the clock **before** waiting.
Even with one 100 ns tick remaining, the original interval applies.
The production choice is compared to the [reference interval](../leases/README.md)
using the supplied sample modulo its width. This proves the selected
delay for each input without claiming a particular random distribution.

The 60-second initial and 30-second retry timeouts are inputs to
the [factory](../runner_connect/README.md). An environment override
can change either. The first recovery after errors restores 60
seconds by direct assignment. An ordinary grant leaves the current
timeout alone. The clock is already normalized to UTC ticks and the
adapter is responsible for decoding the actual dates.
