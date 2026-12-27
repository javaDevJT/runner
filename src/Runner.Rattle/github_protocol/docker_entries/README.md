# Docker environment binding decisions

The handler receives a dictionary only if the manager finishes checking the whole environment. An exact key in the step environment prevents insertion but does not suppress evaluation of the supplied metadata. A repeated metadata key skips the second value and records a template error, even if the step already supplies that name.

The [policy proof](proofs/Lib.antt) distinguishes requesting evaluation from offering a value for insertion. The [traversal invariants](proofs/Invariants.antt) use the existing [reader and handler model](../docker_environment/README.md) as their specification. One scan uses folded name identity in the evaluated mapping. The next uses exact name identity in the Linux environment. The reference proof covers arbitrary tables, including multiple spellings that compare equal under just one comparer.

The caller supplies the resulting exact, folded and value handles. A failed scan means no usable result. The upstream reader can continue to collect diagnostic errors. This model leaves the diagnostic list and the expression evaluator outside the decision.
