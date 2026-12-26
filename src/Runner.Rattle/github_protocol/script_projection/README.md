# Projecting a composite script step

The primary pipeline converter and the comparison adapter insert optional keys in different orders.

| Path | Order when all three tokens exist |
| --- | --- |
| Runtime | `script`, `workingDirectory`, `shell` |
| Conversion for diagnostic comparison | `script`, `shell`, `workingDirectory` |

The [lookup theorems](proofs/Lib.antt) prove that either order preserves all three values for arbitrary token handles whenever the run token exists. An empty string token still has an identity. Absence of a run token in the primary converter chooses the separate [action-reference branch](../uses_reference/README.md). The comparison helper can independently construct a map for a partial step and returns null when all three tokens are absent.

Both converters use the [step status test](../job_conditions/README.md) and the same [condition construction](../snapshot_condition/README.md) as the other step-like condition sites. The model takes the parsed tree's status functions and the host's whitespace and trim observations. Blank text and a successful parse with no node default to `success()`. A parse exception leaves the token absent after the diagnostic. The new parser wraps the condition in an expression token. Its string form adds the delimiters and spaces, which the adapter removes with a substring and trim. An already supplied status condition can therefore lose outer whitespace only in the adapter. A generated success guard begins and ends with non-whitespace characters.

Input identities assume successful conversion of present tokens through the adapter's JSON round-trip. This layer does not prove JSON equivalence or expression evaluation. The [comparison policy](../comparison_policy/README.md) keeps the legacy result.
