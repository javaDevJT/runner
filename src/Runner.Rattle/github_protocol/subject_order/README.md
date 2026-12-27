# Ordinal name order

The source sorts by `Name` using `StringComparer.Ordinal`. The Linux map orders the valid Unicode scalars of each name using `record_rules::artifact_ordinal`. Ordering raw scalar values would put supplementary characters after every Basic Multilingual Plane character.

The proof splits the space of valid Unicode scalars into three cases. Single code units below U+D800 come first. Supplementary characters begin with high surrogates U+D800 through U+DBFF. Single units U+E000 through U+FFFF come last. The paired-scalar proof compares both surrogate offsets across the entire supplementary range. A common prefix can be removed without changing the order. No case folding or normalization is performed.

The [history](../subject_history/README.md) dictionary has unique names. The number of strictly smaller names is the zero-based index in the [artifact list](../subject_list/README.md). The proof consumes scalar arrays and excludes ill-formed UTF-16 from the equivalence claim.
