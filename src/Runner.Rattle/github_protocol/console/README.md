# Live console delivery

[Source obligations](sources.tsv) follow the two feed clients and the common
queue. [Reporting](../reporting/README.md) supplies the admission, retry and
shutdown rules. This model starts with the ordered lines accepted for a
single dequeue pass. Queue admission truncates at 1,024 UTF-16 code units
plus an ellipsis. Frame splitting later counts serialized UTF-8 **bytes**.

## Stable grouping and batching

For one line, `position` consumes comparisons of each earlier line's step ID
with this line's ID. The first occurrence index orders the step groups. The
number of earlier matches gives the line's zero-based position in its
group. The loop invariant applies to arbitrarily interleaved steps.

Groups are split into batches of 100 lines. With 201 lines for a single step,
shutdown sends lines 101–200 and 201. Each batch's first nullable line number
supplies `StartLine` even if later lines are numbered and the first is not.
The wrapper carries the count, ordered line list and step ID. The same list
and line number are used on REST fallback. Serialization and queue scheduling
are external to this model.

## Framing and retry

`split_frame` returns the first 1,024 bytes and the full suffix. Concatenation
must recover the entire input, including a multibyte code point spanning two
frames. `frame_size` marks the last nonempty fragment. Both clients use text
WebSocket messages.

The Results client initializes the retry counter once for an entire
wrapper. A successful frame preserves the number of exceptions incurred on
earlier frames. The inner loop may observe a null client while reconnecting.
That arm does not change either loop variable. `NoProgress` records one such
iteration without asserting eventual network progress. When no client is
available on entry, the outer method skips the frame loop.

Only the Actions client falls back to the complete REST batch when WebSocket
delivery fails and its cancellation token remains active. The Results-only
queue cannot take that route. Delivery means a completed send observed by
the runner, without any claim about remote persistence.
