# Local Git commands in the built-in plugins

Both repository providers combine the target directory with the single
filename `.git\\index.lock` or `.git\\shallow.lock` in C# source spelling.
On Linux the decoded backslash is a filename byte. Neither path describes
a file inside the `.git` directory. In contrast, the shallow fetch test
checks `.git/shallow` by combining three path components.

The commands describe the argument strings handed to the process invoker.
The init path has outer double quotes and a backslash before each embedded
quote. The origin is an already constructed absolute URL. The setting key
comes from the provider. This contract stops before argument splitting,
filesystem access and Git interpretation.

Git 2.4 introduced a separate check in the command manager for a second
force flag. Both built-in providers require Git 2.9, so ordinary Linux
plugin requests take the double-force branch.
