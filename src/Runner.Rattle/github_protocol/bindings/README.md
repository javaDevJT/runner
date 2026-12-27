# Endpoint selection and credentials

This model removes the need to hand a matching index, URL and token to the
proof separately. Construct one opaque row for each decoded endpoint. Preserve
the original order and all entries. Ordinary lookups use the production
ASCII-insensitive name comparison. The dispatcher’s log recovery path uses an
exact case-sensitive comparison. The built-in plugin’s first-match rule is
separate from the worker’s unique-match rule.

`flags` proves that the slice sent to the production selector represents every
original row in order. `unique` uses that index to fetch the matching row and
checks its scheme and token with the production credential rule. An invalid
first match cannot be silently skipped in favor of a second match.
[Theorems](proofs/Lib.antt) establish that the selected position is true in the
projection and that the URL and token belong to the row at that position.
[Flow](../flow/README.md) independently proves the multiplicity requirement.

| Worker service | Address | Token |
| --- | --- | --- |
| Run Service renewal and completion | Selected system URL | Selected system token |
| Launch for a Run Service job | `system.github.launch_endpoint` | Selected system token |
| Results for either job type | `system.github.results_endpoint` | Selected system token |

An absent variable cannot be replaced with endpoint data or another service
URL. Renewal and completion here mean the Run Service calls. The legacy
runner server has a separate pool lease and completion protocol. The binding
assumes a decoded URI and authorization parameter map. The caller remains
responsible for using this projection when constructing a network request.
