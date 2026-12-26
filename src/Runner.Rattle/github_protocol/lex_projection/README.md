# Lookahead and radix checks over complete input

A leading UTF-16 gap can contain more than an ASCII space. The
[character table](../lex_characters/README.md) marks each whitespace
unit absent for the [lookahead fold](../lex_lookahead/README.md).
The induction shows that any suffix after the first visible unit is
irrelevant. In particular a zero-width space blocks a function call
even if an opening parenthesis immediately follows it.

The radix loop checks every byte after the prefix and preserves a
failure when more valid digits follow it. An empty payload fails for
both bases. An accepted spelling can still exceed the numeric range
of the [platform converter](../lex_number/README.md).
