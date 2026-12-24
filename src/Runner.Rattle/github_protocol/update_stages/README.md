# Self-update progress and the listener

The legacy updater reports the final state on every ordinary return and
on caught errors. A missing or older package skips the earlier states.
The broker updater always attempts the supplied package. Its notices go
to the terminal. The failure diagnostic is separate from these progress
notices. Both paths clear the busy flag after their final notice.

The stage inputs report completion of each operation. For example, an
exception swallowed inside the backup cleanup counts as a return. Script
success here means generation and any requested launch returned. Nothing
in this decision waits for the spawned script to finish.

The listener decision assumes the self-update task won the race with a
poll. The code requests cancellation, observes the pending poll even if
it faults and selects an exit for ordinary or run-once operation. Session
teardown, cancellation delivery and process execution are separate.
