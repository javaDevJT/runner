# Which response bodies the raw SDK may read

For every combination of status, content headers, declared length,
media type and observed decoder outcome, [the agreement proof](src/lib.rt)
compares two paths. One uses the [production content selector](../../wire_rules/src/lib.rt).
The other combines the [C# media rule](../sdk_content/README.md) and
[typed result rule](../flow/README.md). The media input is the parsed
type without parameters. These requests never use HEAD.

The production selector distinguishes absent and non-JSON content.
Only `Some(true)` permits decoding in the raw client. Both other
answers produce the default reference on a successful typed call.
The VSS [configuration reader](../refresh_policy/README.md) treats a
present non-JSON entity as a failed refresh. That behavior stays
specific to its caller.

| Observation on a successful typed request | Result |
| --- | --- |
| 204, missing headers or zero length | Default, even with apparent JSON bytes |
| Missing media type or text/plain | Default, even when the bytes form valid JSON |
| Application/JSON with unknown length | Invoke the reader |
| JSON null or JsonReaderException | Default |
| Other decoder exception | Propagate |

A failed HTTP status takes the error path first. Its separate text
reader may still run. Successful completion bypasses typed decoding
and preserves the actual HTTP status. The [operation table](../raw_reader/README.md)
identifies the six typed calls and the completion call. The proof assumes
an accurate header parse and decoder observation. It cannot determine
whether an HTTP adapter supplied those observations correctly.
