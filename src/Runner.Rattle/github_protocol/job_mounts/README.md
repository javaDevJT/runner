# Linux job container mounts

The source constructor adds the Docker socket for a job container and then appends the user volumes. Services keep the user list. Later preparation appends Work, Externals, Temp, Actions, Tools, Home and Workflow in that order on a job. Only Externals is read-only among the generated volumes. [User volumes](../container_fields/README.md) have their own parser and access flags.

The first five added targets are resolved with the original ordered translation table. It starts with Work, Tools and Externals mapped to `/__w`, `/__t` and `/__e`. A Tools directory under Work can therefore be translated through Work. The worker creates `_github_home` and prepends a mapping to `/github/home`, then does the same for `_github_workflow` and `/github/workflow`. Workflow has first priority in the final table. The worker assigns HOME after the Home mapping and translates the workspace after both additions.

The direct job uses a tail command to keep the container alive. A hook receives the prepared job without this override. The [action container mapping](../action_mounts/README.md) is a distinct set of bindings.

These rules model the original Linux layout, with observed directory paths and the [standard ASCII prefix rules](../subject_mounts/README.md). They make no mount requests. The [Linux job adapter](../job_alias/README.md) maps the selected checkout, tools, private temporary tree, home and workflow directories. It exposes packaged Node directories read-only. The adapter omits the Docker socket and [checks user volumes](../job_volume/README.md) against the destinations it actually binds.
