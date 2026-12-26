# Tool-cache expressions and child variables

The pinned worker replaces `contextData.runner` with a fresh dictionary before populating it. The [host lookup](../tool_search/README.md) chooses the directory. The worker creates it and then sets `runner.tool_cache`. If creation throws, the candidate never becomes a published context value. The `row` projection ignores even a nonempty incoming field and proves byte equality between the expression value and `RUNNER_TOOL_CACHE` at handler export.

The [job container table](../job_mounts/README.md) translates the process variable after this export. For work root `/w`, the default `/w/_tool` maps to `/__w/_tool` because Work precedes Tools. A disjoint cache at `/t` maps to `/__t`. The expression keeps the host path in either case. A Docker action uses a [different set of mappings](../action_mounts/README.md).

These are the pinned Linux mappings for ordinary ASCII paths. The native job-container adapter can instead bind host paths in place. Successful directory creation, the actual path join and the established mappings are inputs. No proof of a mount or a child environment read follows from a projection.
