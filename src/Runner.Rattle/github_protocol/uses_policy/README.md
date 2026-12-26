# Repository selection at the worker boundary

The proof calls the actual `manifest_rules` policies. It checks which [converter branch](../uses_reference/README.md) is selected on every input, the validation predicate on all split observations, and the [resolved origin](../embedded_load/README.md) after independent fallback. Self and external validation errors stay in their respective branches.

The external input count corresponds to nonempty slash or backslash separated pieces before the first `@`. The three observations mean a separator exists, the suffix contains another separator, and the suffix is nonempty. There is no trimming. The worker's string splitting, JSON lookup and conversion to UTF-8 feed those observations. A present empty parent field must suppress fallback. For typed references the caller must preserve missing parent fields individually.

For `docker://` with an empty suffix, the pinned converter emits an image. The current worker rejects it at conversion. The [preparation](../action_setup/README.md) rule reports the later image error separately. The equations do not establish equality of these two error locations or validate filesystem access.
