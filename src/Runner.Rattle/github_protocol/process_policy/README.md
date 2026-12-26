# Linux process decisions and visible step status

[Step completion](../job_outcomes/README.md) and the [Linux exit policy](../../policy/src/lib.rt) have distinct outputs. For an executed step the job retains a nonzero process exit exactly when the published conclusion is failed. A continued failure still has a failed outcome. Cancellation leaves both outcome and conclusion canceled and contributes no process failure. The coordinator handles job cancellation separately.

The [reference](sources.tsv) evaluates a step timeout to signed 32-bit minutes, catches expression errors and arms a timer only for positive values. A child can inherit **zero remaining** time after expiration. This differs from an unspecified parent timer. The Linux conversion takes unsigned minutes and rejects a duration that overflows its seconds field. For every representable positive conversion the seconds match. The proof takes the evaluator and elapsed-time observations as inputs. It does not validate the host expression evaluator, cancellation clock or platform timer limits.

A background step starts after a semaphore slot becomes available. The slot proof uses the configured positive Int32 count or ten, checks the production capacity rule and counts a start only if it succeeds. It leaves completion order, polling and the host launch result to the caller.

The cleanup proof returns two decisions about a candidate. The SDK compares PID and name with an initial snapshot, skips itself and checks the job marker. The Linux guard receives live adopted children, requires a matching marker and excludes special and out-of-range PIDs. The two sets can differ. The model assumes an observed ownership check, process state and marker comparison. The operating system performs termination.
