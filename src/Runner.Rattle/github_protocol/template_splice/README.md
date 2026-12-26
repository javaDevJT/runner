# Splicing a mapping

An insertion accepts a mapping or an expression that evaluates to one.
Only a nonempty map opens an inner reader. Its first visible event is
the first key. The enclosing reader suppresses the inner mapping's end
and skips the original operand on its return.

| Outcome | Error | Nested reader | Positive evaluation charge |
| --- | --- | --- | --- |
| Nonempty computed map | No | First key | Released by that reader |
| Empty computed map | No | None | Released immediately |
| Wrong result type or evaluation failure | Yes | None | Released immediately |
| Literal mapping | No | Only if nonempty | None |

The [conversion result](../template_result/README.md) supplies the
observed success, wrong-type or thrown outcome. The size counts only
the supplied mapping's own entries. Duplicate-key and schema checks
occur as the outer evaluator reads the visible entries.
