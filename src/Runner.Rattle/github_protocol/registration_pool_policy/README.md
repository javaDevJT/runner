# Selecting the runner group

The [production rules](../../identity_rules/src/lib.rt) decide which name to request and whether a row is eligible. The search using these predicates must give exactly the result of the [listener selection](../registration_groups/README.md) for every finite list of normalized service rows.

The prompt is bypassed when all rows are hosted. Only the first internal row then counts. Otherwise the prompt uses an accepted argument, the name of the first internal row, or the literal `default` in that order. A present empty internal name survives this choice and can fail the required prompt later. The match then requires a non-hosted row. A hosted internal row can supply a hint but cannot override a failed name match.

Group IDs and spelling identities remain paired. A missing name has no comparison key. The proof assumes stable identities for the decoded rows and a key that implements OrdinalIgnoreCase. Name decoding, culture-independent case folding and prompt validation are separate obligations.
