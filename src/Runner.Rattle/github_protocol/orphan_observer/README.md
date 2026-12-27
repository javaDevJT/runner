# From an observed environment to a termination request

The original Linux worker uses the presence of the procfs directory as
the branch condition. A failed environment file read is caught by the
worker and logged as a warning. It does not trigger a second lookup.
An unavailable directory selects the separate `ps` path. A nonzero
process exit and a thrown exception have different warning outcomes.

The decision consumes the comparison of the selected value with the
job-specific marker. Only observed values have such a comparison.
The four effects separate a requested read, a read failure, a termination
request and a failed termination. Effects for a skipped process remain
empty even when the supplied hypothetical observation is a failure.

These claims concern the original Linux process lookup. They describe
observations and requests without authorizing any process operation.
The replacement's local child-ownership policy is deliberately separate.
