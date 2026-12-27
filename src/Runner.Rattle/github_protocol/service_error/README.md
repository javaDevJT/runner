# Service error header

The [message function](src/lib.rt) selects the first
`X-TFS-ServiceError` value at the SDK's
[response wrapping step](../vss_failure/README.md). A present header takes
precedence over both an ordinary exception message and the reason phrase.
It can supply empty text or even null when no first element exists.
A preserved VSS exception keeps its own message.

The [decoder](proofs/Lib.antt) takes UTF-16 code units. It translates a
plus to a space, consumes two hexadecimal digits after a percent sign
as a raw byte and recognizes four hexadecimal digits after a lowercase
`%u` as a single code unit. A malformed escape consumes just the percent
sign, so later characters can themselves start escapes. Decoded bytes
never enter this parser a second time.

Each `Utf8` run is one call to `Encoding.UTF8.GetChars`. A literal non-ASCII
unit or any valid `%u` escape flushes that run first. Adjacent literals
produce no empty calls. This keeps split runs, invalid sequences and
individual UTF-16 surrogates observable. UTF-8 decoding and replacement
of invalid bytes within each run belong to the host. The source uses
this decoder for a received error header. [Outgoing query
encoding](../query_codec/README.md) has a different policy.
