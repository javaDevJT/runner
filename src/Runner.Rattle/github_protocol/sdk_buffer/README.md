# What the handler buffers before authentication

Both inner handlers buffer a request body of unknown size unless the
caller explicitly asks for chunked transfer. A known zero length counts
as known. With an existing non-chunked body, a successful return also
sets the chunked flag to false. The flag survives unchanged when there
is no content or the caller selected chunking.

VSS can also buffer the response before it tests for a credential
challenge. A 401 or 407 can therefore encounter a buffering failure
before any token retry. The [completion choice](../sdk_forward/README.md)
reaches the handler as a request option. An absent option defaults to
buffered completion. Headers-only downloads bypass the incoming buffer
even for errors. So do missing content, a missing response, status 204
and a disabled buffer. A declared zero length is not a bypass at this
layer. The [typed reader](../sdk_content/README.md) subsequently checks
content length when deciding about JSON.

The SDK maximum accepts values from zero through 1 GiB inclusive.
It defaults to 512 MiB. These bounds describe the pinned VSS settings.
Allocation, cancellation, stream reads and the size limits set by the
native HTTP adapter are independent observations. The raw handler
omits this inner response read. The outer HTTP client can still wait
for the response body.
