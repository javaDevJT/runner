# Which mount table is used

Both the action runner and the host hook initialize their file commands with a null container. The action handler translates environment values for its own child. Final file processing receives `ExecutionContext.Global.Container`, which is the job container when present. In particular, a standalone Docker action cannot turn its private mappings into the job dictionary used for artifact readback.

| Lookup order | Job container | Docker action |
| --- | --- | --- |
| 1 | `/github/workflow` | `/github/workspace` |
| 2 | `/github/home` | `/github/file_commands` |
| 3 | `/__w` | `/github/workflow` |
| 4 | `/__t` | `/github/home` |
| 5 | `/__e` | `/github/runner_temp` |

The [Linux action bindings](../container_fields/README.md) and [path selectors](../action_mounts/README.md) cover environment export. The source action constructor starts with no default mappings. The job constructor appends three roots. Both callers prepend each added mapping in turn. The socket mount contributes no path translation.

The first exact match or slash-descendant wins. An exact match substitutes the destination, a descendant retains its slash and suffix, and a miss leaves the path unchanged. The byte model covers the standard ASCII roots. It leaves .NET current-culture prefix comparison on unusual Unicode host paths, filesystem canonicalization and namespace setup to the host.
