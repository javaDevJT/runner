# Bounding a collector before replay

The source adds direct issues before replaying embedded issues. The
Linux worker also bounds the pending collector. For one severity, the
owner has at most ten slots left, so it can never use a pending entry
beyond the tenth.

The nested-prefix theorem takes arbitrary ordered identifiers and
arbitrary limits. It proves that taking a smaller prefix of a larger
prefix always returns the smaller prefix of the original list. Applying
it to the [owner budgets](../issue_replay/README.md) shows that dropping
the tail early preserves both the identities and order of retained rows.

The second theorem applies the [worker limit](../issue_policy/README.md)
to each row's zero-based rank within its severity. For every rank and
every set of owner counts this mask equals the result without a pending
cap. Both masks reject unknown severities. Scanning in encounter order
therefore preserves interleaved error, warning and notice positions.
Counters are per owner and per severity. This result does not justify
dropping pending entries across owners or applying the cap to log lines.
