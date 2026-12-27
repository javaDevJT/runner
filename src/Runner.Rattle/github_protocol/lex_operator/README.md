# Operator choice and candidate extent

The lexer checks the six two-character operators before falling back
to `!`, `>` or `<`. Only `!` is unary. Lone `&`, `|` and `=` are
invalid. A failed two-unit lookup puts the second unit back.

The tail proof covers all remaining UTF-16 code units after the first
unit of a word, number or malformed operator. The first boundary stops
the token. Periods are retained for number parsing, so a second period
cannot silently start a new lookup on a valid numeric prefix. Invalid
operators have a width of zero in the operator decision, followed by
the separate invalid-token scan.
