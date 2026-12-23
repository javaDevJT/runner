# Action failures that become telemetry

The Launch V2 reader turns a decoded 422 into an unresolvable action. Failure while reading that error stays on the ordinary exception path. A 429 suppresses retries and the outer resolver wraps it. Launch V1 reads the normal schema. The Linux implementation additionally rejects unsuccessful HTTP replies before credential use. These functions apply to already failed exchanges. A local status of zero represents an error without an applicable HTTP code.

Attempts start at one. A zero attempt or a retry in progress contributes no terminal category. A null returned collection or a missing actions dictionary triggers ArgumentNullException outside the retry loop. A null Launch body or null item that fails conversion earlier takes the exception path instead. An existing empty dictionary passes that null check, and a lookup may still fail later.

For a failed download, 403 retains access denial and 404 bypasses retry but becomes a wrapped failure. On Linux a nonzero tar exit produces InvalidActionArchiveException. A successful extraction with anything other than one immediate directory produces InvalidOperationException. The classifier for the original layout is independent of the replacement worker's stricter bounds and extraction error mapping.

The original records the simple CLR name of the exception leaving the outer call. Code 8 in the local policy normalizes a cancellation signal to OperationCanceledException. A canceled job can have a different in-flight exception or a derived cancellation type. The [original exception projection](../resolution_events/README.md) retains that observed name. This proof does not infer the runtime class from a cancellation flag.
