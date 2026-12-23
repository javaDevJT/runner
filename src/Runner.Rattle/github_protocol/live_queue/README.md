# Live console admission and delivery

The [reference queue](sources.tsv) considers nonempty lines while depth is below 1,024. A normal pass stops **after** line 501. A shutdown pass drains all available lines. It groups by step, then by hundreds within the step. During shutdown it retains only the last two batches per step, including the last partial batch. These counters have separate scopes. The [existing grouping proof](../console/README.md) also covers interleaved steps and optional first-line numbers.

A [Linux watch](../../src/live_console.rt) keeps the last 500 lines in the current preview and then forms batches of 100. Its offset advances over the entire preview. The first retained group of 501 lines starts at the second line. In a one-step shutdown pass with 201 lines the C# queue starts at line 101 and the local watch keeps all of them.

[Truncation](src/lib.rt) takes one width observation per Unicode scalar after masking. A supplementary scalar costs two UTF-16 units in the reference and one scalar in the local code. After 1,023 single-unit characters, one such scalar causes the reference to retain the high surrogate and add three dots. The Linux string remains complete in that case. The proof stops before JSON escaping, encoding or any host replacement of invalid UTF-16.

The local helper also caps its unsent queue at 1 MiB of JSON message bytes. The pressure and eviction rules treat a message as indivisible. Oversized messages never evict older ones. Reconnect delays are 200, 400 and 600 ms while input remains open or a backlog exists. The model distinguishes the socket's buffered bytes from unsent message sizes. It assumes counter consistency for actual calls and leaves socket state, buffered writes, scheduling and the close timer to the host.
