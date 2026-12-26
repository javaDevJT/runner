# Array membership and substring search

The [demand decision](../expression_order/README.md) runs the right
operand exactly once for a primitive receiver or a nonempty array.
A dictionary receiver or an empty array returns false. Once the right
operand is available, the two branches use different tests.

* A primitive receiver performs an ordinal-ignore-case substring search
  when the requested value is also primitive. The host supplies the search
  result on the two converted strings.
* An array uses [abstract equality](../comparison_result/README.md) for
  each item. The right argument becomes the first operand of that test.
  The proof checks that any successful prefix is decisive, independently
  of the remaining items.

The proof covers false comparing equal to a null member and a collection
matching only the same reference. The observations for each comparison
are supplied after canonicalizing the member. They share the same
already-evaluated right operand.
