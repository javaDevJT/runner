# Workspace cleanup order

[Preparation](src/lib.rt) reads the clean option without trimming and compares the three ASCII keywords case-insensitively.

| Option | Selection in source order |
| --- | --- |
| `all` | Delete and ensure the pipeline directory, then do the same for the workspace |
| `resources` | Delete and ensure each repository directory from the tracking record |
| `outputs` | Enumerate the pipeline's direct child directories and remove the tracked paths from that list. Delete every remaining directory |
| Missing or unknown | Ensure pipeline and workspace, preserving existing directories |

The `outputs` branch does no preliminary creation. A missing pipeline can fail enumeration even when the tracking file has just been written. Files do not enter the list. Exact path equality determines removal. Tracking `/w/r/nested/sub` alone does not remove its parent `/w/r/nested` from the deletion list.

The policy works on identity tokens for exact paths produced by [workspace setup](../workspace_paths/README.md). Its operation list describes the intended order before I/O failures. Each operation separately records whether deletion or creation was attempted and whether it succeeded. A failed deletion prevents creation. These proofs do not authorize deletion or establish confinement, symlink safety or atomicity.
