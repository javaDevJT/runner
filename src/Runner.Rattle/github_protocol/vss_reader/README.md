# The response type selects the reader

The [response theorem](proofs/Lib.antt) checks the result for all 32
runner-used [SDK methods](../locations/locations.tsv). The source guard
rebuilds the theorem statement from their return types. The
[implementation](src/lib.rt) takes the response half of each
[payload signature](../vss_shape/README.md). The table excludes ten
declarations unused by the runner.

| Reader | Methods | After status handling |
| --- | ---: | --- |
| Ignore | 5 | No typed body |
| RawUpload | 1 | Return the HTTP response to the file uploader |
| RawDownload | 1 | Return the stream through the download helper |
| Envelope | 6 | Read the wrapper's `Value`, independently of `Count` |
| JobMessage | 1 | Read as text and use JsonConvert with date parsing disabled and doubles for floats |
| Typed | 18 | Read the declared object through the SDK formatter |

Five list returns and one string use the envelope. The name
`ActionDownloadInfoCollection` belongs to a DTO and does not imply a
top-level collection. The raw file operations still have their own
[upload](../file_upload/README.md) and [download](../file_download/README.md)
outcome checks.

## Config refresh

The request uses `VssJsonMediaTypeFormatter(true)` with the base64 text as
a JSON string. The response uses `SendAsync<string>`. A string implements
`IEnumerable`, so the common response reader accesses the `Value` of
`VssJsonCollectionWrapper<string>`. These decisions are independent.

The [content model](../sdk_content/README.md) distinguishes a null wrapper
from a wrapper with a missing, null or empty value. The former throws and
enters the telemetry path. The latter cases, a 204, and known empty content
return without a write. A nonempty value reaches base64 and JSON decoding.
A service error or a caught read failure reports refresh telemetry and
leaves the cached configuration alone. The report can fail independently.
The [settings and credential gates](../updates/README.md) still apply
before persistence. The [production selection proof](../refresh_policy/README.md)
connects these decisions to both `wire_rules` refresh functions.
Host inputs include decode results and field equality.
