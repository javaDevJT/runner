# Authorization and HTTP settings

[Routes](../routes/README.md) chooses the credential source. `for_operation`
then applies `authorization` with the value from that source. No proof requires
the tokens to be distinct. In particular all three storage PUT operations omit
the Authorization field for every supplied value. The URL itself carries the
grant. [Uploads](../uploads/README.md) specifies the Azure fields.

| Source | Explicit header or input |
| --- | --- |
| JIT registration and removal | `basic`, mask Base64 of UTF-8 `github:{PAT}` |
| Tenant, groups, lookup, registration, removal | `RemoteAuth` and the runner token |
| OAuth request | Client assertion in the form |
| VSS connection | Connections negotiate issued credentials |
| Runner OAuth or job bearer | `Bearer` and the selected token |
| Tarball | [Archive policy](../archives/README.md) selects omission, Bearer, or masked Basic with the `x-access-token:` prefix |
| Legacy update or worker HTTP probe | Bearer only with a nonempty token |
| V2 update, health probes, signed storage | Omit |
| .NET checks | `token` only with a nonempty PAT |
| Node HTTPS check | `token` even if the string is empty |
| Node CONNECT | `Proxy-Authorization` using Basic only when either proxy field is present |

`EncodeThenMask` identifies the exact bytes passed to Base64 and the requirement
to register the encoded string with the masker. The platform performs encoding,
masking and header serialization. `ProxyBasic` has its own header destination.

The Accept projection records direct client assignments before framework
defaults. Generated VSS resource requests use [negotiated versions](../exchange/README.md).
Retry inputs count attempts starting with one, after normalizing loops that
count prior failures. The separate SDK retry handler applies the same marker
on its own attempts. The settings projections describe additional headers,
so `None` leaves an existing header intact. Raw settings append no operation
name and have no VSS redirect, agent, or content-length workaround.

The subsequent handler stage honors explicit chunking. With non-chunked
content it buffers only unknown lengths, then turns chunking off. VSS also
supplies a missing end-to-end ID and asks for user data after token refresh.
Both settings objects skip empty Accept-Language entries.
