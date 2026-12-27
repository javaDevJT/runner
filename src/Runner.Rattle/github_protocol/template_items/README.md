# Sequence expansion keeps adjacent items intact

Consider a sequence containing a port declaration, an expression that
returns two more ports, and a final port. Evaluation exposes four port
declarations in that order. Replacing the expression with a literal
sequence exposes three items, with the inner sequence still intact.

The proof treats each complete item as an opaque identifier. For
arbitrary preceding and following items, a successfully returned
sequence contributes its immediate children in order, including
duplicates. A child can itself be a sequence. This step never recursively
flattens that child.

An empty returned sequence and a failed expression both contribute no
items. The [failure rule](../template_basic/README.md) distinguishes the
diagnostic. A null token contributes one item. The surrounding schema
decides whether each visible item has an acceptable type.
