# Docker action environment paths

Every environment variable value goes through the action container’s translator. This is a distinct operation from [reading artifact declarations](../subject_mounts/README.md) through a job container. The pinned action handler mounts the Docker socket without a path translation rule. The Linux port omits that volume.

The Linux branch checks equality or a prefix followed by a slash and preserves the suffix including that slash. The production selector compares bytes at a nonempty root. That captures ordinary Linux path spelling. The original uses the framework's parameterless string prefix comparison, which may depend on the current culture. Empty roots and possible cultural equivalences are outside the equivalence claim.

The five mounts are registered as temporary directory, home, workflow files, file commands and workspace. Each insertion goes to the front. Workspace wins any tie, even if an earlier match has a longer pathname. `select` checks all five actual comparisons and the chosen area. `directory` checks its spelling independently of the lookup table. `rewrite` checks the untouched suffix and refusal to match an empty root.
