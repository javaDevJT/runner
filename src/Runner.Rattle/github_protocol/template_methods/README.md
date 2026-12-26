# From worker calls to template roots

For each of 12 job or step evaluations and five action manifest operations, [the guard](../templates.py) reads the wrapper's legacy call, diagnostic identifier and comparison call, then resolves the root from the method bodies and SDK constants. The action readers share an embedded schema. Pipeline and workflow definitions are scoped to different resources even when the name is identical.

Four methods use another name during comparison.

| Worker diagnostic and primary method | Comparison call | Definition |
| --- | --- | --- |
| `EvaluateStepDisplayName` | `EvaluateStepName` | `string-steps-context` |
| `EvaluateJobOutput` | `EvaluateJobOutputs` | `job-outputs` |
| `EvaluateEnvironmentUrl` | `EvaluateJobEnvironmentUrl` | `string-runner-context-no-secrets` |
| `EvaluateJobSnapshotRequest` | `EvaluateSnapshot` | `snapshot` |

`schedule` names the schemas a method uses when evaluation of the input is required. A method may return a default without consulting its schema. `report` feeds the primary name to the [diagnostic policy](../comparison_policy/README.md) after the result comparison and per-family suppression. The primary result or exception remains authoritative.
