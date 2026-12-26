# Listener console and unloading callbacks

The listener subscribes at the beginning of `ExecuteCommand`. Configuration and removal remain in the initial stage. After leaving that stage the listener can import JIT settings and dispatch work. An ordinary return runs the finally block, which cancels each existing migration task source, detaches the three callbacks and signals completion. The entry point disposes the host context when the command returns.

The terminal cancels the default console action before invoking the handler. A key during configuration disposes the host directly and calls process exit with code 1. After configuration, Ctrl-Break with a configured service requests operating-system shutdown. Other key events request user cancellation. The source uses the service configuration file check. Inferring startup mode from redirected streams is a separate decision.

Unloading does nothing during configuration or after cancellation. Otherwise it requests user cancellation and waits up to 30 seconds for the command to finish. A later key can replace the host's recorded shutdown reason. A second unload cannot request another wait.

The finite history orders observed callbacks, assuming service lookups and disposal succeed. `Finish` marks the end of successful callback cleanup. The history makes no claim about interrupted cleanup, handlers already running at detachment or mapping a particular OS signal to a .NET event. Ctrl-Break describes a branch of the original source with no assumption that a Linux terminal generates it.
