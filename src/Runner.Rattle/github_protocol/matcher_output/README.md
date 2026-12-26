# Problem matcher output

A [matched line](../matcher_state/README.md) can produce a job issue.
The [mapping](sources.tsv) separates a successful regex match from the
decision to publish. Even a discarded match clears other owners' partial
state. The first accepted issue stops matching that line. Its log override
is the line given to the matchers, while its message is the captured text.
A handled workflow command bypasses this path. A matcher may make three
attempts after individual regex timeouts. The third timeout removes that
instance from the current output manager. A positive job variable for
`GITHUB_ACTIONS_RUNNER_ISSUE_MATCHER_TIMEOUT` wins over the environment,
then the runner defaults to one second.

The [contracts](src/lib.rt) assume parsed duration and decimal input,
the observed .NET whitespace predicate and a normalized file system.
They enforce the signed upper limit of `NumberStyles.None` coordinates
and pass supported severities into [completion](../completion/README.md).
A missing severity means error. Blank messages and unsupported severities
suppress the issue. A nonblank code is trimmed. A missing, invalid or
unrelated file drops only the file property.

An absolute file path or absolute `fromPath` directory may need
translation from a container. A workspace-relative result already
uses host coordinates. The search checks the parent chain through
depth 50 by default, clears a cache above 100 entries and stops at the
first existing `.git/config`. The web spelling has no `.git` suffix.
The SSH spelling includes it. The SDK compares trimmed config lines
ignoring case. System URI parsing, filesystem contents, regex execution,
timeout delivery and callback ordering remain external observations.
