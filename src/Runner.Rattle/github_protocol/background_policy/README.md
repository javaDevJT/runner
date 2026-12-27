# From Linux process status to GitHub background results

The [production rules](../../workflow_rules/src/lib.rt) distinguish exact scheduler lookup from ASCII case-insensitive reporting. The [plan](../background_plan/README.md) models the supplied OrdinalIgnoreCase equivalence classes. The spelling proof applies directly to ASCII names. Separate obligations connect literal label priority, target-array presence and the ten-slot default to the pinned behavior.

The result proof distinguishes three local process states. Zero means success, a nonzero number retains the first failing exit code, and an absent exit code means cancellation. An **outer** missing observation means there is no task result to merge. For any ordered sequence, the [fold](src/lib.rt) projects the production decisions onto the [reference aggregate](../background_run/src/lib.rt). This covers the subset of TaskResult represented by these three states. It takes continuation decisions, job cancellation and the order of observations as inputs.

A task canceled before acquiring a slot can propagate a cancellation exception from the grace wait. The proof distinguishes this interruption from a grace timeout, which the helper handles and follows with a flush. If cancellation propagates to `StepsRunner`, it fails the control only when the step token alone is canceled. Otherwise it records cancellation. A non-cancellation exception fails the control. These outcomes precede command-result merging and continue-on-error. A normal cancel still flushes all requested names, then reports success.

See the [source ranges](sources.tsv) and [examples](proofs/Lib.antt).
