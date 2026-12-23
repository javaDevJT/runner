# The two debugger framing paths

The [WebSocket bridge and debugger](sources.tsv) both use byte-count
framing. Their readers differ.

| Observation | Debugger input stream | Bridge reading debugger output |
| --- | --- | --- |
| Prefix, ordinal ignore-case | `Content-Length: ` including the space | `Content-Length:` |
| Field parse after trimming | Invalid Int32 fails immediately | Ignore malformed values |
| Repeated length | Last successfully parsed integer if no error | First parseable integer |
| Missing or negative final length | Error | Error |
| Body size | At most 10 MiB, inclusive | No extra length limit in this parser |
| Source closes mid-body | End-of-stream error | Partial message left unsent |

`line` models a byte read before the next header character is added.
The debugger's line cap is 8,192, including the CR before LF. A header
that reaches EOF without CRLF returns any partial text once, then no
line. The bridge searches its buffer for a complete double CRLF first.
`headers` takes the observed prefix categories and Int32 parses in
wire order. The booleans in `Length` record whether the literal space
was present. The integer result includes negative values. An invalid
header anywhere after the first parsed bridge value has no effect.

In the opposite direction the bridge counts **accumulated** payload bytes
for binary or text WebSocket fragments against its configured limit
(default 10 MiB). It closes an oversized message with MessageTooBig,
skips empty messages and adds the same ASCII prefix the debugger writes.
The decimal representation of the byte count, successful stream writes,
UTF-8 decoding, underlying Int32 buffer arithmetic and cancellation are
external observations. This model covers intact buffers within the
reference process limits.
