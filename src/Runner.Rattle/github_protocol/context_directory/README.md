# Choosing a process working directory

The [source sites](sources.tsv) distinguish the runner workspace read by
the built-in Git probes from the GitHub workspace read by the worker.
A [getter](../context_access/README.md) can fail, return a missing field
or return a string. An empty string is still a supplied value.

The [proofs](proofs/Lib.antt) cover the Node fallback, the Git directory
check, the Docker invoker's choice to request the workspace and the
later mount prerequisites for a standalone container action. For the
ordinary Docker invocations the explicit directory is absent. The
build overload takes its argument even when empty. The inline build
may have already requested the workspace to supply that argument.

Existence, getter outcomes and translation through the step host are
external observations. Passing a null directory into the process layer
does not imply that process creation will succeed.
