# Comparing identities across authorization URLs

The checker compares the first claim of each expected type. Types are supplied after .NET invariant lowercasing. Values are opaque ordinal identities, with zero reserved for empty. The proof does not require token material. The checker examines `owner_id`, `runner_id`, `runner_group_id`, `scale_set_id`, `is_ephemeral` and `labels` in that order, irrespective of token order. The return value is the zero-based position in this list.

A missing baseline claim, or an empty first baseline value, cannot trigger a deferral. A nonempty baseline value requires the same value in the first alternate claim of that type. Later duplicates cannot help. The first difference defers migration for 60 minutes. Even if the baseline is missing every expected claim, extra alternate claims do not trigger deferral.

The token flags each mean a nonempty VSS OAuth access token. Parsing and extracting both ordered claim sequences are observations. The [reporter](../migration_sender/README.md) can receive the deferral event. The original trace may include claim values. These contracts use only symbolic identities and never emit the values.
