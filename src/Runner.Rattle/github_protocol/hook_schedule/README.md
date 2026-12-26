# Job hook eligibility

The [C# setup routine](sources.tsv) reads the start setting after
action preparation. The completion setting is read later, when it
registers a post step. Neither phase trims whitespace. The
[runner's configuration policy](../../workflow_rules/src/lib.rt)
receives both nonempty observations and a preparation decision.

[Dispatch](../job_admission/README.md) is a separate requirement. An
exception later in setup can leave a step registered without ever
reaching the steps runner. A live wait for the OIDC job record also
delays execution. The result models which configured hooks belong to
a released job. A particular hook still has to be reached.

The [condition proof](proofs/Lib.antt) takes an arbitrary job status.
Canceling the job alone leaves the always condition true. Runner
shutdown skips the initial evaluation. If cancellation already fired,
the worker does not arm the callback again. A cancellation exception
before setup returns has different consequences.

The Linux caller treats a job canceled before preparation as having
skipped preparation. Configuration values represent decoded paths.
File existence, later cancellation, post-step ordering and script
success remain separate checks.
