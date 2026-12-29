# Compression capability and the PUT request

The plugin requests API 1.0 revision four. The SDK
[negotiates against the discovered location](../api_version/README.md)
before deciding whether gzip can be used. Revision one permits an ordinary
PUT. Revision two also permits gzip. A server limiting the API to a
lower major version negotiates revision zero.

The capability check returns no version if the location is absent or
its minimum is too new. During request construction those outcomes raise
different errors. The [cases](proofs/Lib.antt) assume a stable, successfully
read catalog and the nonnegative two-component API versions used by
[the uploader](../file_upload/README.md).
