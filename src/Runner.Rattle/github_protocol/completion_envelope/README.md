# From an error reply to a completion stop

The plan-event and job-finish clients share the ordinary
[VSS status check](../vss_failure/README.md). A success response
does not enter this error path. HTTP 407 throws before the SDK
looks for a wrapped exception. A service error needs parsed content
headers, a length other than a known zero, and a media type of
`application/json` ignoring case. A missing length allows a read.
Only an object decoded from this body can supply the type.

The [exception resolver](../completion_types/README.md) consumes
the original key and a normalized SDK type name for the outermost
exception. The candidate classes all declare the string-plus-inner
and string overloads. The former wins. The invocation observation
means the outer object was successfully constructed. A missing or
malformed wrapper, a failed constructor or a nested exception alone
cannot take a typed stop. Exception text is never used to match a
class.

A false stop covers both success and failures that do not enter a
typed catch. The caller distinguishes those cases before applying
the [retry schedule](../completion_control/README.md). The native
adapter treats recognized names in valid envelopes as constructible.
Assembly loading and constructor side effects remain outside this
proof.
