# File-container download retries

This is the built-in artifact plugin. The [item query](../artifacts/README.md)
has its own retry budget. After listing, the plugin visits items in path
order. The host supplies the case-insensitive prefix result and the file
length. A bad prefix or an unsupported kind stops preparation. Folders and
zero-length files need no download. Up to the smaller of the remaining
file count and processor count run concurrently.

Each [file](src/lib.rt) gets at most **three attempts**. Cancellation
at dequeue prevents all three. File creation precedes the SDK call
on every attempt. An open error can therefore consume an attempt without
a GET. A successful open truncates any partial file from an earlier GET.
An exception counts as cancellation only for an operation-canceled
exception with a signaled token. The randomized wait accepts 10,000
through 29,999 milliseconds and takes no cancellation token.

The SDK replaces the negotiated Accept header with
`application/octet-stream`, `api-version=1.0` and `res-version=1`.
A complete download requires an accepted binary response, optional gzip
decoding, a full copy and a successful flush. The trace counts attempted
opens and calls to the SDK. Its counts exclude lower-level HTTP retries.

## Why there is no fourth attempt

The C# download branch announces a second batch for failed files. Its first
five-second wait reads `_uploadCancellationTokenSource.Token`. The
[download entry point](sources.tsv) creates a new client and initializes
only `_downloadCancellationTokenSource`. The upload source is null on
that path. `plugin` therefore returns `MissingUploadSource` on any
recorded failure. The [examples](proofs/Lib.antt) distinguish this case
from a caller with a live upload token. Capturing this defect gives a
maintainer a precise decision to review when improving the behavior.
