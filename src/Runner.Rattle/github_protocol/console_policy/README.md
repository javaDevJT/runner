# Console delivery decisions

The production queue admits a nonempty masked line only below a depth
of 1,024. The normal consumer checks its limit after collecting a line,
so a single pass may take 501. Shutdown takes the entire observed queue.
Only then does the worker group by step and split each step into batches
of 100.

The production selector sees a count of remaining lines. The independent
[feed model](../console/README.md) uses the number of chunks. The theorem
`same_slot` relates both for every position, step size and shutdown flag.
For 201 lines from one step, shutdown discards lines 1 through 100 and
keeps the last 101. With 200 lines it sends all of them.

`same_clip` relates the production UTF-16 cutoff and the independent
[queue model](../live_queue/README.md) for any finite sequence of character
widths. The `observed` theorem proves that inspecting at most 1,025 widths
gives the same decision as reading the entire string. At 1,023 UTF-16 units
followed by a supplementary character, C#
retains its first surrogate. A Linux string uses U+FFFD followed by three
dots to represent that truncated ending. This explicit local rendering
decision precedes JSON serialization. The model takes the masked text,
queue depth and step ordering as observations. It makes no scheduling or
delivery guarantee.
