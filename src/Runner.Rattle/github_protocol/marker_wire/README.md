# Composite marker wire format

The worker checks the job Boolean, then the process variable when needed.
A true job setting short-circuits the check. The process parser accepts
the same ASCII truthy forms as `StringUtil.ConvertToBoolean` with a false
default. The parent writes a start record after attempting display
evaluation and starts the stopwatch afterwards.

Both lines carry the fully qualified ID, including its parent scope.
Only the start carries the sanitized display field. The end record uses
the four lowercase `ActionResult` spellings, including `cancelled`, and
the elapsed milliseconds in decimal. The model collapses a disabled
close and a failed label conversion to no complete bytes. The path and
the input pair distinguish those causes. It does not claim that a
conversion exception is swallowed.

Inputs are after display projection and text encoding. These are the
command bytes presented to parent output, before masking, newline
insertion, upload or possible loss during shutdown.
