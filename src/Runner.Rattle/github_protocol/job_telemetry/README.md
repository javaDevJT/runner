# Job telemetry at completion

The worker starts with an empty list. It appends queue messages after a
successful shutdown, then cleans up the temporary directory. A failed
queue contributes no messages. The failure also enters the job result
merge on the legacy path.

| Sender | Job telemetry |
| --- | --- |
| Listener forcing failure | Absent for either protocol |
| Legacy worker before plan version 8 | No completion event. Skip file import and masking. |
| Legacy worker raising the event | `jobTelemetry` contains the list, even when empty. General has no type property. The remaining enum values use `actionCommand` and `connectivityCheck`. |
| Run Service worker | Omit `telemetry` when empty. Each type is a string such as `General`, `ActionCommand` or `ConnectivityCheck`. |

The worker tries to add one General message containing the entire decoded
`.telemetry` file from the diagnostic directory. This happens even for an
empty file. Insertion precedes deletion. A failed deletion leaves that
message in the list. A missing file or unsuccessful read contributes none.

Every message then passes through the secret masker. The model takes a
masking result for the selected occurrence and proves that this value is
the only message sent. It leaves the accuracy of mask matches, file reads,
actual serialization and producer scheduling at the host boundary. Separate
[redaction](../redaction/README.md) and [completion](../completion/README.md)
contracts cover replacement boundaries and step telemetry.
