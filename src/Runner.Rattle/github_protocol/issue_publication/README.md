# Composing retention and annotation publication

The inputs describe one owner with two ordered lists. The first
contains its direct issues. The second is its collector at completion.
Each item includes the severity, whether the masked message or its
fallback permits conversion, the infrastructure flag, and a nullable
category. The supplied conversion result can be computed by the
[message and ownership contracts](../preparation_owner/README.md).

The model advances the [retention counts](../issue_replay/README.md)
before applying the [category transition](../issue_history/README.md).
A blank error can use the tenth slot, drop a later infrastructure error
and still allow a warning to supply the category. A theorem over
arbitrary sequences proves that concatenating the two lists has the
same result as carrying the full state between them. Completion of a
new owner resets the counts. A separate induction proves that no
suffix, including a disabled job branch, can overwrite a nonempty
category.

A disabled job-level branch returns the original category. This does
not assert that job logging or timeline updates stop. The projection
assumes a concrete order of owner completion and a completed collector.
