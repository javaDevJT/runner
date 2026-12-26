# Relocating a checkout

The two built-in checkout plugins use the same preparation sequence. A missing or empty repository input selects the workflow repository. The caller checks both workspace directories, counts nonempty components after splitting the repository on `/`, and [resolves the destination](../workspace_resolution/README.md) before deciding which repository to relocate.

ASCII repository names compare without regard to case. Linux locations compare by exact bytes after stripping slashes at both ends. Internal slashes, backslashes and case remain significant. Another repository proceeds directly to retrieval. The workflow repository emits the [internal workspace command](../workspace_command/README.md) even when its location is unchanged.

For a move, the staging probe starts at `_1` in the temporary directory. An exception raises a warning and triggers deletion of the destination. A successful deletion permits the command and retrieval to continue. If deletion throws, the command is unreachable. The return tuple records attempts and continuation assuming diagnostic output succeeds.

The finite probe trace models representable positive staging numbers. It does not predict directory races. Deletion, creation, renaming, checkout execution and the command transport remain effects. This plugin path is separate from JavaScript checkout actions.
