# Request options and session fallback

Each SDK client marks the request before applying its header policy.
The two settings keys and the VSS completion option are distinct.
A resend reusing the same request skips this block. The credential
stage remains separate.

The VSS handler tests for a missing session header after ApplyTo.
The fallback function can select the trace activity when used alone.
The composition with the [session field](../headers/README.md)
proves that on the pinned successful path, the field already exists
at this check. A prior field survives unchanged. The ExpectContinue
assignment still runs on the first VSS application.

Assumptions are successful option lookups where marked, a formatted
session GUID, no exception during header application and no concurrent
header removal. The models describe the current settings classes,
excluding a different overriding implementation of ApplyTo.
