# Action preparation errors

The two recursive preparation paths share three typed catches. Both a
setup task and a just-in-time local composite can reach these catches.
The [action result](../action_failures/README.md) numbering is a local
representation of exception identity.

| Code | Exception | Category | Message |
| --- | --- | --- | --- |
| 2 | FailedToResolveActionDownloadInfoException | `resolve_action` | Inner, else outer |
| 5 | FailedToDownloadActionException | `error_download_action` | Inner, else outer |
| 6 | InvalidActionArchiveException | `invalid_action_download` | Outer |

Each catch calls `InfrastructureError`, marks the context failed and
rethrows. This contract selects the issue input before any masking,
truncation, retention limit or history update. An empty inner message
still wins over a nonempty wrapper. The annotation conversion can drop
that issue later. The theorem does not grant permission to display raw
exception text. Reference messages in these functions are opaque inputs.
