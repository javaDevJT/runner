# Plugin host lifecycle

Runner.PluginHost reads one line with UTF-8 console input and output settings. It requires two arguments, the action verb (ASCII case folded here) and a nonempty CLR type name. Only the worker enforces the catalog. A nonempty string accepted by the host can fail at resolution or construction.

An empty line includes EOF. Decoded means a successfully deserialized non-null context. Variables must be present on the object, with a default dictionary supplied by its constructor. Absent, null or empty system.culture skips culture setup. A supplied nonempty name must allow both default assignments. The model observes culture setup success, without asserting rollback after a partial assignment.

The resolver loads a simple assembly name plus `.dll` next to the executing assembly, caching the directory. Instantiation includes type loading, the constructor and the interface cast. Execution includes waiting for RunAsync with the shared cancellation token. Early errors go to stderr as exception text. Inner failures attempt the error command with the exception message and debug with the stack. If reporting throws, the outer handler emits exception text after resolver cleanup. Partial denotes that path, including zero successful commands. Silent means no additional host report. Process completion does not erase commands already printed by the plugin.

A subscribed Ctrl+C handler cancels the token source and suppresses default handling. There is no forced exit at that point. Resolver and console handler removal are finally actions. The proof assumes working outer diagnostics and successful unsubscription. Reflection, runtime dependency resolution, cancellation delivery and JSON parsing remain observations.
