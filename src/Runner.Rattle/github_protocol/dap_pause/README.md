# Pauses, completion and exit events

[StepsRunner](sources.tsv) calls the debugger immediately before an
eligible foreground step and again after completing that step. A
skipped step, a failure during environment or condition evaluation
and a background launch bypass these calls. The first outer active
observation consumes the entry flag before the locked recheck. An
admitted first step always pauses. Later ones consult the preference
set by [Continue or Next](../dap_control/README.md).

The worker resets the variable provider on every admitted step. A
stopped event for a connected client has reason entry or step, thread
ID 1, all threads stopped and a masked description. The banner
distinguishes an action in a job container from the runner host. A
missing image defaults to the word container. A nonempty ID contributes
its first twelve UTF-16 units or the full shorter value. A disconnected
client suppresses the notification and banner without releasing the
command wait.

The last inspection uses reason completed. The final callback tries
to send terminated before exited even if inspection threw. A disconnect
command can suppress that pair by ending the session. Only Succeeded
maps to zero. An absent result, SucceededWithIssues and every other
result map to one. The job extension tries to stop the debugger in
its finally block. These are debugger protocol exits, independent of
the worker process exit code.
