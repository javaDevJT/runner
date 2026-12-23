# VSS response and exception classification

The [response contract](src/lib.rt) checks both production status
selectors against separate, source-derived expectations.
The ordinary set is 429, 502, 503 and 504. The [token client](../oauth/README.md)
adds 500. A response carrying the host-offline header vetoes another
send in either case, including the extra token-client status.

A request exception enters a different path. The SDK walks the outer
exception and its inner causes. An embedded HTTP status is checked
against the status set alone. A different status can still have a
transient WebException reason. Socket exceptions are classified before
native errors. The stream arm needs both a native inner exception and
the specific TLS write stack frame. The production curl selector is
checked against all 13 transient codes. Local failures stay separate.

The finite-list [invariant](proofs/Invariants.antt) keeps the aggregate
decision unchanged while nonmatching wrappers are skipped. The host
supplies exception types, the write-frame observation and extracted
codes. A top-level timeout escapes the [retry handler](../transport/README.md)
before the cause walk. Whether another send actually occurs still
depends on cancellation and the remaining budget.
