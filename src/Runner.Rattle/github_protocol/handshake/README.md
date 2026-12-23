# Session identity and the message envelope

`owner` and `open` project the initial request before DTO serialization. Both
listeners advertise the configured agent ID and name, package version, local
OS description and a machine/PID owner. Only the V2 listener sets the optional
broker marker. The PID input is already formatted. The Linux target's fixed
query spellings are `Linux` and `X64`, distinct from the OS description. Status
starts at `Online`, changes to `Busy` on job dispatch, then returns to `Online`.

| Client operation | Ordered query parameters before encoding |
| --- | --- |
| Legacy GetMessage | sessionId, lastMessageId?, status?, runnerVersion?, os?, architecture?, disableUpdate? |
| Broker GetRunnerMessage | sessionId?, status?, runnerVersion?, os?, architecture?, disableUpdate? |
| Broker Acknowledge | sessionId?, status?, runnerVersion?, os?, architecture? |
| Legacy DeleteMessage, broker DeleteSession | sessionId |
| Legacy DeleteAgentSession | No query. The VSS route carries sessionId. |

A question mark means that the client omits null. Empty strings still pass
the client guard. GUIDs use `ToString()`, the legacy Int64 cursor uses
invariant culture, status uses the PascalCase enum name and the setting uses
lowercase `true` or `false`. Neither the nullable session ID nor the nullable
cursor is a substitute for the runner request identifier. The acknowledgement
keeps that identifier in the JSON dictionary under `runnerRequestId`. Linked
cancellation bounds the call to five seconds. The [session policy](../sessions/README.md)
defines admission, failure handling and message deletion.

`incoming` takes a scratch copy of the exposed message-type bytes. The original
legacy poll can return the exact migration marker. After migration, dispatch
the broker response with `legacy_listener = false`. The two additional exact
tags request token or configuration refresh. Six other comparisons use ASCII
case folding for the documented wire vocabulary. All unrecognized names and
invalid UTF-8 inputs map to `Unknown`. The proof covers this ASCII protocol
vocabulary and byte preservation of projected strings. It assumes .NET
formats GUIDs, numeric IDs and the extracted OS description before projection.
