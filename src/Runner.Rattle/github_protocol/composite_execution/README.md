# Composite child execution

A failing environment expression records failure on the child, then the handler still evaluates the condition. Runner shutdown suppresses that evaluation. A false condition writes skipped and continues. A thrown condition writes failure on both the child and composite and breaks the loop. Control can still reach output processing.

For a running child, the result supplied to `exit` includes any assignment by the handler. A canceled operation with only the child token canceled is treated as a timeout. Otherwise the cancellation is recorded as canceled. Other thrown errors fail the step.

`finish` merges a command result before consulting `continue-on-error`. The return values are outcome, conclusion, whether evaluation ran, and whether evaluation failed. A missing token evaluates to false. A thrown evaluation preserves failure and raises a separate issue. The [examples](proofs/Lib.antt) show why an invalid expression cannot fail a successful step. A missing result defaults to success for observation.

`run` consumes the observed gate and final adjusted conclusion of each child. Only failures and cancellations affect the enclosing result. A condition error sets failure directly, even after a cancellation. The final flag distinguishes this break from ordinary exhaustion. The model uses numeric TaskResult values. Converting unsupported result labels is covered by [step results](../step_results/README.md).
