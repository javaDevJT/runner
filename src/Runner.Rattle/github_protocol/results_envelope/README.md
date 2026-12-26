# Results upload arguments and wire fields

The queue snapshots the plan ID and job timeline record ID as strings.
It also retains the individual record GUID. A summary or step log
forwards all three. The job-log and diagnostic methods have no step
parameter. The local name stays in the queue. The uploader takes the
path, and every call here uses the default cancellation token.
The [dispatch contract](../results_bridge/README.md) determines when
these argument transfers are reached.

For logs the signature order is `finalize`, `firstBlock`, `lineCount`.
The latter is a signed 64-bit field and reaches the metadata request
unchanged. Negative examples test the type boundary. They are outside
the ordinary nonnegative counts provided by the log writer.
Only a final log sends metadata. The summary instead reports the
observed file length on every successful upload. Diagnostics have no
completion RPC.

The two projections intentionally have different shapes. The signed
URL request carries only backend identifiers. The
[metadata call](../uploads/README.md) also carries the UTC upload
timestamp and one of the byte or line measurements. The time argument
is the SDK's invariant string at metadata creation. The size observation
is the one taken before opening the summary stream. Filesystem races,
date formatting, JSON member spelling and the actual storage transfer
are separate from the argument proofs.
