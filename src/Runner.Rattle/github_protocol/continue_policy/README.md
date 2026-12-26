# When a step evaluates continue-on-error

[Ordinary, composite and background steps](sources.tsv) merge a command result before applying the continuation rule. A failed condition has a separate completion path. A skipped step never evaluates the rule. For execution failures the evaluator treats null and absent rules as false. Only a supplied token needs evaluation. A validation exception adds errors and leaves the step failed.

The [production predicate](../../outcome_rules/src/lib.rt) accepts native process status, cancellation and token presence. [The bridge](src/lib.rt) distinguishes a native nonzero exit from a numeric TaskResult. It checks how the two expression labels evolve when a supplied rule returns true, false or raises an error. The numeric projection reports the original outcome, final conclusion, demand for evaluation, evaluation error and whether this call requests an immediate steps-context update. A failed step without a rule can still request that update. Deferred steps wait for a later flush.

These proofs take the command result, cancellation cause, execution path, token presence and evaluator response as observations. They do not establish how the [worker](../../src/worker.rt) produced those observations or how many diagnostics it emits.
