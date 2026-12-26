# Linux HTTP request input

The [operation headers](../headers/README.md) determine which requests have an explicit Accept value. This layer proves how to deliver that value through the local [HTTP adapter](../../src/http.rt). It links the [production boundary rules](../../boundary/src/lib.rt) to three constraints.

- Check the URL for forbidden bytes. A specified port must be decimal and in 1 through 65535. The caller supplies the parsed scheme and the observed host and loopback decisions. For a non-loopback host the proof requires HTTPS.
- Methods and header names use nonempty HTTP tokens. A tab is representable only in a header value. Quote, backslash and tab are escaped. A forbidden control in any position invalidates the entire value. The Accept proof constructs the complete serialized line with its enclosing quotes and newline.
- Each serialized line fits in 10 MiB minus one byte and the assembled config fits in 16 MiB. The connection timeout is the smaller of 30 seconds and the request timeout. Zero remains zero.

The C# [source anchors](sources.tsv) establish the underlying requests. The size limits, subprocess format and transport restrictions are local policies. The model does not parse the authority, execute curl, validate certificates, interpret the resulting config in curl or establish that every caller installs the modeled headers.
