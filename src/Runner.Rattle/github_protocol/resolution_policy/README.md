# Which action lookups run

The job variable uses Boolean.TryParse. This model receives the framework-trimmed value. The process override goes through StringUtil directly. It additionally accepts `1` and `$true`, case-insensitively. Either can enable batching.

For each nonlocal action, the key is the exact ordinal concatenation `name@ref`. An uppercase and lowercase key can coexist. A path never differentiates keys, so the first path in the current group wins. Only the batched preparation remembers resolved keys across groups. The proof takes lists of existing keys for the membership decision. A separate walk over any finite sequence of key observations connects the production predicates to the [independent resolver model](../resolution_events/README.md), including the different placement of errors in the two paths.

The output records entry to the resolver, whether it needs a service request and whether a key failed. Only zero versus positive pending count can change the group decision. A legacy group with only local references enters the outer operation and succeeds without HTTP. Its batched counterpart skips the operation. Conversion of repository objects, actual cache contents, concurrent mutation, network attempts and telemetry delivery are outside this walk.
