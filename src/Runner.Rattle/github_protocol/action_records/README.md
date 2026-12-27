# Action resolution and download messages

The runner appends General job telemetry. The message contains the prefix `resolve_download_actions_telemetry:` followed by a compact object with `operation` first and `result` second. Resolution uses `resolve_actions` and download uses `download_action`. A terminal exception contributes its simple class name. [Operation boundaries](../resolution_events/README.md) determine whether there is a record at all.

The replacement worker accepts only a finite result vocabulary. The contract fixes every UTF-8 byte of those values and rejects all other codes. The selected pair determines the entire message before masking. Repository identifiers, action arguments, error bodies and exception details do not participate in formatting. Neither this guarantee nor the projection of the original concatenation applies to an arbitrary writer outside the checked functions.

| Local code | Result before masking |
| --- | --- |
| 0 | `succeeded` |
| 1 | `UnresolvableActionDownloadInfoException` |
| 2 | `FailedToResolveActionDownloadInfoException` |
| 3 | `ArgumentNullException` |
| 4 | `AccessDeniedException` |
| 5 | `FailedToDownloadActionException` |
| 6 | `InvalidActionArchiveException` |
| 7 | `InvalidOperationException` |
| 8 | `OperationCanceledException` |

[Failure selection](../action_failures/README.md) distinguishes observed exceptions from local classifications. The original can record additional exception types. Delivery takes the **final masked copy** and selects the General type for Run Service. The legacy event omits that default enum field. The theorem assumes the masked input is supplied by the caller.
