# Step paths inside a job container

A runner administrator's start or completion script uses the default
host even if a job container exists. Ordinary container steps use the
container hook or require a real Docker container ID. A services-only
job leaves them on the host. A Docker action has its own
[action mapping](../action_mounts/README.md).

For script files, Node targets, working directories and text selected
for template rewriting, the [step host](../input_paths/README.md)
removes double quotes from both ends. The supplied text must have the
same length and bytes as the trimmed path. A nonempty mount source
prefix then permits a lookup in the official [job table](../job_mounts/README.md).
A bind supplied by a user can satisfy that predicate without adding
a translation. For example, with only a `/u:/data` user bind and no
built-in mapping for `/u`, a step path `/u/f` stays `/u/f`.

The hook and direct Docker environment paths skip both preliminary
tests. They project values through the mapping list and preserve
variable names. A literal quoted value retains its quotes. A file
command variable such as `GITHUB_ENV` starts on the host, reaches a
job step under the work mapping, and is processed using the global
job container. This also explains why the administrator's hook can
use a host path even when final processing sees a job container.

These checks cover path selection given UTF-8 values, ordinary ASCII
prefixes, and the observed mounts. They exclude argument escaping,
process execution, Docker option parsing and volume creation. The
[native mapping](../job_alias/README.md) separately handles a private
temporary directory.
