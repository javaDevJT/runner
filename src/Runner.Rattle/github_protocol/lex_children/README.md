# Which children survive a logical reduction

The reader pops operands, reverses them to source order and visits
each one. A conjunction contributes its children only when the parent
is also a conjunction. The same rule applies to a disjunction. Every
other child contributes its own identity once.

The list proof holds for any prefix and child list, including repeated
identities. The two-sided theorem recovers the entire operand sequence
in order. The depth theorem uses the same decision as the
[tree height calculation](../expression_tree/README.md). The identities
represent existing nodes. No operand is evaluated during reduction.
