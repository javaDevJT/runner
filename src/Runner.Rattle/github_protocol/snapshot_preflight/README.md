# Image preflight and post order

A failed evaluation aborts setup. An absent request skips preflight. A present request checks the hosted-runner and image-generation gates independently. Their job flags use the host's trimmed Boolean parser. The process variable also accepts `1` and `$true` without trimming.

When enabled, the hosted check runs only if `system.runnerEnvironment` exists and is nonempty. A mismatch stops before the pool observation. Otherwise the worker observes image generation even if the pool gate is off. The last two results identify attempted debug calls. Whether the logger emits them depends on its own settings.

The custom-image step enters the post stack before the completion hook. The returned list models pop order for that pair. False is the completion hook and true is the image step. Other post actions pushed later can precede both. A setup error returns no list. Each runner extension gets a display name, runner type and normalized action for [step telemetry](../step_telemetry/README.md).
