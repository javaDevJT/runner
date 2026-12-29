# Docker instance label and cleanup scope

The direct Linux manager reads the UTF-8 text of the runner's `.runner` file. The SDK lowercases that text with invariant casing, encodes it as UTF-8, hashes it with SHA-256 and renders the result in lowercase hexadecimal. The first six characters form `DockerInstanceLabel`. The proof takes the first three digest bytes as observations. It proves the rendering, fixed width and consistent use of that label across the four operations.

| Scope | Use of the label |
| --- | --- |
| Container creation and action runs | Set the bare label on the new container |
| Job network creation | Set the bare label before the network name |
| Stale containers | Filter the complete container listing by label |
| Unused networks | Filter the network prune operation by label |

The selection proves consistency of the strings. It establishes no uniqueness or permission to remove an object. The direct provider's [exit and cleanup rules](../container_engine/README.md) handle individual failures. File I/O, casing, the hash computation, CLI parsing, Docker object state and external changes to labels remain outside the proof.

The Linux replacement uses a shared `actions.runner.rattle=true` label and tracks specific per-job resources for cleanup. The shared label alone does not delimit an individual job's resources. The stale-resource selectors here describe the pinned C# manager.
