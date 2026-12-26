# Production PATH decisions

The worker's two `child_rules` functions select where to read the old PATH and how to add a prefix. This package checks both against the [Linux reference callers](../path_prefix/README.md) using the same [ordered history](../path_history/README.md).

The recursive `delimiter` theorem relates two ways to recognize a duplicate. Checking a complete prefix, a strictly longer old PATH and a colon at the next position is equivalent to looking for the prefix with a colon appended. The equality holds for arbitrary byte lists, including empty lists and embedded colons. The host, shell-search and direct Docker theorems lift this equality through source selection and rendering.

The proofs receive observed dictionary values. Missing and empty values are distinct. An absent handler override leaves its task environment unchanged. Lookup of an executable, file permissions and child process creation remain separate effects.
