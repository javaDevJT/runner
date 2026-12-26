# Sources of generated context names

`PipelineTemplateConverter` registers explicit IDs before filling the
gaps in the enabled output sequence. It uses the registry image or the
repository name, with distinct empty-name fallbacks for the two local
aliases. Unnamed script steps use `run`, regardless of command text.

The repository-type check is supplied after the caller's ordinal
case-insensitive comparison. The selected text is converted to UTF-16
before the [segment builder](../context_segment/README.md) normalizes it.
This selection does not inspect a local action or fetch an image.
