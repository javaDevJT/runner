# The next batch spans sibling composites

With batch resolution enabled, a parent gathers embedded actions from all repository actions at the current level. A child keeps the original order in that list after any self-repository substitution. A single resolution call sees the eligible keys across sibling composites, before the recursive calls for each parent.

The state pairs ordered keys with the first action for each key. The [concatenation proof](proofs/Lib.antt) covers any number of rows. Dividing the input at a parent boundary preserves the result when the second part inherits both pending lists and the same resolved dictionary. Starting an independent request per parent can change the number of requests, the selected paths and when a missing key is detected.

Each row contains a local flag, repository name, revision and original action identifier. The inputs are valid repository references after substitution. The [key rule](../resolution_policy/README.md) ignores the action path. The [preview rule](../action_lookahead/README.md) explains when these results enter the resolver and how a later per-parent check can still find an omitted key.

The Linux worker snapshot prepares nested actions as each manifest loads. A joint preview across sibling manifests is a reference requirement for the batch path. A successful key selection proof alone does not establish the worker's request grouping.
