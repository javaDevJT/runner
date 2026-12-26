# Action repository and ref

[ActionRunner](sources.tsv) sets `github.action_repository` and then
`github.action_ref` after the [event writer](../webhook_payload/README.md)
returns. Both setters run before either branch of input evaluation.
The pair is explicit even when both values are empty. A missing event
returns normally. A conversion or write exception prevents the setters.

The [resolution rules](../uses_policy/README.md) supply the effective
reference. A resolved `$/` action is a GitHub repository action. A
local `self` reference clears the two strings. An ordinary external
repository contributes its name without a subdirectory and the action
ref. The alias comparison assumes the SDK's ASCII identifiers. The
caller supplies strings with null normalized to the empty string.

The [production selector](../../workflow_rules/src/lib.rt) chooses
the strings, and the [allowlist](../capabilities/README.md) admits
both keys. The [visibility model](../action_history/README.md) tracks
who sees a completed assignment. The proofs exclude partially failed
setters and host process environment construction.
