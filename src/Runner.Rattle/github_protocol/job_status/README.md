# Job status at expression evaluation

[Job initialization](../job_dictionary/README.md) copies the incoming
dictionary. At the start of StepsRunner a missing stored result writes
`success` without assigning a stored result. The numeric inputs follow
TaskResult and the [merge rule](../completion/README.md). Only failed
ordinary steps merge. Any non-success result from waiting on outstanding
background steps merges before post actions. A debugger failure requires
an available job but can precede availability of its expression context.

The cancellation flags denote a composite step, an actual callback and
runner shutdown respectively. An already canceled job suppresses the
write when cancellation is first observed at registration time. A callback
still writes. A root step maps shutdown to failure. A composite maps it
to cancellation. A composite may also change `github.action_status`, a
different field.

The outer option represents an assignment attempt and the inner option
represents conversion to expression text. Only success, failure, skipped
and cancelled have that conversion. This differs from the US spelling
of canceled in the task payload. The [worker exit projection](../job_outcomes/README.md)
takes process exit bytes, independent of the numeric TaskResult enum.
The model gives the result of each observed event. Scheduling and the
choice of a cancellation point remain outside this contract.
