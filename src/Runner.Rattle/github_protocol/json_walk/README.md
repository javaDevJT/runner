# Traversal between expression writes

The SDK visits one child at a time. It pushes a frame only for a nonempty
collection. A mapping emits a key immediately after the push and before
each subsequent member value. The frame survives until there are no more
items. Empty containers and scalars go directly to the ascent decision.

The model takes the count and enumerator results as observations from a
consistent collection. The climb operation tracks depth and budget for
one completed child. The induction covers any run of exhausted parents.
It proves that splitting this run at an arbitrary point preserves the
result, including failure of an inner reservation.

The host supplies JSON collection order. The proof covers the ordering
decisions, [scalar dispatch](../json_leaf/README.md) and [charges on
close](../json_fragments/README.md). It does not require a particular
implementation of a stack or enumerate host object contents.
