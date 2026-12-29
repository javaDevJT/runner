# Notification length and admission

The local host notifier serializes a new-secret event to UTF-8.
Treat the entire event as sensitive. No redaction is assumed.
Its network-order prefix is four bytes long and describes only the
serialized payload. In contrast the [address](../notifier_address/README.md)
uses native little-endian port and CID fields.

This [model](src/lib.rt) receives a byte count. It neither processes
secrets nor opens a socket. The [largest arithmetic example](proofs/Lib.antt)
checks the signed length limit. Actual memory limits and serializer
failures can prevent construction earlier. A late callback can reach a
closed unbounded channel and discard the failed offer.
