# Repository plugin path resolution

The built-in repository plugins use `runner.workspace` for the checkout root. With no path input, they append the repository's second nonempty name component. With an explicit path they call the SDK resolver and check the resulting prefix.

The [resolver proof](src/lib.rt) follows the Linux stack traversal. It consumes the combined root and relative path from right to left, ignoring empty components and `.`. Each `..` skips one ordinary component to its left. Unmatched skips are an error. After the caller joins the retained components with a leading slash, the resolved path must begin with the workspace plus a separator. Resolving to the workspace itself fails this final check.

The model takes invalid-character observations, the reverse traversal of split components and a faithful reconstruction of the result as inputs. The final test uses the [worker's lexical prefix rule](../workspace_command/README.md). Filesystem identity, links and I/O safety are separate concerns.
