# Literal width inside an interpolated template

A multi-part template is converted into one expression. Begin with the
ten UTF-16 units in `format('')`. Add each escaped literal's width to
the same running count as all placeholders and expression arguments.
Only the parse limit is at issue here. Rendering the expression has a
separate [memory limit](../format_render/README.md).

An apostrophe becomes two apostrophes in the expression source. The
[lexer](../lex_quote/README.md) decodes this pair back to one. Braces
double as well, but the lexer keeps both and the format operation
decodes them later. Every other UTF-16 unit contributes one. This
includes each half of a supplementary scalar.

The scan composes across arbitrary splits and retains the first failure.
This supports counting literals as they arrive, including any trailing
text after the last argument. Raw text with no expression never invokes
this bound.
