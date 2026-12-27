# Size of one template token

The template reader charges 24 bytes per visited token. A string or
basic expression adds 26 bytes for its text field and two bytes per
UTF-16 code unit. Even an empty string has that overhead. An insertion
directive has only the minimum charge. The same input length therefore
has different costs for a directive and an evaluated expression.

The checked arithmetic rejects lengths outside a signed 32-bit sum.
The [reader budget](../template_budget/README.md) can reject a smaller
representable token. The selector first uses the
[job token decoder](../job_tokens/README.md) so an unsupported wire
tag cannot silently receive the minimum charge.

This models one visit. Traversing child tokens, holding the result of
an expression and allocating output collections each incur separate
charges.
