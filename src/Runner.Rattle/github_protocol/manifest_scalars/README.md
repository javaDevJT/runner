# Action manifest fields and compact mappings

The upstream parser consumes mapping events. The Linux reader computes
the byte column after a dash and following spaces for a compact mapping.
The contract links the production offset to the exact remaining slice.
Two positive positions satisfying the space and terminator constraints
must coincide. YAML tokenization, tab policy and block folding lie outside
that byte contract.

[Literal conversion](../yaml_values/README.md) covers the pinned C#
string-only input definition. The `allowed` and `local_default` contracts
preserve the earlier Linux decisions as regression cases. They show
where treating a candidate keyword or number as a resolved value changed
the result. The following inputs are plain and untagged. Numeric
rendering comes from the host.

| Input | Pinned reader | Earlier Linux decision |
| --- | --- | --- |
| `runs.main: 1+2` | String `1+2` | Rejected by the numeric alphabet |
| `runs.main: 1.00` | String `1` for G15 rendering `1` | Rejected by the numeric alphabet |
| `default: 1.00` | String `1` for that rendering | String `1.00` |
| `default: TrUe` | String `TrUe` | String `true` |

A quoted input default preserves the supplied text on both paths,
independently of the numeric conversion observation. An unquoted null key
stringifies to empty and cannot pass a nonempty upstream input-key definition.
These proofs concern decoded values. They do not parse arbitrary YAML or
prove that every caller applies the expected schema.
