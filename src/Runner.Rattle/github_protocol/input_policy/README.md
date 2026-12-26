# Production input selection

The [manifest policies](../../manifest_rules/src/lib.rt) choose whether to retain a supplied key, evaluate a missing default or insert an empty string. The [value proof](src/lib.rt) connects this decision to [action input resolution](../action_inputs/README.md) for every combination of absent, empty and nonempty supplied values, including failed defaults.

The Docker handler treats arguments and the main entrypoint differently.

| Metadata | Arguments | Main entrypoint |
| --- | --- | --- |
| Omitted | Use the `args` input | Use the `entryPoint` input |
| Present and empty | Evaluate the empty sequence | Use the `entryPoint` input |
| Present and nonempty | Evaluate the sequence | Use its string |

Only the main stage uses the entrypoint fallback. The pre and post stages use their own fields. Arguments follow the same presence test in every stage. An evaluation failure propagates even when an input fallback exists. The caller supplies presence from the parsed manifest, before evaluation or conversion to an empty vector.
