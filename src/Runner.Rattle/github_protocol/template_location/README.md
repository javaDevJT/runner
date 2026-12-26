# Diagnostic source locations

The [file table](../template_files/README.md) uses one-based IDs. The
SDK omits the name for an absent or too-large ID. A nonpositive ID instead
fails list indexing. The caller maps these invalid signed IDs to zero.

A nonempty filename and a complete line and column pair can appear
independently. With a source prefix, both readers use an exception's
message. Without a prefix the legacy reader uses the exception's full
rendering. The [manifest receipt](../manifest_errors/README.md) uses
that latter path for exceptions caught directly by the action loader.

Both worker evaluators override the SDK's default message truncation limit
to preserve complete values for later masking. The error list keeps at most
ten messages. A context error can still reach the configured trace writer
when the list has no space. A writer can be empty, and trace delivery is
separate from action issue publication.

These are decisions on the reference side. They do not authorize sending
raw errors, paths, exception stacks or unmasked input to a service.
