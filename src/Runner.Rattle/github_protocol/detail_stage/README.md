# Which writes survive a preparation failure

The action and job-hook callers share a handler but initialize command
files at different times. The action initializes them before evaluating
inputs. The hook does so after the details and telemetry calls. On both
paths only entry into the execution block guarantees the later
file-command processing attempt.

`Create` groups the resources, inputs and factory call before the
handler exists. A failed detail operation prevents the call that
[populates metadata](../step_origin/README.md). An initialization failure
can occur after that call for hooks. The trace includes attempts through
the observed throw. It does not undo assignments that preceded an error.

The flags describe normal return or propagated exceptions. A failure
caught internally is a normal return here. A file-processing throw in
the finalizer supersedes a simultaneous execution exception. The
runner's later conversion of exceptions into issues is a separate step.
