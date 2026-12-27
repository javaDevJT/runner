# Identifiers, reserved names and properties

The native byte check and the independent SDK keyword rule agree at
every position. A leading digit or hyphen is invalid. The same bytes
are legal after an initial letter or underscore.

The lexical distinction between a property and a literal precedes
call detection. A word after a dot must be a legal identifier and
becomes a property even when it spells `true`. In an ordinary operand
position the exact spellings `null`, `true`, `false`, `NaN` and
`Infinity` produce literals. A differently cased name can be a
function or named value.

The final check composes the byte loop, the literal table and the
[non-consuming lookahead](../lex_projection/README.md) against the
[reference keyword reader](../lex_words/README.md). This selects a
token before resolving registered names or checking argument counts.
