# Shell lookup before and during execution

The display pass skips shell validation on the host for a container
step. The execution pass still performs a host lookup. For an
explicit command that lookup is optional inside a container. An
implicit Linux shell always tries bash first, then requires sh only
if bash was missing. An escaping error never triggers the fallback.

Each list represents the ordered [file observations](../which_lookup/README.md)
for that command. A missing probe is distinct from a probe returning
no file. On an execution path the host uses the path returned by
lookup. A container gets the [command name](../script_policy/README.md),
including the implicit name `sh`, even if bash was found on the host.

This models lookup and filename selection. Argument formatting,
step-host translation, environment materialization and launch errors
are separate decisions.
