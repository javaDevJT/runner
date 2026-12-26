# Interpreting uses inside a composite

The pinned pipeline converter handles a lower-case `docker://` prefix first, preserving the entire image suffix. Even an empty image is a reference at this stage. [Image preparation](../action_setup/README.md) checks it later.

A workspace path beginning with `./` or `.\` survives intact, including any `@` character. This byte model assumes an ordinary prefix comparison for the two current-culture .NET checks. The `$/` form strips only the leading forward slashes after the prefix and rejects any `@`. Its path can be empty. The feature flag controls [the later resolution](../embedded_load/README.md), independently of this conversion. All other strings use [the external repository grammar](../uses_repository/README.md).

The tuple carries one discriminant, the repository name, a path or image and the ref. Empty byte lists stand in for unused fields. The two error tags distinguish the early self-reference rejection from the incomplete step left after a general validation error. A missing or non-string `uses` token is outside the decoded-string input. These rules describe parsed composite YAML. GitHub can send top-level steps as typed references.

[Manifest comparison](../comparison_policy/README.md) still returns the legacy manager's result or throws its exception. The newer parser's conversion back into the legacy shape is for comparison only. Its use of the last `@`, slash-only splitting and a case-insensitive Docker prefix does not set the grammar for the executable result.
