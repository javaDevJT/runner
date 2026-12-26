# Expression token boundaries

A single UTF-16 code unit determines where the SDK starts reading. The
period after a named value begins a lookup. The period at the beginning
of an operand enters number scanning. Both signs also enter the number
reader. This does not define an arithmetic plus or minus operator.

Periods remain inside a numeric candidate. A single quote and a
wildcard have special meanings at token start, but neither terminates
a keyword already being read. The scanner uses the observed result of
`Char.IsWhiteSpace`, including in name lookahead.

The return tags follow the [token table](../lex_order/README.md).
Additional tags 20, 21 and 22 mean skip whitespace, read a candidate
keyword and read an operator. Literal tags identify a reader, so the
candidate can still be rejected.
