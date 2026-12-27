# Preparation before Git fetch

The provider calls `Single` on the system service connection, even
though the result is unused. This is independent of the lazy plugin
client's first-match lookup and the source of the Git token.

A mismatch, missing Git directory or failed origin probe requests
deletion. For a reusable repository the two possible lock files are
processed independently. Soft cleanup runs only when requested. Its
ordered prefix is clean, reset, submodule clean and submodule reset.
A nonzero exit stops that prefix and requests deletion with a warning.

Directory existence and the presence of a Git directory are separate
observations taken after the cleanup attempt. Initialization and remote
addition can fail before the cancellation checkpoint. After that point
two Git config errors generate warnings, without blocking fetch.

The model assumes that each reported command returns normally and uses
the observed exit result. Deletion requests imply no successful deletion.
Throwing filesystem operations and process exceptions can end the task.
