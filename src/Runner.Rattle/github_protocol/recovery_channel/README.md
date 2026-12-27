# The four recovery requests

The listener obtains a worker VSS client from the job endpoint. The
reference sends a timeline GET with `includeRecords=True` and no change
identifier. Each selected record without a log needs a TaskLog creation.
Each readable page then supplies an append request. A single PATCH can
publish new log references after all pages finish. Creation and append
share a location and verb. Their route arguments and payloads differ.

The timeline identifiers play different roles. The file filter compares
against the timeline **returned by the GET**. Both GET and PATCH use
the timeline identifier **from the job message**. Appends use the log
reference's ID. The query model takes the previously discovered URI as
an observation. The dispatcher uses no cancellation token that can
interrupt these cleanup requests.

The proofs select the requested SDK version, payload kinds, route
arguments and query before transport. They leave VSS discovery,
response decoding and network outcomes to their own contracts.
