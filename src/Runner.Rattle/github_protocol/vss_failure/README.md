# VSS errors that reach the caller

The [response handler](src/lib.rt) runs on an HTTP response returned by
the transport. Status 407 raises the proxy-specific exception before any
body handling. The file container client delivers other 4xx responses to
its caller. This can lead to a typed read or a file-specific check. The
ordinary VSS client delivers only 2xx here. HTTP 101 ends the
[retry loop](../transport/README.md) but still fails the VSS status test.

Other failures can reach the wrapped error decoder only if the
[content gate](../sdk_content/README.md) identifies JSON. A decode exception
or null envelope interrupts processing before the fallback header. A
successfully decoded envelope can itself unwrap to no exception. The two
flags from `inspect` record whether the SDK reads the error body and
whether it invokes the decoded envelope. `receive` models construction
only in that last case. Its verdict is unchanged if the unused observation
would have produced a different exception.

[Construction](../exception_unwrap/README.md) and
[ancestry](../exception_policy/README.md) decide what survives. The SDK
preserves a VSS instance, including the generic service fallback, even when
there is a service error header. Policy ID zero means that the listener has
no specialized branch for this VSS class. Classes outside the eleven
listener choices require a separate ancestry observation.

In all other cases the SDK creates a service response exception with the
HTTP status. If an ordinary exception exists, it becomes the inner exception.
The first available source for the message is used in this order.

1. The first [URL-decoded](../service_error/README.md) `X-TFS-ServiceError` header value when the header
   exists, even if that value is empty.
2. A nonempty message on the constructed exception.
3. A nonempty reason phrase.
4. No further text is supplied by the response handler.

The [examples](proofs/Lib.antt) cover status precedence, malformed JSON,
inherited and ordinary types, and all four message sources. The returned
classification does not reconstruct the original CLR exception object.
