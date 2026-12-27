# Choosing a VSS sender and response owner

An additional header collection is independent of the response type.
The worker's legacy renewal supplies a dictionary even when it has no
orchestration ID to add. The agent-specific helper forwards the
optional response callback through both overloads. Its default is
the ordinary VSS content reader. The inherited status handling
must succeed first. Once it returns, a typed helper owns and disposes
the response even if its callback throws.

The [reader model](../vss_reader/README.md) distinguishes a custom
JSON formatter from a custom response callback. For example,
GetJobMessage changes JSON reading inside the ordinary typed path.

| Result | Handling after the shared send |
| --- | --- |
| Typed value or envelope | Run the selected reader and dispose the response |
| Untyped or ignored | Return the response to caller code |
| File upload | Return the response after normal buffering |
| File download | Return as soon as headers are available |

The streaming flag refers to the requested completion mode. It does
not guarantee when individual bytes arrive or when a handler releases
resources. The upload and download contracts describe the caller's
next steps.
