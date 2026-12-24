# The renewal await before the last listener report

Inside the job notification block, an ordinary worker exit and a
cancellation both reach a second task join. The dispatcher cancels the
renewal token, awaits the renewal task and **then** calls the completion
helper. A renewal fault unwinds the block. A job may already have a
computed status of abandoned when this happens. No legacy finish PATCH
follows that fault.

The [watchdog](../dispatch_watchdog/README.md) and the
[paging scan](../recovery_gate/README.md) run earlier. A timeline
read that they started survives a later fault. A failed directory
enumeration can itself escape before either the renewal join or the
last report. A caught failure inside log recovery instead permits the
join. The worker join and renewal join have separate types.

The final notification runs on ordinary completion and unwinding. A
pending task still blocks it. The proof records the decision to enter
the notification call, with no assumption that an external recipient
acknowledges it. The completion helper only sends a legacy PATCH for
plans below version eight. Worker events and Run Service completions
have their own owners.

The composed race assumes the earlier paging call returned. Use
`leave` for its exceptional path. The model assumes token cancellation
and local logging themselves return. The pre-start abandon branch
precedes this notification scope.
