# Constructing expression nodes

The [operator reader](../lex_operator/README.md) selects a prefix.
The node table maps that prefix to unary negation or one of eight
binary operations. The next character can start another operator.

A property name becomes a literal with its original spelling. Grouped
or computed keys stay expressions. Both access paths use the same
index node, and a wildcard remains a separate node.

Functions and named values bypass ordinary literal conversion. The
caller supplies the result of the applicable registration lookup.
Syntax-only mode can synthesize a different placeholder for each
kind of missing registration. It never replaces a registered node.
Function lookup order belongs to the
[call model](../expression_calls/README.md).
