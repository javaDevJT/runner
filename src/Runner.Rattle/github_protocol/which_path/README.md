# Linux executable search path

The original utility tests a fully qualified existing file before
reading PATH. An existing relative file does not take that branch.
The caller supplies the [prepend history](../path_history/README.md).
The [search rule](../path_prefix/README.md) combines that history
with the process PATH, independently of the task environment.

Split on each colon and discard empty components. All nonempty
components are expanded before directory enumeration starts. Each
result must still be nonempty and name an existing directory. Expansion
can add a colon to one directory name without adding a second directory.
Expansion and filesystem observations are inputs. Empty components
do not implicitly select the working directory.

The [native lookup](../../src/shell.rt) handles a slash in a command as
a path and resolves relative search components against the workspace.
The C# utility passes the original command to file enumeration as its
search pattern. The two searches can differ for relative paths,
expansions and filesystem errors.
