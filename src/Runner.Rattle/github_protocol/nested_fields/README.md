# Configuration and nested declarations

This model covers the persisted runner settings, background control steps,
resources, snapshots, template tokens, context dictionaries and their pairs.
It also records ten ignored declarations. The name used for the nullable
hosted setting belongs to the backing field. The public computed getter is
ignored. A stored `false` survives serialization and disables automatic host
selection. See [hosting](../hosting/README.md) for its effect.

[The declaration check](../adjacent.py) derives the specification from the
C# attributes and validates the specializations used by the job. In the
resource reference the parameterized literal has the string specialization.
An absent key, an empty string and a default scalar are separate states.
Requiredness in the descriptor refers to the data contract.

These rules apply before custom converters. For the actual primitive or
tagged forms of context and template data, use [payload](../payload/README.md).
The private fields of an expression value describe storage. A converter can
serialize the whole expression as a scalar. The JIT bundle itself contains
base64 file contents, including settings loaded later by the runner.
