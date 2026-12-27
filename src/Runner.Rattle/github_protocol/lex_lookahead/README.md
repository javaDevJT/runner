# Looking past a word

The temporary position can pass any number of whitespace characters.
The fold records the first other UTF-16 unit. Its absorbing case proves
that the rest of the input cannot affect this choice. A cell marked
absent represents a whitespace observation. The platform determines
which characters count as whitespace.

An opening parenthesis at that position can turn a legal name into a
function token. The [keyword rules](../lex_words/README.md) recognize
a property or a literal first. The [previous token](../lex_order/README.md)
then decides whether this word is allowed at that point. A following
parenthesis must still pass a separate check when it is read.
