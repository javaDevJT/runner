# Installing and launching a Linux update

The pinned updater copies the versioned binaries and externals, then
copies individual top-level files. It waits for the current job before
pruning backups. The `*.bak.*` pass attempts every match. Each separate
versioned pass begins only above one match. It then protects the plain
path and both versions by comparing full paths, ignoring case. The
threshold controls whether the pass runs. It can leave both protected
versions intact.

Legacy and broker builds generate a shell script in the work directory.
A nonempty `_GITHUB_ACTION_EXECUTE_UPDATE_SCRIPT` suppresses invocation
in the legacy updater. In the broker updater that check is compiled
only for debug. A skipped invocation can still report success.

Full path resolution, file copying, exceptions, process creation and the
script itself remain outside this rule. The native Linux installer uses
a separate release layout and archive checks.
