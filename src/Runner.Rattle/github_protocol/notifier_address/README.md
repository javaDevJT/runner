# Local host notification address

The optional Linux host notifier keeps two distinct byte orders.
The 16-byte endpoint uses little-endian port and CID fields. Its last
four bytes are untouched by the runner. The [proofs](proofs/Lib.antt)
reuse the [word layout](../pipe_word/README.md) and establish a round
trip for all endpoint values, independently of those last bytes.

This local endpoint is separate from the GitHub session. The proof
constructs no socket. It assumes the address supplied for decoding
contains at least the two complete fields.
