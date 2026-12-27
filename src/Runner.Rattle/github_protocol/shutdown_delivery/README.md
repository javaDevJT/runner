# From a listener signal to a worker error

The [signal history](../listener_signals/README.md) describes the command at the instant a dispatcher attempts to cancel outstanding work. The caller supplies the dispatch and delivery outcome. A host signal alone does not imply a connected worker. Neither a configuration-stage exit nor a completed command starts a new send.

A plain cancel frame expires only the job token. A user or operating-system shutdown cancels the host and its linked job token. A job already finished when the worker inspects both tasks wins that race. The [dispatcher](../dispatch_watchdog/README.md) separately owns the delivery timeout and kill watchdog.

The worker registers the host-shutdown callback after starting the job context. This proof gives the exact error text at the call to `AddIssue` when that callback is active. The OS version of the message includes the supplied machine name. The caller owns callback delivery, masking, publication and the race with disposal. The proof describes one delivered frame and its effects on a previously running worker. It does not infer a .NET shutdown event from a Linux signal number.
