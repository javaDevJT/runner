# Worker telemetry and the completion APIs

The [binding](src/lib.rt) connects the shipping wire selectors to the
[independent job model](../job_telemetry/README.md). It follows the
**inner job message**. A controller, listener pool, migration flag and
outer reference never select the completion schema here.

| Worker destination | List property | Example type | Empty list |
| --- | --- | --- | --- |
| Run Service | `telemetry` | `ActionCommand` | Omitted |
| Legacy plan event from version 8 | `jobTelemetry` | `actionCommand` | Present |
| Older plan, or forced listener completion | Absent | Absent | Absent |

An entry has `message` and normally `type`. The default enum value
`General` loses its type field on the legacy route. It remains a string on
the Run Service route. Empty masked messages are still non-null. The
three declared enum values determine the full domain of the type proof.

The [command history](../command_history/README.md) selects a slot.
The raw string can establish that the slot exists. The only text allowed
in the resulting message is the last masking result for that slot. This
is a data-flow property. It cannot show whether the host registered every
secret or found every match. See the [source inventory](../telemetry.tsv)
for producers that can carry sensitive input. The legacy step list is
independent of these job records.
