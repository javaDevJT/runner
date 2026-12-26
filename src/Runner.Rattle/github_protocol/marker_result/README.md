# Composite end markers

`RunStepsAsync` evaluates the display before the child condition. An
environment-evaluation error calls `SetStepConclusion`, which updates
the shared steps context and still proceeds to the marker and condition.
Skip and condition error set the conclusion directly and bypass the
later result merge. Only skipped forces zero elapsed time.

A normal return defaults a missing result to success. The fallback in
`finally` defaults it to failure, preserving any values already present.
Both prefer an explicit outcome over the result. The continuation proof
connects `ApplyContinueOnError` to that pair. A continued failure can
therefore be reported as failure followed by success.

The emergency input means control reaches the fallback test after
starting the timer and disposing any registration, without a recorded
end. The model describes the attempted close. Timer reads, partial log
writes, exceptions during disposal and failure of the fallback itself
are outside this decision.
