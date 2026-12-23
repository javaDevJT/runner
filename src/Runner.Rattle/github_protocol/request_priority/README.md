# Request priority in the VSS retry loop

The [ordinary send contract](../sdk_retries/README.md) checks the
runner's production decisions. The [priority rules](src/lib.rt)
also compose them with the SDK's conditional branch for
`X-VSS-RequestPriority`. Only the first header value participates.
`Low` is case-insensitive and extra whitespace is significant.

For three retries the ordinary budget is four sends. Low priority
permits forty sends. A 503 on send four can therefore lead to a
fifth send. The floor for both exponential backoff and supplied delays
changes to 20 seconds. A 15-second header is below the adjusted floor,
so a low-priority retry waits at least twenty and less than fifty
seconds. The 600-second cap and upper jitter band are unchanged.

The original SDK reads optional per-request settings for the retry
count and initial minimum, then scales those values. `limits` models
this override separately for byte-sized counts and integral millisecond
floors. The runner does not set such an override in the pinned sources.
The end-to-end [examples](proofs/Lib.antt) use the stock SDK and
token-client settings. They include the host-offline veto, nested
exceptions, timeouts, expiration and exhausted budgets. Network I/O,
header parsing and random sampling remain inputs.
