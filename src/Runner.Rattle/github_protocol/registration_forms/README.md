# Tenant and registration dictionaries

The [remote routes](../routes/README.md) use dictionaries built inline in
C#. They have no top-level annotated class. The [contracts](src/lib.rt)
pair each key with the value passed by the pinned caller. An index denotes
a logical member, independent of object ordering. Positions beyond each
closed set return no member. Public key material is opaque.

The tenant request includes the configured URL and a `runner_event` of
`register` or `remove`. The registration request includes URL, group ID,
name, version, both Boolean flags even when false, labels and the public
key. The [administration decision](../registration/README.md) adds
`runner_id` and `replace` together for an actual replacement.

## Labels

For a successfully configured Linux x64 agent, the default objects are
`self-hosted`, `Linux` and `X64`. Disabling them requires at least one
user label. The production selector checks the 256 UTF-16 code-unit
limit for each label and skips empty segments and earlier user labels.
The input list represents the observed iteration order of
the case-insensitive user set. The string comparer is a host observation.
A new user object with the name of a system label remains distinct in
the AgentLabel set. There is no ordering guarantee on hash sets.

`StringUtil.ConvertToJson` uses the default VSS formatter. Dictionary
keys stay as written. Each label uses the [AgentLabel field
map](../queue_fields/README.md) and the [declared enum](../enum_values/README.md).
The contract checks that the production label type agrees with the
formatted enum in both cases. The entries include `id` zero, the label's `name` and
`type` as `system` or `user`. The underlying enum ordinals are 0 and 1.
The [proofs](proofs/Lib.antt) distinguish the two labels even when both
names read `Linux`. The model describes JSON values before formatting
whitespace, escaping and transport.
