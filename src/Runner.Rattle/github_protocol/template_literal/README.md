# A quoted template expression can become a literal

The loader first validates each expression in the applicable context. Only
a single basic expression then reaches this shortcut. A directive cannot
use it. Text outside the quotes, including spaces within a more complex
expression, prevents the conversion.

The scanner drops the outer quotes and collapses every doubled quote to
one apostrophe. The output is a string token. Literal braces in this value
are not reparsed as a new expression by this operation.

The helper alone is not a syntax validator. On an input containing only
an opening quote it would return the empty string. Such input cannot pass
the preceding [expression lexer](../lex_quote/README.md). The tests keep
the two contracts separate.
