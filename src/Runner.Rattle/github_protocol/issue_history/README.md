# First infrastructure category in publication order

The input stream contains annotations after owner replay, per-severity
limits, message conversion and the job-level annotations switch. A
category can be null, empty or nonempty. These states remain distinct.
Only an infrastructure annotation can change the field. Even one space
is enough to make a stored category permanent.

The proof covers any finite history. Splitting a sequence and carrying
the first accumulator into the next segment gives the same result as
processing the concatenation. Every suffix preserves a nonempty result.
This describes a serial publication order, without assuming that
timeline numbering represents completion order or proving thread safety.

The debugger's disconnection callback can set the field before emitting
its issue. This direct update is modeled separately from the action and
setup exception handlers. The callback observation includes the
[one-time claim and job-context check](../dap_disconnect/README.md).
