# Worker throttling headers

The legacy job connection installs a report handler even when the optional redirect handler is disabled. The Run Service connection takes a different branch. The queue object exists before the connection starts and the root execution context subscribes later. A valid early report reaches the queue without updating the root's delay counter.

The SDK looks up `X-RateLimit-Delay` and `X-RateLimit-Reset` on the returned response. It tests whether each **first** value is nonempty. A blank first value of length zero suppresses parsing even if a later value is valid. A space passes that gate. The handler has no extra status-code or positivity check.

The delay is parsed first as a double in seconds and converted to a TimeSpan. The reset is a signed Int32 Unix epoch in seconds. A parse or conversion exception propagates before the reporter runs. The callback carries both values, but only the delay contributes to the warning.

The model takes the ordered results of HTTP header lookup, with absent keys represented by empty lists. It takes parse success, duration ticks, epoch seconds and the queue's subscriber snapshot as observations. It leaves culture, floating-point parsing, date construction, logging failures and subscription timing to the runtime.
