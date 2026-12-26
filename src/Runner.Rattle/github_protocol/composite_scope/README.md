# Nested action scopes

The composite creates a child scope from the [fully qualified name](../step_scope/README.md). Only a missing or empty result triggers a fresh `__` plus a GUID. A missing name under a nonempty parent still produces a trailing dot. Local container setup steps use separate generated names and precede action children.

A root post step has no scope or context name of its own. Its embedded steps read the main action's scope when supplied. A nested post action carries that sibling path one level deeper. The final output evaluation of the enclosing action always reads its own child scope. The [post proof](proofs/Lib.antt) exhibits both destinations in one call.

Every embedded child starts with a copy of the root expression entries. With `FixEmbeddedGitHubContext`, the creator replaces the GitHub entry with a shallow copy from the immediate parent. Without the flag, the action handler shallow-copies the child's inherited GitHub entry instead. Regular children also receive inputs, the scoped steps dictionary and `github.action_path`. Setup steps skip this overlay. The Boolean from `origin` identifies whether the overlay runs. The copy is shallow, so this does not establish isolation of mutable nested values.
