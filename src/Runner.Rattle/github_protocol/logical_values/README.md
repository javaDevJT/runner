# Logical operands

The two [pinned evaluators](sources.tsv) stop at the first truthy value for OR and the first falsy value for AND. Otherwise the final operand supplies the value. A numeric zero of either sign and NaN are falsy. Empty arrays and objects are truthy. The result preserves the selected operand's identity and kind, including a string or array.

The [suffix theorems](proofs/Lib.antt) quantify over all later operands. The [Linux parser](../../src/expressions.rt) still visits syntax in an inactive branch, so checking a skipped operand's syntax and running it have different effects. This fold handles successful evaluation with caller-supplied numeric and text observations. It makes no assumptions about whether an unvisited expression would have returned successfully.

The pinned limit is 21,000 UTF-16 units and a tree depth of 50 counting the root. The Linux parser enforces both [the length bound](../expression_calls/README.md) and [the flattened tree bound](../expression_tree/README.md). It also limits its own recursion argument to 128 starting at zero. `allowed` returns the SDK limits and that additional recursion check separately. Parentheses can increase parser recursion without adding a tree level.
