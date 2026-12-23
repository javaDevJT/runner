# Parser comparison and diagnostic selection

The worker uses the original result for both parser families. A second evaluator can supply a diagnostic when `actions_runner_compare_workflow_parser` or `ACTIONS_RUNNER_COMPARE_WORKFLOW_PARSER` is enabled. The job variable uses the strict Boolean parser. The environment also accepts `1` and `$true`, ignoring ASCII case. A separate switch selects service container commands for both workflow evaluators.

| Observation | Workflow evaluator | Action manifest |
| --- | --- | --- |
| Either evaluation throws | Compare the [exception prefixes](../comparison_errors/README.md) | Same comparison |
| New return value is null and both succeeded | Use the method's comparison | Skip the comparison |
| Cancellation starts between the two checks | Suppress a mismatch | Keep a mismatch |
| Comparison itself throws | Report a comparison error | Report a comparison error |
| A previous mismatch or error was recorded | Suppress only this family's next report | Suppress only this family's next report |

Both paths try the second evaluation even after a legacy evaluation throws. If the reporting code returns, the worker returns the legacy value or throws the original exception. The message is General and later passes through [job telemetry masking](../job_telemetry/README.md). The comparison error includes the method and the comparator exception's message. Ordinary mismatches include the method only.

The model uses handles for the legacy value or exception and observes the comparator's boolean result, the two cancellation samples and any exception caught by the comparison wrapper. Each family has one flag in the job's global state. The once rule describes successive observations and makes no claim of atomicity between concurrent writers. The production flag parsers are used as proved building blocks. Their use here does not assert that a Linux worker runs two parsers.
