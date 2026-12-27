# Metadata in action inputs and outputs

The reader selects named properties by exact spelling. An input definition gives `default` a string schema with its own expression context and accepts additional nonempty keys under `any`. The manager later compares input metadata names ignoring case. Consequently a typed literal under `Default` reaches that converter without the initial string conversion performed for `default`. A deprecation message must already be a string. An unquoted Boolean is rejected.

An output definition admits only `description` and `value`. Each is optional. Only `value` permits step-context expressions, with the eight named contexts checked in the [proofs](proofs/Lib.antt). The [template reader model](../template_mapping/README.md) performs the earlier duplicate check. The [scalar model](../template_validation/README.md) accounts for coercion. A valid `description` alone has no output to publish.

Inputs here are one literal metadata key with the ordinal ignore-case comparison results from earlier keys and either a scalar kind or a parsed value expression. `DefaultTyped` describes retention prior to default evaluation. Context authorization, evaluation success, output setting and arbitrary Unicode comparisons remain separate concerns.
