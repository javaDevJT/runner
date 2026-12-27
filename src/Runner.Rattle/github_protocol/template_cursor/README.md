# Sequence items and mapping pairs

The cursor counts rows from zero. A sequence row has one event and a
mapping row has a key followed by a value. The progress theorem assigns
an ordinal to each child. Every move to another child increases the
ordinal by one. The close event has no child.

A failed expression key and a completed insertion both advance twice.
The first advance visits the paired value and the second opens the
next key or reaches the mapping end. The proof relates this path to
advancing directly from the value. Skipping a pair cannot skip the
following row. The SDK initializes the index to zero. This model also
returns the end event when asked to advance an exhausted row.
