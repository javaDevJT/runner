# GitHub artifact plugin transfer

[Source map](sources.tsv) · [Rattle](src/lib.rt) · [AnTT specification](specs/Lib.antt)

The built-in `upload-artifact` and `download-artifact` plugins use the
`artifactName` / `artifact` compatibility inputs when nonempty, otherwise the
current `name` input. Download defaults its destination to the artifact name.
Relative paths are resolved under the GitHub workspace. Filesystem traversal,
path normalization, and the runner's plugin-name dispatch stay outside this
wire model.

## Pipelines API

`PipelinesServer` gets `PipelinesHttpClient` from the job's `VssConnection`.
Create uses a dummy definition id of 1 plus the build/run id and sends an
`ActionsStorageArtifact` body with `Name`, `ContainerId`, and `Size`. Download
gets the named artifact for the same definition/run pair. A missing response
fails the action. A found response supplies its name as the container item
path and its container id to the file client.

The generated client sends create as POST and lookup as GET to the Pipelines
artifact resource at API version 6.0, resource version 1. Lookup carries
`artifactName` in the query. The server methods return an `Artifact`, which the
plugin casts to `ActionsStorageArtifact` (the response schema includes
`ContainerId`, `Size`, and `SignedContent`).

The publish plugin associates from a `finally` block once it enters the copy
section. A copy exception leaves the initialized size at zero but still
attempts the association. Invalid inputs that fail before that section do not
reach this modeled boundary.

## File-container API and connection

The file client clones the VSS connection settings, keeps the original URI and
credentials, and sets `SendTimeout` to at least 600 seconds. It does not add a
separate artifact bearer token. Plugin calls use the empty scope identifier.
Item requests bind the `containerId` route to `itemPath` and
`scopeIdentifier` query values. The list request leaves `includeDownloadTickets`
and `isShallow` unset, so both remain false. Downloads use GET and request
`application/octet-stream` with API `1.0` / resource `1` in the Accept value.

Uploads use PUT. The SDK default chunk size is 8 MiB and caps caller-selected
chunks at 24 MiB. A zero-byte file sends a PUT without a chunk range. Nonempty
chunks send `Content-Type: application/octet-stream`, `Content-Length` for the
chunk, and `Content-Range: bytes start-end/total`. The plugin's convenience
overload tries gzip when the negotiated resource supports it and keeps the
compressed stream only when it is smaller. A compressed chunk also sends
`Content-Encoding: gzip` and `x-tfs-filelength` for the original file size.
The lower SDK overload can send `x-vso-contentId` as base64. The artifact
plugin passes no content id. That lower overload requires content-id chunk
sizes to be a multiple of 2 MiB. With a content id, a `201 Created` response
stops chunking because the server already has the content. The optional
`uploadFirstChunk` setting also stops after the first successful chunk. The
plugin leaves it false.

The [payload proof](../file_upload/README.md) binds each Content-Range to
the source bytes on all three possible attempts. Between retries the SDK
waits 5,000 to 9,999 milliseconds. Cancellation stops retrying. The common
client throws on proxy authentication (407) before the file client sees a
response. Other returned 4xx statuses stop chunk retries.

The [upload rules](../upload_attempts/README.md) distinguish the response
from a thrown exception. Only `201 Created` adds the original byte count.
A returned 200 queues the file. A 409 reports an error and continues.
A nonempty retry list causes a one-minute wait and one more pass over
the listed files. A nonempty list after that pass throws.

Container-item listing also has up to three attempts, with 5–15 second
backoff between failed queries. Cancellation passes through. An empty
successful listing completes with no files. A download requires a successful
HTTP status and binary content. `204 No Content` and unexpected media types
raise errors, while gzip responses are decompressed. The [download
attempts](../file_download/README.md) describe retries of the whole file
and why a new plugin instance cannot start the advertised second batch.

The pure contracts bind the request's path, scope, ids, chunk range, content
length, optional transfer flags, and response classification. Local file
enumeration, stream compression outcomes, HTTP serialization, and VSS
transport internals remain runtime inputs to the model.
