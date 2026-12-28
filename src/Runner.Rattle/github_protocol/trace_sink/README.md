# Template trace writers

The default writer can turn a template error into an execution error.
The feature flag routes it to debug instead. The prior attempt to store
the validation error is independent of that choice and of the debug flag.
This model assumes the formatted text was constructed successfully and
tracks one entry at the point where it reaches the validation collection.

The condition writer traces all three levels to the host. Only Info
appends a line to its private buffer. A cancellation retest has no
execution context, so it never contributes debug output. A buffer update
alone does not send the trace to GitHub.

The [proofs](proofs/Lib.antt) combine the [entry limit](../template_location/README.md)
and the [debug splitter](../command_debug/README.md). The input for the
latter is already masked. Formatting, exceptions raised by observers and
the host's trace settings are separate obligations.
