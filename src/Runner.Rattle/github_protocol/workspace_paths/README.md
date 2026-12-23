# Linux workspace paths

For repository `owner/project` under work root `/w`, the runner records three different paths.

| Use | First-run path |
| --- | --- |
| Tracking file | `/w/_PipelineMapping/owner/project/PipelineFolder.json` |
| `runner.workspace` | `/w/project` |
| `github.workspace` and initial repository | `/w/project/project` |

A second owner with the same repository basename gets a different tracking file and the same initial working directories. An existing record may point the workspace at another checkout. When the [input path feature](../input_paths/README.md) is enabled, job setup also sets `github.host-workspace` to the initial GitHub workspace for this run.

The [byte-level proof](src/lib.rt) models Linux separators, including an absolute component restarting a path. It addresses string construction only. The work root, repository names and loaded paths come from the caller. A derived string confers no authority to create, delete or mount a path.
