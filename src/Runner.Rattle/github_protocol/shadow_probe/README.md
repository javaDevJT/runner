# A new evaluator gets a fresh index

A [compact context](../shadow_context/README.md) crosses the wrapper as
pairs. The serializer enumerates the underlying list, including entries
that never reached a [partially built index](../shadow_index/README.md).
The new index starts uninitialized even if the original dictionary has
already been read.

The proofs distinguish a stored null, a missed key, a construction
failure and a non-dictionary. The replay result assumes both evaluators
ask for the same non-null property, the pairs do not change and the
serialization succeeds. It predicts the two observations if execution
continues. It does not imply that the runner catches every exception.

The local decoder stores an ordered vector. A successful indexed lookup
on a well-formed object is covered by the
[expression dictionary](../expression_dictionary/README.md) model.
Reproducing a failing lazy index on malformed incoming pairs is a
separate compatibility boundary.
