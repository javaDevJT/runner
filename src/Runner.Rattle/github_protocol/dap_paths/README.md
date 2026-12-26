# Variable names and the dynamic reference counter

Both dictionary classes enumerate raw keys. Array members use a formatted zero-based index between brackets. The child path always appends a dot when the parent path is nonempty. For example, the wire spelling for an array element can be `${{ vars.seq.[0] }}`. The provider constructs the name and expression before it decides whether to redact the value.

Each expanded object or array gets a fresh reference, even on repeated queries for the same path. A new eligible step clears the dynamic table and resets the counter to 101 before the pause decision. The last flag in `allocate` indicates that clear. The caller supplies the previous counter and the observed formatted index. Counter arithmetic describes histories before signed 32-bit overflow.
