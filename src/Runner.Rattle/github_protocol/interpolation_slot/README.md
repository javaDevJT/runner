# Costs of a generated interpolation slot

A mixed template is a single format call. Of its 255 possible arguments
one is the format string, so the last valid substitution has index 253.
The generated expression contains an invariant decimal placeholder such
as `{10}`, plus a comma, a space and the trimmed argument expression.

The check composes three existing decisions. The
[function table](../expression_limits/README.md) decides arity. The
[literal counter](../interpolation_literal/README.md) includes the
generated syntax and argument width in the same 21,000-unit budget.
The [tree depth check](../expression_tree/README.md) adds one level
even for logical operators. Its depth bound includes the root.

These checks concern the generated expression. Its arguments have
already passed individual syntax checks. Rendering and the value
of each argument are later observations. The index bound and length
bound are independent.
