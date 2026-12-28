# Sending an anonymous pipe message

The listener writes the tag before the string helper measures the
encoded body. An oversized message can therefore leave a tag with no
following length. The model assumes encoding returned a byte array and
uses its observed size, including any replacement performed for invalid
input.

The length is a separate write. A cancellation check follows that
write. Successful zero-length messages still request a payload write
and a flush. Cancellation or failure during an awaited operation is a
failed return from the corresponding write or flush.

The stop theorem composes the [shutdown tag](../handoff/README.md)
with this order. An empty string has the same zero byte length in both
encodings. Other payloads require the measured UTF-16LE byte length.
