# Ordinal pull-ref replacement

The built-in provider recognizes the pull prefix with an ordinal
case-insensitive comparison. Its following `String.Replace` searches
the original string for lowercase `refs/pull/` everywhere. Thus a
recognized uppercase prefix stays uppercase, while a second lowercase
occurrence later in the same ref is rewritten.

The literal is ASCII and its first byte never appears at another
offset in the needle. A mismatch can retain just that byte as a new
prefix. The proof relates each emitted fragment and pending prefix to
the output of the complete scan. At end of input it emits the pending
bytes unchanged. Callers apply the case-insensitive prefix gate before
using this transformation.
