# Container fields

[ContainerInfo](sources.tsv) splits a user volume on all colons. Two words ending in `ro` mean an anonymous read-only target. Three words always include a source and a target. Other lengths retain the original string as the target. The [hook adapter](../../src/container_hooks.rt) forwards the source, target, read-only flag and raw input. Docker omits an empty source even when it was explicitly supplied. The split, shell quoting and host path translation are observations.

The Linux [Docker action reader](../../src/container_action.rt) validates workspace and temporary paths, variable names and NUL-free values. The action CLI and [hook payload](../../src/worker.rt) use the five directory mounts in the [translation contract](../action_mounts/README.md). Only the pinned runner adds the Docker socket as a system mount. The [job-container script path](../../src/job_containers.rt) uses the host's temporary directory stripped of trailing slashes.

The argument contract pairs the C# option's explicit value, if present, with the Linux action reader's choice for each entry. `None` on the Linux side rejects the input. `Some(false)` reserves HOME, GITHUB_WORKSPACE and seven file keys for runner-generated options. A regular action option carries only a key. The process environment supplies the translated value. Automatic CI flags and the final environment are separate.

The [file command](../command_files/README.md) can defer writes. The Linux [environment update](../../src/main.rt) also skips keys owned by the runner. The policy takes this ownership bit from the host. Its block decision is specified over ASCII casing and precedes ownership. Host environment installation and child-process visibility require separate checks.
