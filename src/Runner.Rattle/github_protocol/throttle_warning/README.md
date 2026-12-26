# Throttling warnings on the root execution context

A subscribed [header report](../throttle_headers/README.md) adds the converted integer millisecond delay to a signed 64-bit counter. The callback tests the current value after the atomic addition. Exactly 10,000 ms is silent. A higher value generates a warning unless a previous callback has already marked it reported. The callback sets that bit **after** the warning returns. The reset epoch does not control either warning.

Completion reads the total again. If still above 10,000 ms, the job produces a second message with the total number of seconds. For serialized reports a positive crossing followed by a negative adjustment can produce an immediate warning and no final message. The fold includes this case. It also models fixed-width addition.

The atomic counter does not serialize the flag check, warning write and flag assignment. Two concurrent callbacks can both see the flag clear. The per-read selector describes each observation. The sequence theorem assumes serialized callbacks, successful logging and a single completion. It does not establish an at-most-once guarantee for racing callbacks.

Both messages pass through the normal [issue and log path](../redaction/README.md). The root record keeps at most ten warnings. The warning can still reach the log and queue another timeline update after the record reaches its limit.

The caller supplies the integer result of `Convert.ToInt64(TimeSpan.TotalMilliseconds)`, the formatted final duration, the issue count and whether the masked text is nonempty. Floating-point conversion, duration overflow or formatting failure, scheduling and network delivery are outside these contracts.
