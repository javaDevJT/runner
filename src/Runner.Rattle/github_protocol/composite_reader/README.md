# Reading one composite step

The action root, `runs`, composite branch, sequence and step mapping add no expression names to the incoming context. A key parsed as an expression raises an error. It still sets the reader’s expression flag. The flag suppresses required-key checks on a uniquely selected mapping, while two surviving mappings still produce the ambiguity diagnostic. Contexts on values such as `env` or `with` apply only after the key has selected that value.

The [reader proofs](proofs/Lib.antt) connect [candidate selection](../template_candidates/README.md), [mapping diagnostics](../template_closure/README.md) and the [structural admission decision](../composite_shape/README.md). For example, a fresh `SHELL` after `run` is unexpected. Its spelling still enters the reader’s ignore-case set, so a missing-`shell` message need not be added. The earlier error still rejects the input.

Supply fresh literal names in source order, host equality results for the seen set, and previously reported errors. The required-property operation covers one visit in the schema’s order. A model result does not reproduce localized text, recovery after a malformed scalar, value evaluation or emission of a partial step.
