# Results upload protocol

These transitions operate on a single queue item. The [source map](sources.tsv)
pins the sequence to `ResultsHttpClient` and `JobServerQueue`. The state machine
calls the [reporting policies](../reporting/README.md) and returns typed
[request operations](../routes/README.md). The
[direct reader](../direct_reader/README.md) distinguishes signed URL,
metadata and PUT responses before these transitions.

A client first posts for a signed URL with the job bearer token. In the raw
storage path, PUT credentials come from that signed URL. Metadata goes back
to Results with the job token. Selecting the Azure SDK requires both
`useSdk` and the exact string `BLOB_STORAGE_TYPE_AZURE`.

| Item | First transfer | Next operation after success | Metadata |
| --- | --- | --- | --- |
| Summary within its limit | Block | Notify | Byte size |
| Diagnostic log | Block | Done | None |
| Log, first and final | Block | Notify | Total lines |
| Log, first and nonfinal | Create append blob | Append, then done | None |
| Log, middle | Append | Done | None |
| Log, last after earlier blocks | Append | Seal separately for SDK, then notify | Total lines |

A failed storage call aborts the operation. The raw append URL adds
`&comp=appendblock` and, for a final block, `&seal=true`. The Azure HTTP
header `x-ms-blob-sealed` uses `True` or `False`. Log callers request
`Content-Type: text/plain` only for block upload or append creation. The
header projection covers explicit additions and leaves framework defaults
and duplicate-header handling to the HTTP client.

A negative signed summary size limit rejects all file sizes. There is no
step-log size check on its returned soft limit. A null response, a missing
URL, and a storage exception are distinct inputs. The summary branch
checks the response object and delegates URL handling to the upload helper.

Only a successfully decoded metadata reply with `ok` completes a notification.
The metadata helper reads the body returned by its transport directly.
The three raw storage calls explicitly test the HTTP success status.
Deletion is an attempt after a successful handler return with `DeleteSource`
set. Filesystem results, retries inside Azure and transport failures are
external observations.

The model projects the URI parser's cleaned address and SAS query. It does
not parse arbitrary URLs, manufacture signed data, or simulate the remote
storage service. Its stage transitions describe the call order and failure
boundaries of the pinned runner.
