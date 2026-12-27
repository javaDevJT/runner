# Which container hook reply members have effects

| Command | Typed reply | Non-null state | Context |
| --- | --- | --- | --- |
| prepare_job | PrepareJobResponse | Save before projection | Apply container, then services |
| run_container_step | HookResponse | Save | Ignore |
| run_script_step | HookResponse | Save | Ignore |
| cleanup_job | HookResponse | Discard | Ignore |

All four commands load a typed reply when a response file exists.
State must decode as an optional JSON object even during cleanup. Only
preparation decodes `context` and `isAlpine`. It checks the shape of both
even for a services-only job, where the Alpine flag is optional. Other
commands ignore those extra fields in syntax-valid responses. Invalid
JSON and typed decoding errors are separate observations.

The [response reader](../hook_execution/README.md) handles deletion
and the required reply and Alpine checks. The [context projector](../hook_context/README.md)
records the first failed write. An omitted services array starts as an
empty list. Explicit null fails on the first access to its count. Absence
of the entire context bypasses both. The model receives the ordered
typed rows and treats JSON parsing, CLR conversion and I/O as boundaries.
Null state preserves an older state.
