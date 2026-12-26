# Docker action environment

A literal key enters an ordinal ignore-case set in each template pass. In the reader an expression key under `container-runs-env` defers its name. Its value still goes through the string definition before evaluation. After expansion the evaluator checks the resulting names with a fresh set. The manifest manager checks the accumulated errors before copying values. Even if an earlier key was valid, a folded duplicate anywhere in the evaluated mapping prevents the handler from receiving a partial environment.

The Linux handler then consults its own ordinal environment dictionary. Suppose the step already provided `FOO`. A manifest may still contribute `foo`, but its own pair of `FOO` and `foo` would fail validation. A prior exact name wins even for an empty value.

The [proofs](proofs/Lib.antt) and [two traversal invariants](proofs/Invariants.antt) use rows of exact spelling, folded spelling and value handles as in the [dictionary model](../step_dictionary/README.md). The caller supplies consistent equality classes, the expanded entries in observed order and a clean flag for independent reader, evaluator and string-conversion checks. Failure describes the absence of a usable result. The reader can keep collecting diagnostics. Later runtime exports and path translations have separate contracts.
