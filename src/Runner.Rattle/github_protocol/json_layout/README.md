# Punctuation and whitespace in toJSON

The writer holds a stack of enumerators. Key and array-item fragments start
with a line break and two spaces per ancestor. Every item after the first
also writes a comma before that line break. A mapping value uses a colon
and a space immediately after its key.

Nonempty collections close on a line at their parent's indentation level.
An empty collection emits both delimiters in a single prefixed fragment.
The renderer does not append a trailing line break.

The proof reconstructs fragment lengths from punctuation, indentation and
the incoming token width. It checks zero-based first-item handling, the
one-unit difference between first and later keys or elements, and the
alignment after a pop. It takes the enumerator order and already quoted
token size as input. The arithmetic uses the Linux x64 size type with
32-bit input widths and depths.
