# Completion timing at the outer catch clause

The [source loops](../queue_retry/README.md) separately specify
the next action and the wait that precedes it. This proof compares
the published delay policy and send budget with each source channel
over all typed failures, attempts and timer samples. The returned
tuple contains the C# action, the C# delay, the native delay and
permission for one more send. Delays are in milliseconds.

The first four generic failures wait and retry. The fifth waits and
raises the aggregate. The input is one-based. An impossible attempt
returns no transition. A [legacy typed stop](../completion_types/README.md)
ends either loop immediately, with distinct caller outcomes.

The equality theorem holds with no stop request. C# uses an
uncancelled delay here. Suppressing that wait during shutdown is an
explicit native adaptation. The proof covers decisions given the
observed exception. It cannot force an HTTP response or the passage
of wall-clock time.
