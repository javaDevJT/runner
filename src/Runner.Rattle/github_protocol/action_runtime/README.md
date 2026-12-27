# Action manifests and the Linux Node executable

The [C# manifest readers](sources.tsv) accept four JavaScript tags.
Both the [manifest parser](../../manifest_rules/src/lib.rt) and the
[runtime selector](../../workflow_rules/src/lib.rt) are production
policies. The agreement clause in [select](src/lib.rt) requires that
the first selects Node exactly when the second selects 24. No other
version can be selected. For example, a `node20` manifest needs the
Node 24 executable. A present but unrecognized `using` never falls
back to a plugin. These spelling rules use ASCII case folding.

The handler factory forces Node 24 before the step host can choose an
Alpine build. On Linux x64, hook mode uses the container's Alpine flag.
A successful OS release probe with a matching line matters only outside
hook mode. Native steps use the default build. The entrypoint changes
with the stage. A missing post script cannot fall back to main.

These decisions start with parsed fields and observed host information.
The probe, filesystem, environment, process execution and completion
race remain external. See the [service variables](../job_access/README.md)
for job credentials made available to the action.
