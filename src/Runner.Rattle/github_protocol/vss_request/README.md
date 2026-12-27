# From VSS operation to request

[The request proof](src/lib.rt) binds one SDK operation to the resource ID,
HTTP method, credential source, requested timeout, request and response
types, negotiated headers, route values and ordered query slots. A missing
resource and an unsupported API version are distinct failures. Neither
produces a send plan.

For example, the listener and a worker can both request packages. In the
[worker example](proofs/Lib.antt), the warning flag selects the system
credential, asks for five packages and suppresses the token. The listener
uses its primary credential, asks for one and requests the token.

| Operation | Accept | Content-Type on the body |
| --- | --- | --- |
| File download | Binary, API 1.0 and resource revision 1 | No body |
| Empty file PUT | JSON, negotiated API and revision | No body |
| Nonempty file PUT | JSON, negotiated API and revision | Binary with the combined API version |
| Log or attachment | JSON, negotiated API and revision | Binary even for an empty stream |
| Other typed request | JSON, negotiated API and revision | JSON when content is present |

Here binary means `application/octet-stream` and JSON means
`application/json`. Major versions above one use the combined form in
Accept. Parameters in this proof cover API versioning. The formatter adds
its own encoding details. The file client's download replaces Accept only
after negotiation. No pinned runner caller enables the SDK flags for
excluding URLs or lightweight responses.

The [resource lookup](../resource_catalog/README.md) supplies the observed
catalog row. The [route proof](../vss_path/README.md) returns the exact
input to System.Uri. The host supplies the resulting query, which can
differ from the original query. [Query assembly](../query_fields/README.md)
then returns its replacement, including the leading question mark if one
is present. The model exposes both pieces to avoid equating the pre-parse
string with a possibly normalized absolute URI.

This contract covers request planning. The caller remains responsible for
providing actual credentials, serializing the typed body, adding any
method-specific headers and sending the request.
