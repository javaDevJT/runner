# File subjects

Relative declarations resolve against the GitHub workspace. An empty or missing workspace falls back to the current directory. Absolute declarations in a job container must translate to a different host path. The [mapping owner](../subject_mounts/README.md) is fixed by the command manager's caller.

The worker probes the path, distinguishes a directory from a missing path and checks the attributes again before opening a file. Missing inputs and unmapped container paths become line errors. Attribute, open and read exceptions escape the parser's exception wrapper. An empty host basename is a constructor failure.

The host supplies the resolved path and hash bytes. The model takes the name from the last component of that host path and formats the supplied SHA-256 result with the `sha256:` prefix and two lower-case hex characters per byte. It also connects the [line outcomes](../subject_lines/README.md) to the [merge input](../subject_history/README.md). It does not prove namespace setup, path canonicalization, file identity, read stability or hashing. Linux descriptor pinning and mounted-path containment are separate local safeguards.
