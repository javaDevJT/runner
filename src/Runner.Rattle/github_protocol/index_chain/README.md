# Successive index operations

Each lookup receives the previous value and the next key's observations.
Earlier failure ends the chain. A miss returns a scalar null. An ordinary
hit instead supplies the selected value's kind. A wildcard or projection
makes a fresh filter, even if no values passed through it.

The ordered-list proof splits a chain at any point. It establishes that a
failing prefix cannot recover and that the two-key rule preserves failure
on a demanded key after an empty filter. [Index demand](../index_binding/README.md)
defines which operands execute. The model assumes ordinary JSON arrays and
objects do not contain SDK filter wrappers as input values.

The failure observation concerns computed keys. A wildcard token does not
itself throw. Counts, object identity, and individual selected positions
belong to [filter projection](../filter_path/README.md).
