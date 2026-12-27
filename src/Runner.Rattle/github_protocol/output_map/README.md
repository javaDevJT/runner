# Job outputs from a mapping to completion

The worker initializes an empty dictionary. It calls the evaluator only for a supplied non-null token. Even with parser comparison enabled, the wrapper returns or rethrows the legacy evaluation. The job-outputs schema requires nonempty keys. Whitespace passes the string definition. Expanded literal names must be unique under ordinal case-insensitive comparison.

The input rows carry a key, a string value, the host's masked text and whether work on the row finished normally. These are observations after expansion. `names` computes case-insensitive equality on ASCII names. For arbitrary Unicode the validity observation must also include the host's duplicate check. This contract covers mappings whose keys have become strings. It does not attempt to evaluate expressions.

| Stage | Effect on the dictionary |
| --- | --- |
| Null or absent token | Keep the initialized empty map. |
| Evaluation, conversion, missing name or duplicate error | Fail before any writes, even when the duplicate's value would be skipped. |
| Empty value | Skip without a secret warning. |
| Masking changes the value | Warn and skip. |
| Masking leaves a nonempty value unchanged | Write the original under its enumerated key. |
| Exception inside the loop before the current assignment | Fail and keep the previously written prefix. |

`finish` combines the failure with the job result and the independent URL evaluation. `entry` gives the wire members for a single accepted value. A normal worker sends the initialized map as `outputs`, including an empty map after an evaluation error. Run Service receives it in the completion request. A legacy worker includes it in the event for plan version eight or later. The listener's forced completion omits it.

The [production output selector](../../outcome_rules/src/lib.rt) decides whether each expanded name can be used. The proof checks it over the full sequence before any value is selected. See [dynamic names](../wire_names/README.md) for the comparer boundary and [completion](../completion/README.md) for dispatch, result and forced-job behavior. The row order is the order supplied by the evaluated dictionary. This contract does not promise a server-side ordering or an order for raw JSON with duplicate keys.
