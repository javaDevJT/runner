# Producing timeline pages and Results blocks

[PagingLogger](sources.tsv) writes every masked row twice. It opens
both writers on the first write. Each receives the UTC round-trip
timestamp, a space and the message, followed by a newline. Only the
UTF-8 byte count of the timestamped row contributes to rotation. The
BOM and the newline added by the writer contribute nothing to that count.

| Destination | Trigger after a write | At end of input |
| --- | --- | --- |
| Timeline page | At least 8 MiB | Close and queue the current page |
| Results block | At least 2 MiB | Queue the current block with the final flag |

Each crossed threshold closes **one** file and opens its successor at
once. A 9 MiB row goes to one file per sink, intact. If this is the
only row then both destinations also get a final file with zero rows.
A never-used logger emits nothing. Repeated end calls have no effect
until the next write.

**Zero rows and zero bytes differ.** The `disk` contract uses the Linux
runtime convention for `StreamWriter` with an explicit `Encoding.UTF8`.
A successful flush writes the three-byte preamble `EF BB BF` at the start
of each new file, even with no rows. Each `WriteLine` contributes the
stamped row and a final `0A`. The host supplies correctly encoded text.
This convention is an assumption about the CLR, recorded separately
from the source-backed checks of writer creation, writes and flushes.

The [model](src/lib.rt) tags a write with an arbitrary opaque identity
and the measured width. The [induction proof](proofs/Lib.antt) shows
that flattening either sequence of files returns all original row
identities in order, including repeated identities. The proof checks
the cut after each row and the different empty-file cases. Widths use
a widened sum. Correspondence requires the upstream signed byte and
file counters to stay in range and the supplied width to match the
measured row. File I/O, timestamp formatting and text decoding are host
operations.

A write contributes one line plus one per LF in the payload. A CR
alone adds none. Console numbering starts at the previous total plus
one. The log metadata uses the cumulative total after the write.
`line_numbers` signals a total outside the upstream signed 64-bit
counter range. Rotation resets only the byte count of the rotated file.

Both `threshold` and `append` call the production
[rotation decisions](../../wire_rules/src/lib.rt). The contracts check
their results against the original producer for arbitrary row sequences.
The host is responsible for writing those files and delivering them to
the [upload queues](../log_dispatch/README.md).
