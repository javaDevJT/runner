# Action YAML numbers

Both upstream readers try the integer grammar before the floating grammar.
The model consumes a decoded untagged plain scalar, with no implicit trimming.
It distinguishes whole decimal, signed exponent, point, hexadecimal and octal
forms. The only radix prefixes are lowercase and unsigned. Only the listed
spellings of infinity and NaN bypass the digit grammar.

The loop invariant relates every intermediate state and unread suffix to
the complete input. A separate theorem permits splitting the input at any
position. Once invalid, no later byte can turn a rejected prefix into a
number. The digit check for base 16 reuses the production hex decoder.
Classification stops before the host's Int32 or Double conversion. A grammar
match whose conversion fails is an error in the reader, never a fallback
to a plain string. The scalar contract handles that next decision.
