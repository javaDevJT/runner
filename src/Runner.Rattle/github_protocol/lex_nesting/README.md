# Delimiter stack and separator scope

The lexer consults the [previous token](../lex_order/README.md) before
touching its stack. An opening parenthesis after a function starts a
parameter list. A closing parenthesis is classified from the innermost
opener. An index still requires a closing bracket.

A comma directly inside a call separates arguments. It cannot separate
values in a group or index nested in that call. An empty argument list
is legal at this layer. Empty grouping and empty indexing are rejected.

The trace operates on already classified token codes. Its result keeps
the last token and all pending openers. For every split of the token
stream, resuming with those two pieces of state gives the same answer
as a single pass. A rejected token prefix stays rejected under every
suffix. A prefix waiting for a matching closer is still a successful
intermediate state. End-of-input validation and function arity follow.
