# Declared enum values

The pinned serializer inventory contains 67 explicit enum attributes
and five more discriminator values marked as data members. The Rattle
model ties each qualified member to its integer and declared name. The
guard derives the AnTT contract independently from the inventory. The
three implicit sequences are timeline states, hook commands and JWT
algorithm identifiers. The source pin covers their declaration order.

A declared name is the input to a formatter. For example, the hook
command's explicit name is `prepare_job`, while `SucceededWithIssues`
still needs the selected formatter. [Encoding](../encoding/README.md)
models specific wire representations. The local hook and trace enums
and additional SDK constants are included for exhaustive declaration
accounting. Membership does not imply use on a GitHub request.
The model covers individual flags, leaving combinations to their callers.
