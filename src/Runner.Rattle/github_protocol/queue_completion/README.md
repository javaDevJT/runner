# Normal job completion after shutdown

The input identifies the service, optional explicit result, stored
result, queue ownership and a failure in the [shutdown sequence](../queue_shutdown/README.md).
Worker and queue message counts and a file-read result describe the
available sources for [job telemetry](../job_telemetry/README.md).

| Completion channel | On failed queue shutdown | Normal worker request |
| --- | --- | --- |
| Run Service | Keep the result, drop queue messages | CompleteJob with URL, steps, annotations and optional telemetry |
| Legacy plan version 8 or newer | Merge failure, drop queue messages | JobCompleted with environment and both telemetry lists |
| Older legacy plan | Merge failure, drop queue messages | No worker request, the listener owns the finish request |

A canceled, skipped or abandoned result survives the legacy merge.
A suppressed event does not remove that result from the worker's
return value. The proof follows the worker's normal packet fields,
including outputs. It deliberately selects the normal constructor
even if the last queue operation threw. Listener crash handling is a
separate [completion path](../completion/README.md).

The packet carries opaque logical values. An input message string
represents the list remaining after the indicated sources were
concatenated and masked. Observation of a stage failure excludes
exceptions during the later assembly of the message itself.
