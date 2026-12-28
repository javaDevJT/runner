# Pipe reads across fragments

Each observation supplies guard cancellation, an optional read count
and the outcome of a zero-byte delay. The model records the first
terminal result. Unused observations cannot change a canceled or decoded
read. The concatenation theorem covers every possible split into a
prefix and a suffix. It prevents losing the accumulated progress of
an earlier short read.

A header always starts at four bytes. A six-byte body interrupted at
the next guard after receiving two bytes enters decoding with a zero
tail of four. In contrast, an integer interrupted between a successful
four-byte read and the post-loop check is canceled. The
[fragment rules](../pipe_reader/README.md) give the local delay and
byte-count behavior.

The model covers finite observations. It makes no liveness claim for
a peer that repeatedly returns zero, and assumes the stream and task
cancellation observations are made in the pinned source order.
