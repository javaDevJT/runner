# Fields visible in the Linux runner context

After copying job context data the worker installs a new `RunnerContext`. Earlier `runner` fields cannot extend this dictionary. The model treats the input as opaque bytes, then proves the order for any incoming value. Successful normal setup gives the following sequence. The numeric IDs belong to the verified Linux implementation.

| ID | Expression property | Child environment | Source |
| --- | --- | --- | --- |
| 0 | `debug` | `RUNNER_DEBUG` | Only when step debugging is enabled, with value `1` |
| 1 | `os` | `RUNNER_OS` | `Linux` |
| 2 | `arch` | `RUNNER_ARCH` | `X64` |
| 3 | `name` | `RUNNER_NAME` | Configured agent name |
| 4 | `environment` | `RUNNER_ENVIRONMENT` | `system.runnerEnvironment` when present, including a present null string converted to empty |
| 5 | `tool_cache` | `RUNNER_TOOL_CACHE` | [Tool cache](../tool_context/README.md) after creation |
| 6 | `temp` | `RUNNER_TEMP` | Temporary path before cleanup |
| 7 | `workspace` | `RUNNER_WORKSPACE` | Pipeline directory after workspace preparation |

The workspace belongs to the pipeline and can differ from the checkout in `github.workspace`. The standalone projection omits both tool cache and workspace only when the native invocation has no pipeline. The pinned job setup always supplies both on success. The list is observable in object iteration and serialization. Process environment order is outside this contract.

The order theorem directly calls the production selector. The string and key projections specify what its IDs mean. They assume successful setup, a Linux x64 target, converted variables and ordinary handler export before any container path translation. Full context decoding and operating system calls remain external.
