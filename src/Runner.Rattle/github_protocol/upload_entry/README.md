# Before the first upload byte

The upper upload method checks the ID, handles an empty stream and
then asks the server for an API version. Even with compression disabled
it calls the version helper. A null return causes a fault only if the
caller subsequently reads its version fields.

The lower overload has an independent version call. Its
[validation policy](../file_upload/README.md) also checks alignment for
content identifiers. The [proofs](proofs/Lib.antt) distinguish a missing
version from one that explicitly disallows gzip and apply the saving
test only to memory and temporary-file compression.

The boolean records a helper invocation. A cached location may satisfy
the lookup without another network round trip. Transport exceptions before
a result is available and failures in the compressor are external.
