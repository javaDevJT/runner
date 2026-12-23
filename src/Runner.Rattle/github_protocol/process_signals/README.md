# Linux cancellation signals

The source passes the process ID to `kill` for SIGINT and SIGTERM. Each send event records the signal number and maximum wait in milliseconds. A nonzero system call result moves on without waiting. A successful send races its delay against the invoker completion task. The winner is an observation, so these times are upper bounds on the requested waits, never a promise about elapsed wall time or scheduler order.

The graceful sequence stops at the first successful completion. The immediate path goes directly to the fallback. On Linux, the fallback calls `Process.Kill()` only if the process is present and observed running. It can encounter an exit race. The fallback name does not establish that every descendant terminates. The native runner has separate process-group and PID ownership protections.

The model assumes a started invoker and completed callback observations. It leaves process creation, signal delivery, scheduling, and the effects of operating system calls outside the theorem.
