# Linux archive errors in download telemetry

The worker first runs tar. Its exit status takes precedence over any partial contents. After a successful extraction the pinned runner counts immediate directories, then copies the single directory and writes a completion marker.

| Observation | Code in the local worker | Result sent by the failure path |
| --- | --- | --- |
| The tar command returned a nonzero exit code | 6 | `InvalidActionArchiveException` |
| The command succeeded and the directory count is zero or greater than one | 7 | `InvalidOperationException` |
| Exactly one directory and all checks pass | 0 | Continue, with no failure record here |

The [production selector](../../archive_rules/src/lib.rt) receives the stage on a failed path. `layout` proves its agreement with the upstream rule for every tar result and directory count. `checked` separates the local safeguards. Listing failures such as a forbidden member give 6. Extra entries such as a loose file beside the directory, or an inconsistent extracted link, give 7 after unpacking. The original directory count alone does not reject the loose file.

`report` composes the selected failure with [download telemetry](../action_records/README.md). The record contains the operation and exception type only. The filesystem observations, command execution and eventual success of copying, marking or delivering the event remain external.
