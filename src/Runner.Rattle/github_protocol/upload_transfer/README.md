# From the server catalog to the uploaded range

The [plugin exchange](src/lib.rt) uses a stable file-container resource
catalog. It composes [version negotiation](../upload_catalog/README.md),
[compression staging](../upload_entry/README.md) and the existing
[byte-range model](../file_upload/README.md). A nonempty upload calls
the version helper in each overload. An empty PUT skips both of those
calls and still negotiates its request version.

The [proofs](proofs/Lib.antt) send the same two input bytes through two
different catalog revisions. Only the second uses the supplied shorter
compression result. The examples verify both byte endpoints, the body,
empty project scope and the original length header. The compressed bytes
are an abstract successful result. No encoding or network side effects
are assumed by the proof.

A missing packet denotes either failure before submission or an index
beyond the stream. The number of version probes applies to the upload
as a whole, independent of the queried index.
