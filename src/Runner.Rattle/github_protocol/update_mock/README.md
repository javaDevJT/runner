# Debug-only updater observations

The reference compiles local package lookup only in debug builds. Both
the mock switch and its optional debugger wait use
`StringUtil.ConvertToBoolean` with the default false. For the names in
that routine, the proof uses the existing ASCII switch comparison.
The optional loop can delay for twenty seconds and calls
`Debugger.Break` even if the debugger never attached.

The requested version comes from the message. An empty target on the
legacy latest-package route yields `runner.tar.gz` for Linux. The
candidate is relative to the root. A missing candidate clears the
variable before the failure message is constructed. The path in that
message is therefore blank. Extraction and the finally block are shared
with the release path.

These are upstream debug observations. The proof neither reads a
package nor enables any local override.
