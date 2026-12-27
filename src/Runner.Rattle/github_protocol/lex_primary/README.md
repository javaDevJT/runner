# Access after a primary expression

The [SDK predecessor rule](../lex_order/README.md) accepts the same
primary kinds before a dot and an opening bracket. A completed group,
a completed call and a named value allow either accessor. A bare
literal allows neither.

The [identifier classifier](../lex_identifier/README.md) runs before
applying this decision. For example, `true.foo` fails at the dot,
while `(true).foo` passes this syntactic check. A differently cased
word such as `True` must still resolve as a named value. Access says
nothing about whether the property exists at evaluation time.

The caller observes matching closing tokens and valid inner syntax.
This rule never grants access just because an opening parenthesis
appears after a word.
