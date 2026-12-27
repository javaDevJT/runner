# Applying run defaults and naming the script

Consult the [selected job mapping](../run_defaults/README.md) for
a missing shell or an empty one. A working directory only falls back
when its key is absent. An explicitly empty directory selects the
workspace and takes precedence over the job directory. Empty input
and a string containing spaces have different effects. Here `None`
after selection means use the built-in shell or the workspace.

An empty or null scope name permits those defaults. Only an action
can use a default directory. Host hook files are a separate path. The
runner supplies no job defaults in an embedded composite scope.

The handler records a nonempty command name only for action steps,
before rejecting an invalid argument format. Its implicit Linux
command is `sh` even if executable lookup found bash. For an explicit
shell use the command token, without its argument tail. Resolution
and telemetry are separate decisions.
