# Checkout tracking updates

The worker registers `internal-set-repo-path` only for the duration of the built-in plugin handler, disabling it in a finally block. The [command check](src/lib.rt) uses the existing [command registry](../commands/README.md) after parsing and pause handling. Both `repoFullName` and `workspaceRepo` must have nonempty values. Only `1`, `true` or `$true`, ignoring ASCII case and without trimming, select the workspace.

The original workflow repository locates the [tracking file](../workspace_tracking/README.md). The repository named by the command selects an entry within that file, using ordinal case-insensitive lookup. A missing file is an error. The lexical prefix test appends a slash to the pipeline root. Thus `/w/r` fails for root `/w/r`, while `/w/r/` passes. This string test alone cannot establish filesystem containment.

The worker stores the work-relative path with trailing slashes removed and refreshes that repository's timestamp. If requested, it changes the saved workspace field and sets `github.workspace` to the original command path, leaving `runner.workspace` and `github.host-workspace` alone. A subsequent save failure can therefore leave the current context changed.

The caller supplies the loaded record, prior repository membership, the byte boundary corresponding to the .NET work-root offset and the actual persistence result. The prefix proof covers ordinary ASCII path comparisons. A production implementation still needs independent path and filesystem safety checks.
