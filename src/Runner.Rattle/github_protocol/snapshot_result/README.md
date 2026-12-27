# Outcome of the image step

Preflight occurs during initialization, before registration. A preflight exception or invalid template fails initialization. The post extension runs only if its condition evaluates to true and runner shutdown has not bypassed evaluation. Condition errors fail the step. A false result skips it.

The effects contract separates directory creation, save attempted, save returned and output calls completed. An error reporting the saved request can still fail the job after a successful write. A failed SaveObject provides no guarantee that the filesystem is unchanged. `saved` means the call returned normally.

The cancellation contract distinguishes a step-only timeout from other cancellation exceptions. The [merge](../completion/README.md) preserves an already canceled job. The combined `finish` theorem covers ordinary provider exceptions, a real parent directory and a post with no separate command result. In that theorem the setup failure is a template or preflight failure, and `current` is the observed job result at step completion.
