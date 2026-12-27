# Working on the Linux x64 runner

- Read [the development guide](../docs/contribute.md) and [compatibility matrix](../docs/runner-compatibility.md). Preserve the packaged listener, wrapper commands and supported on-wire behavior.
- Put decisions with executable specifications in `src/Runner.Rattle/policy`. Keep the Linux C boundary and its declarations in sync. Review changes to the compiler's assumption list independently.
- Exercise behavior against the pinned original with a small job fixture. Keep credentials, machine paths and real repository data out of fixtures and logs.
- Run the proof, test, package and workflow commands in the README. Rebuild the generated `hashFiles` bundle from its lockfile after changing the helper.
