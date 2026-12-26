# Composite cancellation and condition scope

The [worker](src/lib.rt) sets the child's action status from the composite result before checking the root token.

* When cancellation has already been requested, the worker sets the root result and job status to canceled if necessary. It leaves the earlier action status in place. It does not register a new callback.
* A cancellation callback during the step instead sets both the job status and the child's action status to canceled. It retests the condition unless the runner is shutting down. An exception records an error and cancels the child. Only an affirmative retest lets the child continue.

An embedded main step can therefore observe `cancelled()` and `success()` as true at the same time. The first reads job status and the second reads action status. A post step reads job status for both. The [status proof](proofs/Lib.antt) checks both paths against the production evaluator and the [condition specification](../job_conditions/README.md).

The caller supplies observations at the token check and callback, including the previous root result, the parsed status values and any condition exception. The registered handler is disposed in a finally block. No guarantee about thread scheduling, callback latency or process termination follows from these predicates.
