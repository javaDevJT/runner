# When the Linux reader splices an array

The caller observes an array result and passes the normalized kinds of
its parent and source item. The SDK skips both boundaries only when
a sequence item is a basic expression. The normalized expression kind
is 5. Its wire tag is 3.

The proof feeds that decision into the [ordered item projection](../template_items/README.md).
A literal nested array remains one item. A mapping value and a root
result keep the entire array. A spliced result contributes its immediate
children once, retaining their order, multiplicity and identity. Those
children are evaluated data and are never read again as instructions.
