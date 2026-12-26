# Job volume target isolation

The [upstream parser](../container_fields/README.md) distinguishes
`/target:ro` from `source:/target` and preserves unknown forms.
The Linux implementation adds a separate restriction after choosing
the target. An allowed destination must be absolute, normalized and
disjoint from system mounts. The same rule protects hook and direct
jobs. An entry with more than three colon-separated parts fails here.
For this rejected shape the proof returns the reference parser's
raw target for inspection. The adapter may check only the first
part since it never mounts that value.

A candidate can shadow a system destination or be shadowed by one.
The two calls to the [directory predicate](../action_mounts/README.md)
test both directions, including equality. A spelling that merely shares
a byte prefix passes this particular check. A slash followed by an
empty component, a dot or a pair of dots fails the spelling check.
The [path filter](../../container_rules/src/lib.rt) separately rejects
commas and ASCII controls.

The adapter supplies the original colon split, the slash-separated
target components following the first slash, and both comparisons
for each bound destination. The contracts do not inspect filesystem
links, user volume sources, engine option parsing or Docker state.
These admission limits are deliberate local protections.
