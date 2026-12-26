# Which action fields a step observes

The [source map](sources.tsv) follows three fields in one GitHub
context. Their handles stand for `action`, `action_repository` and
`action_ref`, in that order. A handle can identify a missing value.
An empty string always has a different handle from a missing field.
The model observes the two setters together after both have completed.

| Point in execution | Name | Repository and ref |
| --- | --- | --- |
| Entry to a top-level action, before step environment and condition | Current | Previous shared pair |
| Skipped action, or failure before the setters | Current | Previous shared pair |
| Foreground action after the setters | Current | New pair, including two empty strings for a local action |
| Background action after the setters | Current on its copy | New pair on its copy |
| Next top-level action evaluating its environment | Next | Last shared pair |

The [history theorem](proofs/Lib.antt) permits splitting the ordered
sequence at any boundary. `None` for the name denotes a non-action
step. A reached setter with a null input still creates string context
data. A missing pair denotes setters that were never reached. Handles
come from the observed context and reference resolution. The proof
compares their identities without reading files or evaluating expressions.

[Embedded scopes](../composite_scope/README.md) inherit the fields
from either the root or the parent. An ordinary nested action gets a
private shallow copy and its own `action_path`. A setup child follows
a separate path. The model covers these top-level key replacements,
excluding mutations inside shared objects, intermediate exceptions
between setters and concurrent readers outside the step schedule.
