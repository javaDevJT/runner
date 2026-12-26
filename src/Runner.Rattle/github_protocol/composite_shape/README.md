# Closing a composite step mapping

This model folds the [literal key classifications](../composite_keys/README.md) for a step of arbitrary length. It records presence independently of the value. For example, an empty `with` mapping still excludes a script, and a supplied `shell` excludes an action. An unknown key remains an error even when later fields select a complete mapping.

The [proof](proofs/Lib.antt) checks all 32 combinations of the five branch-specific fields against the [property lookup](../template_properties/README.md) and [required flags](../template_fields/README.md) from the two pinned mappings. A script needs both `run` and `shell`. An action needs `uses`. The remaining common fields select neither branch. The [loop invariant](proofs/Invariants.antt) preserves the result over an arbitrary remaining suffix.

The caller reports earlier reader errors, including ordinal ignore-case duplicates and rejected expression keys. Only decoded literal keys are passed to the fold. Value types, nonempty strings, expression evaluation and action resolution remain independent obligations. A result here is structural permission to continue validation.
