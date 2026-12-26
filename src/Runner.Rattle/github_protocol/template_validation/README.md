# Scalar checks before and after template expansion

The two template stacks first test the original literal against all scalar definitions. Only a non-string that failed the first test can be retried as a string. A direct match against `any` therefore keeps a Boolean or number typed, even when the surrounding converter later demands a string.

The [equivalence proof](proofs/Lib.antt) covers every pair of match outcomes and both original token kinds. On failed conversion the reader reports a candidate string token. The evaluator reports the original token. The final success and token-kind decisions agree for the same observations. The reader also checks ordinary expression tokens against the available context.

Inputs describe the results of the host’s scalar matchers after parsing. This contract does not evaluate an expression, format a numeric token or reproduce localized error messages. The [YAML literal contracts](../yaml_values/README.md) address that earlier representation boundary.
