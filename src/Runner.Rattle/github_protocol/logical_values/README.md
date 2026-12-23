# Logical operands

The two [pinned evaluators](sources.tsv) stop at the first truthy value for OR and the first falsy value for AND. Otherwise the final operand supplies the value. A numeric zero of either sign and NaN are falsy. Empty arrays and objects are truthy. The result preserves the selected operand's identity and kind, including a string or array.

The [suffix theorems](proofs/Lib.antt) quantify over all later operands. The [Linux parser](../../src/expressions.rt) still visits syntax in an inactive branch, so checking a skipped operand's syntax and running it have different effects. This fold handles successful evaluation with caller-supplied numeric and text observations. It makes no assumptions about whether an unvisited expression would have returned successfully.

The pinned limit is 21,000 UTF-16 units and a tree depth of 50 counting the root. The Linux guard checks a recursion argument up to 128 starting at zero. The two depth inputs are deliberately distinct. The gate excludes other reasons to reject an expression.
