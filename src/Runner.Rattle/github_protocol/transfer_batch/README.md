# Parallel artifact transfers

A nonempty upload may launch two workers for one file. A download uses
at most one worker per file. The [entry contracts](src/lib.rt) include
the early return for an empty batch, which precedes the stale queue guard.

A successful group wait starts the merge in task creation order. For an
upload the [worker join](../upload_attempts/README.md) also accumulates the
byte count. A download concatenates each worker's failed file IDs, including
duplicates. A failed group wait or merge skips the explicit monitor signal.
The [proofs](proofs/Lib.antt) distinguish a monitor fault after that signal
from a worker fault and from [recorded failures](../file_download/README.md)
returned to the caller. They assume the observed outcomes of the tasks and
leave their scheduling, cancellation and eventual termination to the host.
