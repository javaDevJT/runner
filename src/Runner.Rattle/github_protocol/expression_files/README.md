# The worker's hashFiles helper

After parsing a call of one through 255 arguments, the C# worker requires a dictionary in `github`. It reads `host-workspace` first. An absent key enables the `workspace` fallback. A present value of the wrong type fails even if a second workspace is available.

Each reached argument is converted to text. Only a leading option can enable symbolic links. The helper gets a `patterns` variable with LF separators on Linux. Empty patterns contribute separators. A sole `--follow-symbolic-links` gives an empty `patterns` value. The explicit `followSymbolicLinks=true` entry exists only when requested. The culture-sensitive prefix test comes from the host. The option spelling uses ASCII case folding.

The caller resolves its internal Node 24 runtime and the bundled `hashFiles` script. It waits up to 120 seconds. The callback reads complete markers on stderr. On success [the two readers](../record_fields/README.md) differ for missing, malformed or repeated marker payloads. Both reject worker timeout and nonzero exit. This covers the worker invocation and observation of the helper. Filesystem traversal, environment inheritance, the helper's computation, and the local workspace and 64 KiB argument guards are outside the model.
