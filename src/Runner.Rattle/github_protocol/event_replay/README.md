# Repeated event file writes

The [action runner](sources.tsv) calls the webhook writer before the
handler at every reached action stage. Calling it once for a combined
pre and main sequence can expose a pre-step edit to the main step.
The [history proof](proofs/Lib.antt) shows that a successful main
write restores the supplied payload after **any** intervening edit.
Equal payload identities still produce separate write effects.

A visit describes an actual invocation, a skipped call or an observed
external file change. For a call the inputs are stage, directory
success, typed event, write success and the identity of the selected
bytes. The identity comes from [content selection](../event_encoding/README.md).
It can represent an empty string. Absence is a separate event kind.

The [invariant](proofs/Invariants.antt) preserves the entire ordered
trace and final known contents for arbitrary histories. A failed write
leaves the file contents unknown. The model does not infer atomic
replacement from an unmodified context path or choose a scheduler.
It assumes one file and a supplied order of observations. It makes
no ordering claim about concurrent writers or different temporary
directories.
