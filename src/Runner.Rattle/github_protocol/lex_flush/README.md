# The operand stack at a reduction

The operator stack and the operand stack move independently. Closing
a group removes two markers without touching the operand stack.
Closing an index reads two operands and pushes one node. The dot
accessor has the same stack effect. Negation replaces one node.

Closing a function leaves the receiver in its original slot. Only
the arguments leave the operand stack. The proof covers every stack
depth, detects a missing receiver even for an empty call, and preserves
the number of unrelated operands below it. The
[argument model](../lex_arguments/README.md) supplies source order and
arity validation.

The model observes the opener below any separators and assumes an
existing receiver has the expected function type. An invalid reduction
returns no depth. It does not expose intermediate mutations on a thrown
exception.
